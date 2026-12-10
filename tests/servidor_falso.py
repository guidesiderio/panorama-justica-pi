"""Servidor falso que imita o `_search` do DataJud para testes sem rede.

Implementa só o que o coletor usa: filtro `range` em `dataAjuizamento`, ordenação
por `@timestamp`, `size`, `search_after` e `track_total_hits`.
"""

from __future__ import annotations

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
        docs = self._filtrar(corpo.get("query", {}))
        total = len(docs)
        depois = corpo.get("search_after")
        if depois is not None:
            docs = [d for d in docs if _millis(d["@timestamp"]) > depois[0]]
        pagina = docs[: corpo.get("size", 10)]
        hits = [
            {
                "_index": "api_publica_falso",
                "_id": d["id"],
                "_score": None,
                "_source": d,
                "sort": [_millis(d["@timestamp"])],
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
        if "match_all" in consulta:
            return list(self.documentos)
        faixa = consulta["bool"]["filter"][0]["range"]["dataAjuizamento"]
        gte = date.fromisoformat(faixa["gte"]) if "gte" in faixa else date.min
        lte = date.fromisoformat(faixa["lte"]) if "lte" in faixa else date.max
        filtrados = []
        for d in self.documentos:
            data = interpretar_data(d.get("dataAjuizamento"))
            if data is not None and gte <= data.date() <= lte:
                filtrados.append(d)
        return filtrados
