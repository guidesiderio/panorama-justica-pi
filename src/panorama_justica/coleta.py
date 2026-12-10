"""Coleta paginada com ``search_after`` e checkpoint para retomar."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from panorama_justica.bronze import gravar_pagina
from panorama_justica.cliente import ClienteDatajud

log = logging.getLogger(__name__)

# Limite do Elasticsearch para `size` numa única página.
TAMANHO_MAXIMO_PAGINA = 10_000
ORDENACAO_PADRAO: list[dict[str, Any]] = [{"@timestamp": {"order": "asc"}}]


def montar_consulta(
    *,
    tamanho: int,
    inicio: date | None = None,
    fim: date | None = None,
    search_after: list[Any] | None = None,
    contar_total: bool = False,
    ordenacao: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Monta o corpo Elasticsearch DSL de uma página.

    O filtro de período usa ``dataAjuizamento`` com ``gte``/``lte`` inclusivos.
    A ordenação por ``@timestamp`` é a indicada pela wiki do CNJ para paginar com
    ``search_after``.
    """
    if not 1 <= tamanho <= TAMANHO_MAXIMO_PAGINA:
        raise ValueError(f"tamanho deve estar entre 1 e {TAMANHO_MAXIMO_PAGINA}")
    if inicio and fim and inicio > fim:
        raise ValueError("inicio posterior a fim")

    faixa: dict[str, Any] = {}
    if inicio:
        faixa["gte"] = inicio.isoformat()
    if fim:
        faixa["lte"] = fim.isoformat()
    if faixa:
        faixa["format"] = "yyyy-MM-dd"
        consulta: dict[str, Any] = {"bool": {"filter": [{"range": {"dataAjuizamento": faixa}}]}}
    else:
        consulta = {"match_all": {}}

    corpo: dict[str, Any] = {
        "size": tamanho,
        "query": consulta,
        "sort": ordenacao or ORDENACAO_PADRAO,
    }
    if contar_total:
        corpo["track_total_hits"] = True
    if search_after is not None:
        corpo["search_after"] = search_after
    return corpo


@dataclass
class Checkpoint:
    """Estado salvo depois de cada página gravada."""

    coleta_id: str
    tribunal: str
    inicio: str | None
    fim: str | None
    tamanho_pagina: int
    pagina: int = 0
    coletados: int = 0
    search_after: list[Any] | None = None
    total_estimado: int | None = None
    concluida: bool = False
    atualizado_em: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @classmethod
    def carregar(cls, caminho: Path) -> Checkpoint | None:
        if not caminho.exists():
            return None
        return cls(**json.loads(caminho.read_text(encoding="utf-8")))

    def salvar(self, caminho: Path) -> None:
        self.atualizado_em = datetime.now(UTC).isoformat()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = caminho.with_suffix(".json.tmp")
        temporario.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), "utf-8")
        os.replace(temporario, caminho)


def identificar_coleta(tribunal: str, inicio: date | None, fim: date | None) -> str:
    """Nome estável da coleta, usado no checkpoint e nos arquivos da bronze."""
    partes = [tribunal.lower(), inicio.isoformat() if inicio else "inicio"]
    partes.append(fim.isoformat() if fim else "fim")
    return re.sub(r"[^a-z0-9_-]", "", "_".join(partes))


@dataclass
class ResultadoColeta:
    coleta_id: str
    coletados: int
    paginas: int
    concluida: bool
    total_estimado: int | None
    arquivos: list[Path]


def coletar(
    cliente: ClienteDatajud,
    tribunal: str,
    *,
    destino_bronze: Path,
    dir_checkpoints: Path,
    inicio: date | None = None,
    fim: date | None = None,
    tamanho_pagina: int = 1_000,
    max_documentos: int | None = None,
    recomecar: bool = False,
) -> ResultadoColeta:
    """Percorre as páginas de um tribunal e grava a bronze, retomando do checkpoint.

    - Se existir checkpoint da mesma coleta (mesmo tribunal e período), continua do
      último ``search_after`` salvo. ``recomecar=True`` ignora o checkpoint.
    - ``max_documentos`` limita o total acumulado da coleta (contando sessões
      anteriores); rodar de novo com um limite maior continua de onde parou.
    - A coleta termina quando uma página vem com menos hits que o pedido.
    """
    coleta_id = identificar_coleta(tribunal, inicio, fim)
    caminho_ckpt = dir_checkpoints / f"{coleta_id}.json"
    ckpt = None if recomecar else Checkpoint.carregar(caminho_ckpt)
    if ckpt is None:
        ckpt = Checkpoint(
            coleta_id=coleta_id,
            tribunal=tribunal.lower(),
            inicio=inicio.isoformat() if inicio else None,
            fim=fim.isoformat() if fim else None,
            tamanho_pagina=tamanho_pagina,
        )
    elif ckpt.tamanho_pagina != tamanho_pagina:
        # Mudar o tamanho não quebra o search_after; só registramos o novo valor.
        ckpt.tamanho_pagina = tamanho_pagina

    arquivos: list[Path] = []
    paginas_nesta_execucao = 0
    while not ckpt.concluida:
        restante = None if max_documentos is None else max_documentos - ckpt.coletados
        if restante is not None and restante <= 0:
            log.info("%s: limite de %s documentos atingido", coleta_id, max_documentos)
            break
        tamanho = tamanho_pagina if restante is None else min(tamanho_pagina, restante)
        corpo = montar_consulta(
            tamanho=tamanho,
            inicio=inicio,
            fim=fim,
            search_after=ckpt.search_after,
            contar_total=ckpt.pagina == 0,
        )
        resposta = cliente.buscar(tribunal, corpo)
        bloco = resposta.get("hits") or {}
        hits = bloco.get("hits") or []
        if ckpt.pagina == 0:
            total = bloco.get("total")
            ckpt.total_estimado = total.get("value") if isinstance(total, dict) else total

        if hits:
            proxima = ckpt.pagina + 1
            arquivos += gravar_pagina(
                hits,
                destino=destino_bronze,
                tribunal=tribunal,
                coleta_id=coleta_id,
                pagina=proxima,
            )
            ultimo_sort = hits[-1].get("sort")
            if ultimo_sort is None:
                raise RuntimeError("Resposta sem `sort` no último hit; impossível paginar")
            ckpt.pagina = proxima
            ckpt.coletados += len(hits)
            ckpt.search_after = ultimo_sort
            paginas_nesta_execucao += 1
        if len(hits) < tamanho:
            ckpt.concluida = True
        ckpt.salvar(caminho_ckpt)
        log.info(
            "%s: página %d, %d documentos (total estimado %s)",
            coleta_id,
            ckpt.pagina,
            ckpt.coletados,
            ckpt.total_estimado,
        )

    return ResultadoColeta(
        coleta_id=coleta_id,
        coletados=ckpt.coletados,
        paginas=paginas_nesta_execucao,
        concluida=ckpt.concluida,
        total_estimado=ckpt.total_estimado,
        arquivos=arquivos,
    )
