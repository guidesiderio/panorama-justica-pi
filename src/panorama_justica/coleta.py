"""Coleta paginada com ``search_after`` e checkpoint para retomar."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from panorama_justica.bronze import gravar_pagina
from panorama_justica.cliente import ClienteDatajud

log = logging.getLogger(__name__)

# Limite do Elasticsearch para `size` numa única página.
TAMANHO_MAXIMO_PAGINA = 10_000
ORDENACAO_PADRAO: list[dict[str, Any]] = [{"@timestamp": {"order": "asc"}}]
# Fluxo de atualização: coleta separada da coleta-base, que começa num `@timestamp` recente
# em vez de percorrer o índice desde o documento mais antigo.
SUFIXO_ATUALIZACAO = "atualizacao"
# Sem `indexados_desde`, a primeira atualização começa este tanto antes de hoje.
JANELA_PRIMEIRA_ATUALIZACAO = timedelta(days=31)
# Ao reabrir uma coleta concluída, o cursor recua esta margem (em ms) para pegar documentos
# com o mesmo `@timestamp` do último hit ou que ficaram pesquisáveis com atraso. As cópias
# repetidas que isso gera são descartadas pela deduplicação da silver.
RECUO_REABERTURA_MS = 60 * 60 * 1000


# `dataAjuizamento` é um campo de data no índice, mas os tribunais mandam o texto compacto
# AAAAMMDDhhmmss, que o Elasticsearch lê como epoch em milissegundos (20150101000000 ms cai no
# ano 2608). Um `range` com "2015-01-01" deixa passar tudo. Por isso o filtro tem dois ramos,
# sem sobreposição: valores abaixo deste limite (ano 2286) são datas ISO de verdade; acima
# dele, o número AAAAMMDDhhmmss (ano >= 1000) comparado como número.
LIMITE_DATA_ISO_MS = 10**13
# Ordem da amostra aleatória: `random_score` com semente e o desempate por `@timestamp`.
ORDENACAO_ALEATORIA: list[dict[str, Any]] = [
    {"_score": {"order": "desc"}},
    {"@timestamp": {"order": "asc"}},
]


def _millis_utc(dia: date, *, fim_do_dia: bool = False) -> int:
    instante = datetime(dia.year, dia.month, dia.day, tzinfo=UTC)
    if fim_do_dia:
        instante += timedelta(days=1) - timedelta(milliseconds=1)
    return int(instante.timestamp() * 1000)


def filtro_periodo(inicio: date | None, fim: date | None) -> dict[str, Any]:
    """Filtro de ajuizamento (inclusivo) que vale para datas compactas e ISO no índice."""
    compacta: dict[str, Any] = {"format": "epoch_millis"}
    compacta["gte"] = int(inicio.strftime("%Y%m%d000000")) if inicio else LIMITE_DATA_ISO_MS
    if fim:
        compacta["lte"] = int(fim.strftime("%Y%m%d235959"))
    iso: dict[str, Any] = {"format": "epoch_millis"}
    if inicio:
        iso["gte"] = _millis_utc(inicio)
    if fim:
        iso["lte"] = _millis_utc(fim, fim_do_dia=True)
    else:
        iso["lt"] = LIMITE_DATA_ISO_MS
    return {
        "bool": {
            "should": [
                {"range": {"dataAjuizamento": compacta}},
                {"range": {"dataAjuizamento": iso}},
            ],
            "minimum_should_match": 1,
        }
    }


def montar_consulta(
    *,
    tamanho: int,
    inicio: date | None = None,
    fim: date | None = None,
    search_after: list[Any] | None = None,
    contar_total: bool = False,
    semente: int | None = None,
) -> dict[str, Any]:
    """Monta o corpo Elasticsearch DSL de uma página.

    O filtro de período usa ``dataAjuizamento`` com limites inclusivos (ver
    ``filtro_periodo``). Sem ``semente``, a ordem é por ``@timestamp``, como indica a
    wiki do CNJ. Com ``semente``, cada documento recebe uma nota aleatória reprodutível
    (``random_score``) e a ordem é por ela: os N primeiros formam uma amostra aleatória
    simples do recorte.
    """
    if not 1 <= tamanho <= TAMANHO_MAXIMO_PAGINA:
        raise ValueError(f"tamanho deve estar entre 1 e {TAMANHO_MAXIMO_PAGINA}")
    if inicio and fim and inicio > fim:
        raise ValueError("inicio posterior a fim")

    consulta: dict[str, Any]
    if inicio or fim:
        consulta = {"bool": {"filter": [filtro_periodo(inicio, fim)]}}
    else:
        consulta = {"match_all": {}}
    ordenacao = ORDENACAO_PADRAO
    if semente is not None:
        consulta = {
            "function_score": {
                "query": consulta,
                "random_score": {"seed": semente, "field": "_seq_no"},
                "boost_mode": "replace",
            }
        }
        ordenacao = ORDENACAO_ALEATORIA

    corpo: dict[str, Any] = {"size": tamanho, "query": consulta, "sort": ordenacao}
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


def identificar_coleta(
    tribunal: str,
    inicio: date | None,
    fim: date | None,
    *,
    atualizacao: bool = False,
    semente: int | None = None,
) -> str:
    """Nome estável da coleta, usado no checkpoint e nos arquivos da bronze."""
    partes = [tribunal.lower(), inicio.isoformat() if inicio else "inicio"]
    partes.append(fim.isoformat() if fim else "fim")
    if atualizacao:
        partes.append(SUFIXO_ATUALIZACAO)
    if semente is not None:
        partes.append(f"aleatoria{semente}")
    return re.sub(r"[^a-z0-9_-]", "", "_".join(partes))


def recuar_cursor(cursor: list[Any] | None, margem_ms: int = RECUO_REABERTURA_MS):
    """Recua o primeiro valor do cursor (millis do ``@timestamp``); outros tipos ficam iguais."""
    if not _cursor_numerico(cursor):
        return cursor
    return [max(0, int(cursor[0]) - margem_ms), *cursor[1:]]


def cursor_inicial(desde: date) -> list[int]:
    """Cursor ``search_after`` que equivale a "indexado a partir de ``desde`` (00:00 UTC)"."""
    meia_noite = datetime(desde.year, desde.month, desde.day, tzinfo=UTC)
    return [int(meia_noite.timestamp() * 1000) - 1]


def _cursor_numerico(cursor: list[Any] | None) -> bool:
    return bool(cursor) and not isinstance(cursor[0], bool) and isinstance(cursor[0], (int, float))


def cursor_como_data(cursor: list[Any] | None) -> datetime | None:
    """Data do ``@timestamp`` guardado no cursor, se for um valor em millis."""
    if not _cursor_numerico(cursor):
        return None
    try:
        return datetime.fromtimestamp(cursor[0] / 1000, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None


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
    novos: int | None = None,
    atualizacao: bool = False,
    indexados_desde: date | None = None,
    hoje: date | None = None,
    recomecar: bool = False,
    semente: int | None = None,
) -> ResultadoColeta:
    """Percorre as páginas de um tribunal e grava a bronze, retomando do checkpoint.

    - Se existir checkpoint da mesma coleta (mesmo tribunal e período), continua do
      último ``search_after`` salvo. ``recomecar=True`` ignora o checkpoint.
    - ``max_documentos`` limita o total acumulado da coleta (contando sessões
      anteriores); rodar de novo com um limite maior continua de onde parou.
    - A coleta termina quando uma página vem com menos hits que o pedido.
    - ``novos`` limita os documentos *desta execução* (o ``max_documentos`` conta o
      acumulado). Serve para avançar a coleta-base aos poucos, mês a mês.
    - ``atualizacao=True`` usa uma coleta separada (``..._atualizacao``) que não
      percorre o índice desde o começo: a primeira execução parte dos documentos
      indexados a partir de ``indexados_desde`` (padrão: ``hoje`` menos 31 dias).
      Como a ordem é por ``@timestamp`` (hora de indexação no DataJud), vêm os
      processos novos e os antigos que receberam movimento; a silver fica com a
      versão mais recente de cada um. Quando essa coleta já está concluída, ela é
      reaberta e o cursor recua ``RECUO_REABERTURA_MS`` para não perder empates de
      ``@timestamp`` (as cópias repetidas contam no limite e somem na silver).
    - ``semente`` troca a ordem por ``@timestamp`` por uma ordem aleatória reprodutível
      (coleta ``..._aleatoria<semente>``): com ``max_documentos``, o resultado é uma
      amostra aleatória simples do recorte. Não combina com ``atualizacao``.
    """
    if novos is not None and novos <= 0:
        raise ValueError("novos deve ser positivo")
    if atualizacao and semente is not None:
        raise ValueError("a amostra aleatória não combina com a coleta de atualização")
    coleta_id = identificar_coleta(tribunal, inicio, fim, atualizacao=atualizacao, semente=semente)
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
        if atualizacao:
            desde = indexados_desde or (hoje or date.today()) - JANELA_PRIMEIRA_ATUALIZACAO
            ckpt.search_after = cursor_inicial(desde)
            log.info("%s: primeira atualização, a partir do indexado em %s", coleta_id, desde)
    elif ckpt.tamanho_pagina != tamanho_pagina:
        # Mudar o tamanho não quebra o search_after; só registramos o novo valor.
        ckpt.tamanho_pagina = tamanho_pagina

    cursor_antes_do_recuo: list[Any] | None = None
    if atualizacao and ckpt.concluida:
        log.info(
            "%s: reabrindo para buscar o que foi indexado desde %s",
            coleta_id,
            cursor_como_data(ckpt.search_after) or "o início",
        )
        ckpt.concluida = False
        cursor_antes_do_recuo = ckpt.search_after
        ckpt.search_after = recuar_cursor(ckpt.search_after)
    elif ckpt.concluida:
        log.info("%s: coleta já concluída; nada a fazer", coleta_id)
    if novos is not None:
        limite = ckpt.coletados + novos
        max_documentos = limite if max_documentos is None else min(max_documentos, limite)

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
            contar_total=paginas_nesta_execucao == 0,
            semente=semente,
        )
        resposta = cliente.buscar(tribunal, corpo)
        bloco = resposta.get("hits") or {}
        hits = bloco.get("hits") or []
        if paginas_nesta_execucao == 0:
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
            # O recuo da reabertura não pode fazer o cursor andar para trás de vez (por
            # exemplo, se os documentos da última hora saíram do índice): fica o maior.
            if (
                _cursor_numerico(cursor_antes_do_recuo)
                and _cursor_numerico(ckpt.search_after)
                and ckpt.search_after[0] < cursor_antes_do_recuo[0]
            ):
                ckpt.search_after = cursor_antes_do_recuo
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
