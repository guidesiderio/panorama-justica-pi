"""Testes do gerador sintético e da exportação para o painel."""

from __future__ import annotations

import json
from collections import Counter
from datetime import date

import pytest
from test_transformacao import doc, montar

from panorama_justica.exportacao import Cortes, exportar
from panorama_justica.sintetico import gerar_documentos, gravar_exemplo
from panorama_justica.transformacao import transformar

REFERENCIA = date(2026, 12, 9)


def test_sintetico_e_deterministico_e_no_formato_do_datajud():
    a = gerar_documentos("tjpi", 50, referencia=REFERENCIA, semente=1)
    b = gerar_documentos("tjpi", 50, referencia=REFERENCIA, semente=1)
    assert a == b
    assert gerar_documentos("tjpi", 50, referencia=REFERENCIA, semente=2) != a
    campos = {"numeroProcesso", "classe", "grau", "dataAjuizamento", "movimentos", "assuntos"}
    assert campos <= set(a[0])
    assert all("(exemplo)" in d["orgaoJulgador"]["nome"] for d in a)
    # TJPI usa o formato compacto de data; os outros, ISO.
    assert a[0]["dataAjuizamento"].isdigit()
    tjce = gerar_documentos("tjce", 5, referencia=REFERENCIA)
    assert tjce[0]["dataAjuizamento"].endswith("Z")


@pytest.fixture(scope="module")
def exportado(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("exemplo")
    gravar_exemplo(
        pasta / "bronze",
        tribunais=["tjpi", "tjma", "tjce"],
        quantidade=400,
        referencia=REFERENCIA,
        tamanho_pagina=150,
    )
    transformar(pasta / "bronze", pasta / "p.duckdb", data_referencia=REFERENCIA)
    cortes = Cortes(ano_inicial=2016, top_classes=5, top_assuntos=4, min_processos_orgao=5)
    tamanhos = exportar(pasta / "p.duckdb", pasta / "dados", cortes)
    dados = {
        nome.removesuffix(".json"): json.loads((pasta / "dados" / nome).read_text("utf-8"))
        for nome in tamanhos
    }
    return tamanhos, dados


def test_exporta_todos_os_arquivos_pequenos(exportado):
    tamanhos, _ = exportado
    assert set(tamanhos) == {
        "meta.json",
        "duracao.json",
        "entradas.json",
        "classes_ano.json",
        "assuntos_ano.json",
        "orgaos.json",
        "formato_sistema.json",
    }
    assert all(0 < t < 500_000 for t in tamanhos.values())


def test_meta_marca_dados_sinteticos(exportado):
    meta = exportado[1]["meta"]
    assert meta["dados_sinteticos"] is True
    assert [t["sigla"] for t in meta["tribunais"]] == ["TJCE", "TJMA", "TJPI"]
    assert meta["tribunais"][2]["nome"] == "Tribunal de Justiça do Piauí"
    assert sum(q["processos"] for q in meta["qualidade"]) == 1200
    assert {m["codigo"] for m in meta["movimentos_baixa"]} == {22, 246}


def test_cortes_de_ano_e_top_n(exportado):
    dados = exportado[1]
    assert min(e["ano"] for e in dados["entradas"]) >= 2016
    for chave in ("classes_ano", "assuntos_ano"):
        por_tribunal = Counter()
        for tribunal in {r["tribunal"] for r in dados[chave]}:
            por_tribunal[tribunal] = len(
                {r["codigo"] for r in dados[chave] if r["tribunal"] == tribunal}
            )
        limite = 5 if chave == "classes_ano" else 4
        assert all(n <= limite for n in por_tribunal.values())
        assert all(r["nome"] for r in dados[chave])
    classes_duracao = {
        (r["tribunal"], r["classe_codigo"])
        for r in dados["duracao"]
        if r["classe_codigo"] is not None
    }
    assert len(classes_duracao) <= 15
    assert all(
        r["ano_ajuizamento"] is None or r["ano_ajuizamento"] >= 2016 for r in dados["duracao"]
    )
    assert all(r["n_processos"] >= 5 for r in dados["orgaos"])


def test_duracao_geral_bate_com_a_qualidade(exportado):
    dados = exportado[1]
    geral = {r["tribunal"]: r for r in dados["duracao"] if r["recorte"] == "tribunal"}
    qualidade = {q["tribunal"]: q for q in dados["meta"]["qualidade"]}
    for sigla, linha in geral.items():
        assert linha["n_baixados"] == qualidade[sigla]["baixados"]
        assert linha["mediana_dias_baixa"] > 0


def test_coleta_real_nao_e_marcada_como_sintetica(tmp_path):
    montar(tmp_path, {"tjpi": [[doc("1"), doc("2")]]})
    exportar(tmp_path / "p.duckdb", tmp_path / "dados")
    meta = json.loads((tmp_path / "dados" / "meta.json").read_text("utf-8"))
    assert meta["dados_sinteticos"] is False


def test_exportar_sem_banco_da_erro_claro(tmp_path):
    with pytest.raises(FileNotFoundError, match="transformar"):
        exportar(tmp_path / "nao_existe.duckdb", tmp_path / "dados")


def test_reexportar_sem_mudanca_mantem_gerado_em(tmp_path):
    montar(tmp_path, {"tjpi": [[doc("1"), doc("2")]]})
    caminho = tmp_path / "dados" / "meta.json"
    exportar(tmp_path / "p.duckdb", tmp_path / "dados")
    meta = json.loads(caminho.read_text("utf-8"))
    antigo = "2000-01-01T00:00:00+00:00"

    # Mesmos dados: o carimbo antigo fica, e o arquivo não muda (nada a commitar).
    caminho.write_text(json.dumps({**meta, "gerado_em": antigo}), encoding="utf-8")
    exportar(tmp_path / "p.duckdb", tmp_path / "dados")
    assert json.loads(caminho.read_text("utf-8"))["gerado_em"] == antigo

    # Qualquer outra diferença no meta gera carimbo novo.
    caminho.write_text(json.dumps({**meta, "gerado_em": antigo, "qualidade": []}), encoding="utf-8")
    exportar(tmp_path / "p.duckdb", tmp_path / "dados")
    assert json.loads(caminho.read_text("utf-8"))["gerado_em"] != antigo

    # meta.json corrompido não impede a exportação.
    caminho.write_text("{", encoding="utf-8")
    exportar(tmp_path / "p.duckdb", tmp_path / "dados")
    assert "gerado_em" in json.loads(caminho.read_text("utf-8"))
