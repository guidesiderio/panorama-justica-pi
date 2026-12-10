"""Relatório em Markdown com os números da análise exploratória, lidos da camada gold.

``panorama relatorio`` gera as tabelas que sustentam ``docs/analise.md``: recorte e qualidade
da amostra, duração até a baixa por tribunal e grau, classes mais frequentes, entradas por
ano, órgãos mais rápidos e mais lentos e participação do processo eletrônico. O texto
interpretativo fica no ``docs/analise.md``; este módulo só produz números reproduzíveis.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from panorama_justica.exportacao import consultar
from panorama_justica.sintetico import COLETA_SINTETICA

VAZIO = "\u2013"  # travessão curto para célula sem valor


@dataclass(frozen=True)
class ParametrosRelatorio:
    """Cortes do relatório."""

    ano_inicial: int = 2015
    top_classes: int = 5
    top_orgaos: int = 5
    # Mínimo de processos baixados para um órgão entrar no ranking de velocidade.
    min_baixados_orgao: int = 30


def _numero(valor: Any, casas: int = 0) -> str:
    """Número no formato brasileiro (milhar com ponto, decimal com vírgula)."""
    if valor is None:
        return VAZIO
    texto = f"{float(valor):,.{casas}f}" if casas else f"{round(float(valor)):,}"
    return texto.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _pct(parte: Any, todo: Any) -> str:
    if not todo:
        return VAZIO
    return _numero(100 * float(parte or 0) / float(todo), 1) + "%"


_NUMERICO = re.compile(rf"-?[\d.,]+%?|{VAZIO}")


def _celula(valor: Any) -> str:
    return str(valor).replace("|", "\\|").replace("\n", " ")


def tabela(cabecalho: Sequence[str], linhas: Sequence[Sequence[Any]]) -> str:
    """Tabela Markdown; colunas só com números ficam alinhadas à direita."""
    if not linhas:
        return "_Sem dados para este recorte._"
    alinhamento = [
        "--:" if all(_NUMERICO.fullmatch(_celula(linha[i])) for linha in linhas) else ":--"
        for i in range(len(cabecalho))
    ]
    partes = [
        "| " + " | ".join(cabecalho) + " |",
        "| " + " | ".join(alinhamento) + " |",
    ]
    partes += ["| " + " | ".join(_celula(v) for v in linha) + " |" for linha in linhas]
    return "\n".join(partes)


def _secao_qualidade(con: duckdb.DuckDBPyConnection) -> str:
    linhas = consultar(con, "SELECT * FROM gold.qualidade ORDER BY tribunal")
    corpo = tabela(
        [
            "Tribunal",
            "Documentos",
            "Processos",
            "Duplicados",
            "Sem data",
            "Sem movimentos",
            "Sem assunto",
            "Sem órgão",
            "Ajuizamentos",
        ],
        [
            [
                q["tribunal"],
                _numero(q["documentos_bronze"]),
                _numero(q["processos"]),
                _numero(q["duplicados_descartados"]),
                _pct(q["sem_data_ajuizamento"], q["processos"]),
                _pct(q["sem_movimentos"], q["processos"]),
                _pct(q["sem_assunto"], q["processos"]),
                _pct(q["sem_orgao"], q["processos"]),
                f"{(q['primeiro_ajuizamento'] or VAZIO)[:10]} a "
                f"{(q['ultimo_ajuizamento'] or VAZIO)[:10]}",
            ]
            for q in linhas
        ],
    )
    return (
        "## Recorte e qualidade\n\n"
        "Documentos na bronze, processos depois da deduplicação (tribunal + número + grau) e "
        "proporção de processos sem cada campo.\n\n" + corpo
    )


def _secao_duracao(con: duckdb.DuckDBPyConnection) -> str:
    linhas = consultar(
        con,
        """
        SELECT tribunal,
            CASE WHEN recorte = 'tribunal' THEN 'todos' ELSE coalesce(grau, 'sem grau') END
                AS grau,
            n_processos, n_baixados, taxa_baixa,
            p25_dias_baixa, mediana_dias_baixa, p75_dias_baixa, mediana_idade_pendentes
        FROM gold.duracao
        WHERE recorte IN ('tribunal', 'tribunal+grau')
        ORDER BY tribunal, recorte, grau
        """,
    )
    corpo = tabela(
        [
            "Tribunal",
            "Grau",
            "Processos",
            "Baixados",
            "Taxa de baixa",
            "P25 (dias)",
            "Mediana (dias)",
            "P75 (dias)",
            "Idade mediana dos pendentes",
        ],
        [
            [
                d["tribunal"],
                d["grau"],
                _numero(d["n_processos"]),
                _numero(d["n_baixados"]),
                _pct(d["n_baixados"], d["n_processos"]),
                _numero(d["p25_dias_baixa"]),
                _numero(d["mediana_dias_baixa"]),
                _numero(d["p75_dias_baixa"]),
                _numero(d["mediana_idade_pendentes"]),
            ]
            for d in linhas
        ],
    )
    return (
        "## Duração até a baixa\n\n"
        "Dias do ajuizamento ao primeiro movimento de baixa definitiva (TPU 22) ou arquivamento "
        "definitivo (TPU 246), só entre os baixados. A idade dos pendentes (ajuizamento até o "
        "último movimento) não é duração final e aparece separada.\n\n" + corpo
    )


def _rotulo_classe(nome: str | None, codigo: int | None) -> str:
    if codigo is None:
        return "sem classe"
    return f"{nome or 'sem nome'} ({codigo})"


def _secao_classes(con: duckdb.DuckDBPyConnection, p: ParametrosRelatorio) -> str:
    linhas = consultar(
        con,
        """
        SELECT d.tribunal, d.classe_codigo, c.classe_nome, d.n_processos, d.n_baixados,
            d.mediana_dias_baixa
        FROM gold.duracao AS d
        LEFT JOIN gold.dim_classe AS c USING (classe_codigo)
        WHERE d.recorte = 'tribunal+classe'
        QUALIFY row_number() OVER (
            PARTITION BY d.tribunal ORDER BY d.n_processos DESC, d.classe_codigo) <= ?
        ORDER BY d.tribunal, d.n_processos DESC, d.classe_codigo
        """,
        [p.top_classes],
    )
    corpo = tabela(
        ["Tribunal", "Classe", "Processos", "Baixados", "Mediana até a baixa (dias)"],
        [
            [
                d["tribunal"],
                _rotulo_classe(d["classe_nome"], d["classe_codigo"]),
                _numero(d["n_processos"]),
                _numero(d["n_baixados"]),
                _numero(d["mediana_dias_baixa"]),
            ]
            for d in linhas
        ],
    )
    return (
        "## Classes mais frequentes\n\n"
        f"As {p.top_classes} classes com mais processos em cada tribunal.\n\n{corpo}"
    )


def _secao_entradas(con: duckdb.DuckDBPyConnection, p: ParametrosRelatorio) -> str:
    linhas = consultar(
        con,
        """
        SELECT tribunal, ano_ajuizamento AS ano, sum(n_processos) AS n
        FROM gold.entradas_ano WHERE ano_ajuizamento >= ?
        GROUP BY ALL ORDER BY ano, tribunal
        """,
        [p.ano_inicial],
    )
    tribunais = sorted({linha["tribunal"] for linha in linhas})
    por_ano: dict[int, dict[str, int]] = {}
    for linha in linhas:
        por_ano.setdefault(linha["ano"], {})[linha["tribunal"]] = linha["n"]
    corpo = tabela(
        ["Ano", *tribunais],
        [
            [str(ano), *(_numero(valores.get(t, 0)) for t in tribunais)]
            for ano, valores in sorted(por_ano.items())
        ],
    )
    return (
        f"## Entradas por ano de ajuizamento\n\nProcessos da amostra por ano, de {p.ano_inicial} "
        "em diante. Numa amostra que não é sorteada, a série mostra o que foi coletado, não o "
        "volume real de casos novos.\n\n" + corpo
    )


def _secao_orgaos(con: duckdb.DuckDBPyConnection, p: ParametrosRelatorio) -> str:
    consulta = """
        WITH base AS (
            SELECT o.tribunal, o.orgao_codigo, d.orgao_nome, o.n_processos, o.n_baixados,
                o.mediana_dias_baixa
            FROM gold.orgao AS o
            LEFT JOIN gold.dim_orgao AS d USING (tribunal, orgao_codigo)
            WHERE o.n_baixados >= ? AND o.mediana_dias_baixa IS NOT NULL
        )
        SELECT * FROM base
        QUALIFY row_number() OVER (
            PARTITION BY tribunal ORDER BY mediana_dias_baixa {ordem}, orgao_codigo) <= ?
        ORDER BY tribunal, mediana_dias_baixa {ordem}, orgao_codigo
    """
    blocos = []
    for titulo, ordem in (("Mais rápidos", "ASC"), ("Mais lentos", "DESC")):
        linhas = consultar(con, consulta.format(ordem=ordem), [p.min_baixados_orgao, p.top_orgaos])
        corpo = tabela(
            ["Tribunal", "Órgão julgador", "Processos", "Baixados", "Mediana até a baixa (dias)"],
            [
                [
                    o["tribunal"],
                    o["orgao_nome"] or f"órgão {o['orgao_codigo']}",
                    _numero(o["n_processos"]),
                    _numero(o["n_baixados"]),
                    _numero(o["mediana_dias_baixa"]),
                ]
                for o in linhas
            ],
        )
        blocos.append(f"### {titulo}\n\n{corpo}")
    return (
        "## Órgãos julgadores\n\n"
        f"Órgãos com ao menos {p.min_baixados_orgao} processos baixados, ordenados pela "
        "mediana até a baixa. O órgão é o atual do processo, não necessariamente o de "
        "origem.\n\n" + "\n\n".join(blocos)
    )


def _secao_eletronico(con: duckdb.DuckDBPyConnection, p: ParametrosRelatorio) -> str:
    linhas = consultar(
        con,
        """
        WITH base AS (
            SELECT tribunal, formato, sistema, sum(n_processos) AS n
            FROM gold.formato_sistema WHERE ano_ajuizamento >= ?
            GROUP BY ALL
        ),
        totais AS (
            SELECT tribunal, sum(n) AS total,
                sum(n) FILTER (lower(formato) LIKE 'eletr%') AS eletronicos
            FROM base GROUP BY tribunal
        ),
        principal AS (
            SELECT tribunal, sistema, sum(n) AS n
            FROM base GROUP BY tribunal, sistema
            QUALIFY row_number() OVER (PARTITION BY tribunal ORDER BY sum(n) DESC, sistema) = 1
        )
        SELECT t.tribunal, t.total, t.eletronicos, p.sistema, p.n AS n_sistema
        FROM totais AS t JOIN principal AS p USING (tribunal)
        ORDER BY t.tribunal
        """,
        [p.ano_inicial],
    )
    corpo = tabela(
        ["Tribunal", "Processos", "Eletrônicos", "Sistema principal", "Participação do sistema"],
        [
            [
                e["tribunal"],
                _numero(e["total"]),
                _pct(e["eletronicos"], e["total"]),
                e["sistema"],
                _pct(e["n_sistema"], e["total"]),
            ]
            for e in linhas
        ],
    )
    return f"## Processo eletrônico\n\nAjuizamentos de {p.ano_inicial} em diante.\n\n" + corpo


def montar_relatorio(
    con: duckdb.DuckDBPyConnection,
    parametros: ParametrosRelatorio | None = None,
    *,
    gerado_em: date | None = None,
) -> str:
    """Monta o Markdown completo a partir de uma conexão com o banco transformado."""
    p = parametros or ParametrosRelatorio()
    coletas = consultar(con, "SELECT DISTINCT coleta_id FROM gold.coleta ORDER BY coleta_id")
    sintetico = any(c["coleta_id"].startswith(COLETA_SINTETICA) for c in coletas)
    cabecalho = [
        "# Números da análise exploratória",
        "",
        f"Gerado por `panorama relatorio` em {(gerado_em or date.today()).isoformat()} a partir "
        "da camada gold. Coletas: " + ", ".join(f"`{c['coleta_id']}`" for c in coletas) + ".",
    ]
    if sintetico:
        cabecalho += [
            "",
            "> **Dados sintéticos.** Estes números vêm de `panorama exemplo` e não representam "
            "nenhum tribunal. Servem só para conferir o formato do relatório.",
        ]
    secoes = [
        "\n".join(cabecalho),
        _secao_qualidade(con),
        _secao_duracao(con),
        _secao_classes(con, p),
        _secao_entradas(con, p),
        _secao_orgaos(con, p),
        _secao_eletronico(con, p),
    ]
    return "\n\n".join(secoes) + "\n"


def gerar_relatorio(
    banco: Path, parametros: ParametrosRelatorio | None = None, *, gerado_em: date | None = None
) -> str:
    """Abre o banco só para leitura e devolve o relatório em Markdown."""
    if not banco.exists():
        raise FileNotFoundError(f"Banco {banco} não existe; rode `panorama transformar` antes")
    with duckdb.connect(str(banco), read_only=True) as con:
        return montar_relatorio(con, parametros, gerado_em=gerado_em)
