"""Servidor falso que imita o `_search` do DataJud para testes sem rede.

Implementa só o que o coletor usa: filtro `range` em `dataAjuizamento`, ordenação
por `@timestamp` ou por `random_score`, `size`, `search_after` e `track_total_hits`.

Imita um detalhe do índice real: `dataAjuizamento` é um campo de data, e o texto compacto
AAAAMMDDhhmmss vira epoch em milissegundos (o número em si), enquanto o texto ISO vira a data
que representa. O `range` compara esses valores, como o Elasticsearch.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx

from panorama_justica.bronze import interpretar_data

CLASSES = [
    (7, "Procedimento Comum Cível"),
    (436, "Procedimento do Juizado Especial Cível"),
    (283, "Ação Penal - Procedimento Ordinário"),
    (1116, "Execução Fiscal"),
]
ORGAOS = [
    (1001, "1ª Vara Cível de Teresina", 2211001),
    (1002, "JECC Teresina Zona Sul", 2211001),
    (1003, "Vara Única de Picos", 2208007),
]


def documento(
    i: int,
    *,
    tribunal: str = "TJPI",
    ajuizamento: str | None = None,
    timestamp: datetime | None = None,
) -> dict[str, Any]:
    """Documento sintético no formato do glossário do DataJud."""
    classe = CLASSES[i % len(CLASSES)]
    orgao = ORGAOS[i % len(ORGAOS)]
    inicio = date(2016, 1, 1) + timedelta(days=97 * i)
    numero = f"{i:07d}{(i * 7) % 100:02d}{inicio.year}8180001"
    grau = "G1" if i % 5 else "JE"
    timestamp = timestamp or datetime(2024, 1, 1, tzinfo=UTC) + timedelta(seconds=i)
    return {
        "numeroProcesso": numero,
        "classe": {"codigo": classe[0], "nome": classe[1]},
        "sistema": {"codigo": 1, "nome": "Pje"},
        "formato": {"codigo": 1, "nome": "Eletrônico"},
        "tribunal": tribunal,
        "dataHoraUltimaAtualizacao": "2024-05-01T10:00:00.000Z",
        "grau": grau,
        "@timestamp": timestamp.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "dataAjuizamento": ajuizamento or inicio.strftime("%Y%m%d000000"),
        "movimentos": [
            {
                "codigo": 26,
                "nome": "Distribuição",
                "dataHora": f"{inicio.isoformat()}T12:00:00.000Z",
            }
        ],
        "id": f"{tribunal}_{classe[0]}_{grau}_{orgao[0]}_{numero}",
        "nivelSigilo": 0,
        "orgaoJulgador": {"codigoMunicipioIBGE": orgao[2], "codigo": orgao[0], "nome": orgao[1]},
        "assuntos": [{"codigo": 7619, "nome": "Indenização por Dano Moral"}],
    }


def _millis(texto: str) -> int:
    data = interpretar_data(texto)
    assert data is not None
    return int(data.timestamp() * 1000)


def valor_indexado(texto: str | None) -> int | None:
    """Valor de `dataAjuizamento` como o Elasticsearch guarda (millis)."""
    if not texto:
        return None
    if texto.isdigit():
        return int(texto)
    data = interpretar_data(texto)
    return None if data is None else int(data.timestamp() * 1000)


def nota_aleatoria(semente: int, doc_id: str) -> float:
    """Imita o `random_score`: nota em [0, 1) que só depende da semente e do documento."""
    resumo = hashlib.sha256(f"{semente}:{doc_id}".encode()).digest()
    return int.from_bytes(resumo[:6], "big") / 2**48


def _casa(consulta: dict[str, Any], doc: dict[str, Any]) -> bool:
    if "match_all" in consulta:
        return True
    if "bool" in consulta:
        b = consulta["bool"]
        if not all(_casa(c, doc) for c in b.get("filter", [])):
            return False
        should = b.get("should", [])
        minimo = b.get("minimum_should_match", 1 if should else 0)
        return sum(_casa(c, doc) for c in should) >= minimo
    if "range" in consulta:
        ((campo, faixa),) = consulta["range"].items()
        assert campo == "dataAjuizamento"
        assert faixa.get("format") == "epoch_millis", "limites devem ser numéricos"
        valor = valor_indexado(doc.get(campo))
        if valor is None:
            return False
        limites = {
            "gte": lambda v, x: v >= x,
            "gt": lambda v, x: v > x,
            "lte": lambda v, x: v <= x,
            "lt": lambda v, x: v < x,
        }
        return all(f(valor, faixa[k]) for k, f in limites.items() if k in faixa)
    raise AssertionError(f"consulta não suportada: {consulta}")


class ServidorFalso:
    """Responde consultas a partir de uma lista de documentos em memória."""

    def __init__(self, documentos: list[dict[str, Any]], falhas: list[int] | None = None):
        self.documentos = sorted(documentos, key=lambda d: _millis(d["@timestamp"]))
        self.falhas = list(falhas or [])
        self.consultas: list[dict[str, Any]] = []
        self.cabecalhos: list[httpx.Headers] = []

    def transporte(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._responder)

    def _responder(self, request: httpx.Request) -> httpx.Response:
        self.cabecalhos.append(request.headers)
        if self.falhas:
            return httpx.Response(self.falhas.pop(0), json={"error": "falha simulada"})
        corpo = json.loads(request.content)
        self.consultas.append(corpo)
        consulta = corpo.get("query", {})
        semente = None
        if "function_score" in consulta:
            semente = consulta["function_score"]["random_score"]["seed"]
            consulta = consulta["function_score"]["query"]
        docs = self._filtrar(consulta)
        total = len(docs)

        def chave(d: dict[str, Any]) -> list[Any]:
            if semente is None:
                return [_millis(d["@timestamp"])]
            return [nota_aleatoria(semente, d["id"]), _millis(d["@timestamp"])]

        def ordem(d: dict[str, Any]) -> tuple[Any, ...]:
            k = chave(d)
            return (k[0],) if semente is None else (-k[0], k[1])

        docs.sort(key=ordem)
        depois = corpo.get("search_after")
        if depois is not None:
            referencia = (depois[0],) if semente is None else (-depois[0], depois[1])
            docs = [d for d in docs if ordem(d) > referencia]
        pagina = docs[: corpo.get("size", 10)]
        hits = [
            {
                "_index": "api_publica_falso",
                "_id": d["id"],
                "_score": None if semente is None else chave(d)[0],
                "_source": d,
                "sort": chave(d),
            }
            for d in pagina
        ]
        bloco: dict[str, Any] = {"max_score": None, "hits": hits}
        if corpo.get("track_total_hits"):
            bloco["total"] = {"value": total, "relation": "eq"}
        else:
            bloco["total"] = {"value": min(total, 10_000), "relation": "gte"}
        return httpx.Response(200, json={"took": 1, "timed_out": False, "hits": bloco})

    def _filtrar(self, consulta: dict[str, Any]) -> list[dict[str, Any]]:
        return [d for d in self.documentos if _casa(consulta, d)]
