"""Testes do relatório da análise exploratória."""

from __future__ import annotations

from datetime import date

import pytest
from test_transformacao import doc, montar

from panorama_justica.cli import main
from panorama_justica.relatorio import (
    VAZIO,
    ParametrosRelatorio,
    _numero,
    _pct,
    _rotulo_classe,
    gerar_relatorio,
    montar_relatorio,
    tabela,
)
from panorama_justica.sintetico import gravar_exemplo
from panorama_justica.transformacao import transformar

REFERENCIA = date(2026, 12, 9)


def test_numero_e_porcentagem_no_formato_brasileiro():
    assert _numero(1234567) == "1.234.567"
    assert _numero(1234.5, 1) == "1.234,5"
    assert _numero(None) == VAZIO
    assert _numero(0.4) == "0"
    assert _pct(1, 3) == "33,3%"
    assert _pct(5, 0) == VAZIO
    assert _pct(None, 10) == "0,0%"


def test_rotulo_classe():
    assert _rotulo_classe("Execução Fiscal", 1116) == "Execução Fiscal (1116)"
    assert _rotulo_classe(None, 7) == "sem nome (7)"
    assert _rotulo_classe(None, None) == "sem classe"


def test_tabela_markdown():
    texto = tabela(["A", "B"], [["x|y", 1]])
    assert texto.splitlines() == ["| A | B |", "| :-- | --: |", "| x\\|y | 1 |"]
    assert "| --: | :-- |" in tabela(["N", "T"], [["1.234", "a"], [VAZIO, "b"]])
    assert tabela(["A"], []) == "_Sem dados para este recorte._"


@pytest.fixture(scope="module")
def banco_sintetico(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("relatorio")
    gravar_exemplo(
        pasta / "bronze", tribunais=["tjpi", "tjma"], quantidade=300, referencia=REFERENCIA
    )
    transformar(pasta / "bronze", pasta / "p.duckdb", data_referencia=REFERENCIA)
    return pasta / "p.duckdb"


def test_relatorio_sintetico_tem_todas_as_secoes_e_aviso(banco_sintetico):
    params = ParametrosRelatorio(ano_inicial=2016, top_classes=3, min_baixados_orgao=5)
    texto = gerar_relatorio(banco_sintetico, params, gerado_em=REFERENCIA)
    assert texto.startswith("# Números da análise exploratória")
    assert "em 2026-12-09" in texto
    assert "**Dados sintéticos.**" in texto
    for titulo in (
        "## Recorte e qualidade",
        "## Duração até a baixa",
        "## Classes mais frequentes",
        "## Entradas por ano de ajuizamento",
        "## Órgãos julgadores",
        "### Mais rápidos",
        "### Mais lentos",
        "## Processo eletrônico",
    ):
        assert titulo in texto
    # Uma linha por tribunal na qualidade e no máximo `top_classes` classes por tribunal.
    secao_classes = texto.split("## Classes mais frequentes")[1].split("## Entradas")[0]
    linhas_tjpi = [x for x in secao_classes.splitlines() if x.startswith("| TJPI |")]
    assert 1 <= len(linhas_tjpi) <= 3
    entradas = texto.split("## Entradas por ano de ajuizamento")[1].split("## Órgãos")[0]
    assert "| Ano | TJMA | TJPI |" in entradas
    assert "| 2015 |" not in entradas


def test_relatorio_ordena_orgaos_pela_mediana(tmp_path):
    # Dois órgãos do TJPI: o 1001 baixa em 10 dias, o 1002 em 100.
    docs = []
    for i in range(4):
        for orgao, baixa in ((1001, "2020-01-11"), (1002, "2020-04-10")):
            docs.append(
                doc(
                    f"{orgao}{i:016d}",
                    ajuizamento="2020-01-01T00:00:00.000Z",
                    orgao=(orgao, f"Vara {orgao}"),
                    movimentos=[
                        {"codigo": 22, "nome": "Baixa Definitiva", "dataHora": f"{baixa}T00:00:00Z"}
                    ],
                )
            )
    con, _ = montar(tmp_path, {"tjpi": [docs]})
    with con:
        texto = montar_relatorio(
            con, ParametrosRelatorio(min_baixados_orgao=2, top_orgaos=1), gerado_em=REFERENCIA
        )
    rapidos = texto.split("### Mais rápidos")[1].split("### Mais lentos")[0]
    lentos = texto.split("### Mais lentos")[1].split("## Processo eletrônico")[0]
    assert "| TJPI | Vara 1001 | 4 | 4 | 10 |" in rapidos and "Vara 1002" not in rapidos
    assert "| TJPI | Vara 1002 | 4 | 4 | 100 |" in lentos and "Vara 1001" not in lentos
    assert "**Dados sintéticos.**" not in texto
    assert "`t`" in texto


def test_cli_relatorio(banco_sintetico, tmp_path, capsys):
    pasta = banco_sintetico.parent
    saida = tmp_path / "rel.md"
    # A CLI procura `panorama.duckdb` dentro de --dados.
    (pasta / "panorama.duckdb").write_bytes(banco_sintetico.read_bytes())
    assert main(["--dados", str(pasta), "relatorio", "--saida", str(saida)]) == 0
    assert saida.read_text("utf-8").startswith("# Números")
    assert main(["--dados", str(tmp_path / "vazio"), "relatorio"]) == 1


def test_relatorio_sem_banco(tmp_path):
    with pytest.raises(FileNotFoundError):
        gerar_relatorio(tmp_path / "nao.duckdb")
