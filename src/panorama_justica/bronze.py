"""Camada bronze: converte hits da API em linhas Parquet fiéis ao original.

Cada arquivo fica em ``bronze/tribunal=<SIGLA>/ano_ajuizamento=<AAAA>/<coleta>-p<pagina>.parquet``.
O documento ``_source`` inteiro é guardado como texto JSON na coluna ``documento``;
a normalização acontece no DuckDB (camada silver). Assim a bronze não quebra se a
API ganhar ou perder campos.
"""

from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

# Ano usado na partição quando a data de ajuizamento falta ou é inválida.
ANO_DESCONHECIDO = 0

ESQUEMA_BRONZE = pa.schema(
    [
        ("id", pa.string()),
        ("numero_processo", pa.string()),
        ("grau", pa.string()),
        ("data_ajuizamento", pa.string()),
        ("data_hora_ultima_atualizacao", pa.string()),
        ("timestamp", pa.string()),
        ("sort", pa.string()),
        ("documento", pa.string()),
        ("coleta_id", pa.string()),
        ("coletado_em", pa.timestamp("us", tz="UTC")),
    ]
)

_COMPACTA = re.compile(r"^(\d{4})(\d{2})(\d{2})(?:(\d{2})(\d{2})(\d{2})?)?$")


def interpretar_data(valor: Any) -> datetime | None:
    """Lê as datas do DataJud, que chegam em formatos diferentes por tribunal.

    Aceita ISO 8601 (``2018-10-29T00:00:00.000Z``), o formato compacto
    ``AAAAMMDDhhmmss`` (``20181029000000``), ``AAAAMMDDhhmm`` ou ``AAAAMMDD``, e
    milissegundos desde a época (inteiro ou texto de 13 dígitos). Devolve ``None`` para
    valores ilegíveis. É a mesma regra da macro ``silver.ler_data``.
    """
    if valor is None or valor == "":
        return None
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        try:
            return datetime.fromtimestamp(valor / 1000, tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None
    if not isinstance(valor, str):
        return None
    texto = valor.strip()
    if re.fullmatch(r"\d{13}", texto):
        return interpretar_data(int(texto))
    compacta = _COMPACTA.match(texto)
    try:
        if compacta:
            partes = [int(p) if p else 0 for p in compacta.groups()]
            return datetime(*partes, tzinfo=UTC)  # type: ignore[misc]
        if texto.endswith("Z"):
            texto = texto[:-1] + "+00:00"
        data = datetime.fromisoformat(texto)
    except ValueError:
        return None
    return data if data.tzinfo else data.replace(tzinfo=UTC)


def ano_ajuizamento(valor: Any, *, minimo: int = 1900, maximo: int | None = None) -> int:
    """Ano usado na partição; ``ANO_DESCONHECIDO`` se a data for ausente ou implausível."""
    data = interpretar_data(valor)
    teto = maximo if maximo is not None else datetime.now(UTC).year + 1
    if data is None or not (minimo <= data.year <= teto):
        return ANO_DESCONHECIDO
    return data.year


def hits_para_linhas(
    hits: list[dict[str, Any]], coleta_id: str, coletado_em: datetime
) -> list[dict[str, Any]]:
    """Achata os hits do Elasticsearch nas colunas da bronze."""
    linhas = []
    for hit in hits:
        fonte = hit.get("_source") or {}
        linhas.append(
            {
                "id": hit.get("_id") or fonte.get("id"),
                "numero_processo": fonte.get("numeroProcesso"),
                "grau": fonte.get("grau"),
                "data_ajuizamento": _texto(fonte.get("dataAjuizamento")),
                "data_hora_ultima_atualizacao": _texto(fonte.get("dataHoraUltimaAtualizacao")),
                "timestamp": _texto(fonte.get("@timestamp")),
                "sort": json.dumps(hit.get("sort"), ensure_ascii=False),
                "documento": json.dumps(fonte, ensure_ascii=False, separators=(",", ":")),
                "coleta_id": coleta_id,
                "coletado_em": coletado_em,
            }
        )
    return linhas


def _texto(valor: Any) -> str | None:
    return None if valor is None else str(valor)


def gravar_pagina(
    hits: list[dict[str, Any]],
    *,
    destino: Path,
    tribunal: str,
    coleta_id: str,
    pagina: int,
    coletado_em: datetime | None = None,
) -> list[Path]:
    """Grava uma página de hits, um arquivo por ano de ajuizamento.

    O nome do arquivo depende só da coleta e do número da página, então regravar a
    mesma página (ao retomar depois de uma queda) substitui o arquivo em vez de
    duplicar dados. A escrita é atômica: arquivo temporário e depois ``os.replace``.
    """
    coletado_em = coletado_em or datetime.now(UTC)
    por_ano: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for linha, hit in zip(hits_para_linhas(hits, coleta_id, coletado_em), hits, strict=True):
        ano = ano_ajuizamento((hit.get("_source") or {}).get("dataAjuizamento"))
        por_ano[ano].append(linha)

    sigla = tribunal.upper()
    gravados = []
    for ano, linhas in sorted(por_ano.items()):
        pasta = destino / f"tribunal={sigla}" / f"ano_ajuizamento={ano}"
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo = pasta / f"{coleta_id}-p{pagina:06d}.parquet"
        temporario = arquivo.with_suffix(".parquet.tmp")
        tabela = pa.Table.from_pylist(linhas, schema=ESQUEMA_BRONZE)
        pq.write_table(tabela, temporario, compression="zstd")
        os.replace(temporario, arquivo)
        gravados.append(arquivo)
    return gravados
