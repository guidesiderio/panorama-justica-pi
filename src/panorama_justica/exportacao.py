"""Exporta a camada gold em JSON pequenos para o painel (``web/public/dados``).

Cada arquivo é uma lista de objetos (ou um objeto, no caso de ``meta.json``) com nomes de
campo estáveis. Os cortes (anos, top N, tamanho mínimo) ficam aqui para o painel não
precisar carregar o banco inteiro.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

from panorama_justica.config import RAIZ, TRIBUNAIS
from panorama_justica.sintetico import COLETA_SINTETICA

DIR_EXPORTACAO = RAIZ / "web" / "public" / "dados"


@dataclass(frozen=True)
class Cortes:
    """Parâmetros da exportação."""

    ano_inicial: int = 2015
    top_classes: int = 15
    top_assuntos: int = 15
    min_processos_orgao: int = 30
    max_orgaos: int = 60


def _valor(valor: Any) -> Any:
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        valor = float(valor)
    if isinstance(valor, float):
        return None if math.isnan(valor) else round(valor, 4)
    return valor


def consultar(con: duckdb.DuckDBPyConnection, sql: str, parametros: list | None = None) -> list:
    cursor = con.execute(sql, parametros or [])
    colunas = [c[0] for c in cursor.description]
    return [
        {coluna: _valor(v) for coluna, v in zip(colunas, linha, strict=True)}
        for linha in cursor.fetchall()
    ]


def _gravar_json(caminho: Path, dados: Any) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".json.tmp")
    texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
    temporario.write_text(texto + "\n", encoding="utf-8")
    os.replace(temporario, caminho)


def montar_exportacao(con: duckdb.DuckDBPyConnection, cortes: Cortes) -> dict[str, Any]:
    """Monta o conteúdo de cada arquivo a partir das tabelas gold."""
    ano = cortes.ano_inicial
    coletas = consultar(con, "SELECT * FROM gold.coleta ORDER BY tribunal, coleta_id")
    sintetico = any(c["coleta_id"].startswith(COLETA_SINTETICA) for c in coletas)
    qualidade = consultar(con, "SELECT * FROM gold.qualidade ORDER BY tribunal")
    meta = {
        "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "dados_sinteticos": sintetico,
        "ano_inicial": ano,
        "tribunais": [
            {"sigla": q["tribunal"], "nome": TRIBUNAIS.get(q["tribunal"].lower(), q["tribunal"])}
            for q in qualidade
        ],
        "qualidade": qualidade,
        "coletas": coletas,
        "movimentos_baixa": consultar(con, "SELECT * FROM silver.movimento_baixa_ref"),
    }

    duracao = consultar(
        con,
        """
        WITH top AS (
            SELECT tribunal, classe_codigo
            FROM gold.duracao
            WHERE recorte = 'tribunal+classe'
            QUALIFY row_number() OVER (PARTITION BY tribunal ORDER BY n_processos DESC) <= ?
        )
        SELECT d.recorte, d.tribunal, d.grau, d.classe_codigo, c.classe_nome,
            d.ano_ajuizamento, d.n_processos, d.n_baixados, d.taxa_baixa,
            d.mediana_dias_baixa, d.p25_dias_baixa, d.p75_dias_baixa, d.media_dias_baixa,
            d.n_pendentes_com_idade, d.mediana_idade_pendentes
        FROM gold.duracao AS d
        LEFT JOIN gold.dim_classe AS c USING (classe_codigo)
        LEFT JOIN top AS t ON t.tribunal = d.tribunal AND t.classe_codigo = d.classe_codigo
        WHERE (d.ano_ajuizamento IS NULL OR d.ano_ajuizamento >= ?)
            AND (d.classe_codigo IS NULL OR t.classe_codigo IS NOT NULL)
        ORDER BY d.recorte, d.tribunal, d.grau, d.classe_codigo, d.ano_ajuizamento
        """,
        [cortes.top_classes, ano],
    )

    entradas = consultar(
        con,
        """
        SELECT tribunal, ano_ajuizamento AS ano, grau, n_processos
        FROM gold.entradas_ano WHERE ano_ajuizamento >= ?
        ORDER BY tribunal, ano, grau
        """,
        [ano],
    )

    classes_ano = consultar(
        con,
        """
        WITH top AS (
            SELECT tribunal, classe_codigo, sum(n_processos) AS total
            FROM gold.entradas_ano_classe WHERE ano_ajuizamento >= ?
            GROUP BY tribunal, classe_codigo
            QUALIFY row_number() OVER (PARTITION BY tribunal ORDER BY total DESC, classe_codigo)
                <= ?
        )
        SELECT e.tribunal, e.ano_ajuizamento AS ano, e.classe_codigo AS codigo,
            c.classe_nome AS nome, e.n_processos
        FROM gold.entradas_ano_classe AS e
        JOIN top USING (tribunal, classe_codigo)
        LEFT JOIN gold.dim_classe AS c USING (classe_codigo)
        WHERE e.ano_ajuizamento >= ?
        ORDER BY e.tribunal, ano, e.n_processos DESC
        """,
        [ano, cortes.top_classes, ano],
    )

    assuntos_ano = consultar(
        con,
        """
        WITH top AS (
            SELECT tribunal, assunto_codigo, sum(n_processos) AS total
            FROM gold.entradas_ano_assunto WHERE ano_ajuizamento >= ?
            GROUP BY tribunal, assunto_codigo
            QUALIFY row_number() OVER (PARTITION BY tribunal ORDER BY total DESC, assunto_codigo)
                <= ?
        )
        SELECT e.tribunal, e.ano_ajuizamento AS ano, e.assunto_codigo AS codigo,
            a.assunto_nome AS nome, e.n_processos
        FROM gold.entradas_ano_assunto AS e
        JOIN top USING (tribunal, assunto_codigo)
        LEFT JOIN gold.dim_assunto AS a USING (assunto_codigo)
        WHERE e.ano_ajuizamento >= ?
        ORDER BY e.tribunal, ano, e.n_processos DESC
        """,
        [ano, cortes.top_assuntos, ano],
    )

    orgaos = consultar(
        con,
        """
        SELECT o.tribunal, o.orgao_codigo AS codigo, d.orgao_nome AS nome, d.municipio_ibge,
            o.n_processos, o.n_baixados, o.n_pendentes, o.taxa_baixa, o.mediana_dias_baixa,
            o.mediana_idade_pendentes, o.primeiro_ano, o.ultimo_ano
        FROM gold.orgao AS o
        LEFT JOIN gold.dim_orgao AS d USING (tribunal, orgao_codigo)
        WHERE o.n_processos >= ?
        QUALIFY row_number() OVER (PARTITION BY o.tribunal ORDER BY o.n_processos DESC) <= ?
        ORDER BY o.tribunal, o.n_processos DESC
        """,
        [cortes.min_processos_orgao, cortes.max_orgaos],
    )

    formato_sistema = consultar(
        con,
        """
        SELECT tribunal, ano_ajuizamento AS ano, formato, sistema, n_processos
        FROM gold.formato_sistema WHERE ano_ajuizamento >= ?
        ORDER BY tribunal, ano, n_processos DESC
        """,
        [ano],
    )

    return {
        "meta": meta,
        "duracao": duracao,
        "entradas": entradas,
        "classes_ano": classes_ano,
        "assuntos_ano": assuntos_ano,
        "orgaos": orgaos,
        "formato_sistema": formato_sistema,
    }


def _manter_gerado_em(caminho: Path, meta: dict[str, Any]) -> None:
    """Se só ``gerado_em`` mudaria, mantém o valor antigo (evita commit sem dado novo)."""
    try:
        anterior = json.loads(caminho.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return
    if not isinstance(anterior, dict) or "gerado_em" not in anterior:
        return
    sem_data = {k: v for k, v in meta.items() if k != "gerado_em"}
    if {k: v for k, v in anterior.items() if k != "gerado_em"} == json.loads(
        json.dumps(sem_data, ensure_ascii=False)
    ):
        meta["gerado_em"] = anterior["gerado_em"]


def exportar(banco: Path, destino: Path = DIR_EXPORTACAO, cortes: Cortes | None = None) -> dict:
    """Grava um JSON por conjunto em ``destino``; devolve {arquivo: bytes}."""
    if not banco.exists():
        raise FileNotFoundError(f"Banco {banco} não existe; rode `panorama transformar` antes")
    with duckdb.connect(str(banco), read_only=True) as con:
        conteudo = montar_exportacao(con, cortes or Cortes())
    _manter_gerado_em(destino / "meta.json", conteudo["meta"])
    tamanhos = {}
    for nome, dados in conteudo.items():
        caminho = destino / f"{nome}.json"
        _gravar_json(caminho, dados)
        tamanhos[caminho.name] = caminho.stat().st_size
    return tamanhos
