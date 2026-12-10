"""Testes das regras da silver e da gold (deduplicação, datas, baixa, duração, métricas)."""

from __future__ import annotations

import copy
from datetime import date

import duckdb
import pytest
from servidor_falso import documento

from panorama_justica.bronze import gravar_pagina
from panorama_justica.transformacao import arquivos_sql, renderizar_sql, transformar

REFERENCIA = date(2026, 12, 9)


def mov(codigo: int, data_hora: str, nome: str = "Movimento") -> dict:
    return {"codigo": codigo, "nome": nome, "dataHora": data_hora}


def doc(
    numero: str,
    *,
    grau: str = "G1",
    ajuizamento: str | None = "2020-01-10T00:00:00.000Z",
    movimentos: list | None = None,
    atualizacao: str = "2024-01-01T00:00:00.000Z",
    timestamp: str = "2024-02-01T00:00:00.000Z",
    classe: tuple[int, str] = (7, "Procedimento Comum Cível"),
    orgao: tuple[int, str] = (1001, "1ª Vara Cível de Teresina"),
    assuntos: list | None = None,
    **extras,
) -> dict:
    base = {
        "numeroProcesso": numero,
        "classe": {"codigo": classe[0], "nome": classe[1]},
        "sistema": {"codigo": 1, "nome": "Pje"},
        "formato": {"codigo": 1, "nome": "Eletrônico"},
        "tribunal": "TJPI",
        "dataHoraUltimaAtualizacao": atualizacao,
        "grau": grau,
        "@timestamp": timestamp,
        "dataAjuizamento": ajuizamento,
        "movimentos": movimentos if movimentos is not None else [],
        "id": f"TJPI_{classe[0]}_{grau}_{orgao[0]}_{numero}",
        "nivelSigilo": 0,
        "orgaoJulgador": {"codigoMunicipioIBGE": 2211001, "codigo": orgao[0], "nome": orgao[1]},
        "assuntos": assuntos if assuntos is not None else [{"codigo": 7619, "nome": "Dano Moral"}],
    }
    base.update(extras)
    return base


def montar(tmp_path, paginas: dict[str, list[list[dict]]]):
    """Grava páginas de documentos na bronze (por tribunal) e roda a transformação."""
    for tribunal, lista in paginas.items():
        for numero, docs in enumerate(lista, start=1):
            hits = [{"_id": d.get("id"), "_source": d, "sort": [i]} for i, d in enumerate(docs)]
            gravar_pagina(
                hits, destino=tmp_path / "bronze", tribunal=tribunal, coleta_id="t", pagina=numero
            )
    banco = tmp_path / "p.duckdb"
    contagens = transformar(tmp_path / "bronze", banco, data_referencia=REFERENCIA)
    return duckdb.connect(str(banco), read_only=True), contagens


def linhas(con, sql: str) -> list[dict]:
    cursor = con.execute(sql)
    colunas = [c[0] for c in cursor.description]
    return [dict(zip(colunas, linha, strict=True)) for linha in cursor.fetchall()]


def processo(con, numero: str, grau: str = "G1") -> dict:
    achados = linhas(
        con,
        f"SELECT * FROM silver.processo WHERE numero_processo = '{numero}' AND grau = '{grau}'",
    )
    assert len(achados) == 1, achados
    return achados[0]


# --------------------------------------------------------------------------- renderização


def test_renderizar_sql_troca_marcadores_e_exige_todos():
    sql = "SELECT {{ a }}, {{b}}"
    assert renderizar_sql(sql, {"a": "1", "b": "'x'"}) == "SELECT 1, 'x'"
    with pytest.raises(KeyError):
        renderizar_sql(sql, {"a": "1"})


def test_arquivos_sql_em_ordem():
    nomes = [p.name for p in arquivos_sql()]
    assert nomes == sorted(nomes)
    assert nomes[:3] == ["01_bronze.sql", "02_silver.sql", "03_gold.sql"]


def test_bronze_vazia_da_erro_claro(tmp_path):
    (tmp_path / "bronze").mkdir()
    with pytest.raises(FileNotFoundError, match="coleta"):
        transformar(tmp_path / "bronze", tmp_path / "p.duckdb")


# --------------------------------------------------------------------------- deduplicação


def test_deduplica_por_numero_e_grau_ficando_com_a_atualizacao_mais_recente(tmp_path):
    antigo = doc("1", atualizacao="2023-01-01T00:00:00.000Z", classe=(7, "Antiga"))
    novo = doc("1", atualizacao="2024-06-01T00:00:00.000Z", classe=(436, "Nova"))
    outro_grau = doc("1", grau="G2", classe=(198, "Apelação Cível"))
    con, _ = montar(tmp_path, {"tjpi": [[antigo, outro_grau], [novo]]})

    assert con.execute("SELECT count(*) FROM silver.processo").fetchone()[0] == 2
    assert processo(con, "1")["classe_nome"] == "Nova"
    assert processo(con, "1", "G2")["classe_codigo"] == 198
    qualidade = linhas(con, "SELECT * FROM gold.qualidade")[0]
    assert qualidade["documentos_bronze"] == 3
    assert qualidade["duplicados_descartados"] == 1


def test_mesma_pagina_coletada_duas_vezes_nao_duplica(tmp_path):
    docs = [doc(str(i)) for i in range(5)]
    for numero in (1, 2):
        hits = [{"_id": d["id"], "_source": d, "sort": [0]} for d in docs]
        gravar_pagina(
            hits, destino=tmp_path / "bronze", tribunal="tjpi", coleta_id=f"c{numero}", pagina=1
        )
    transformar(tmp_path / "bronze", tmp_path / "p.duckdb", data_referencia=REFERENCIA)
    con = duckdb.connect(str(tmp_path / "p.duckdb"), read_only=True)
    assert con.execute("SELECT count(*) FROM silver.processo").fetchone()[0] == 5
    assert con.execute("SELECT count(*) FROM silver.assunto").fetchone()[0] == 5


def test_empate_na_atualizacao_desempata_pelo_timestamp(tmp_path):
    a = doc("9", timestamp="2024-01-01T00:00:00.000Z", classe=(1, "Velho"))
    b = doc("9", timestamp="2024-03-01T00:00:00.000Z", classe=(2, "Recente"))
    con, _ = montar(tmp_path, {"tjpi": [[a, b]]})
    assert processo(con, "9")["classe_nome"] == "Recente"


def test_mesmo_numero_em_tribunais_diferentes_nao_se_mistura(tmp_path):
    con, _ = montar(tmp_path, {"tjpi": [[doc("5")]], "tjma": [[doc("5")]]})
    tribunais = con.execute("SELECT tribunal FROM silver.processo ORDER BY 1").fetchall()
    assert tribunais == [("TJMA",), ("TJPI",)]


def test_documento_sem_numero_fica_de_fora_e_e_contado(tmp_path):
    con, _ = montar(tmp_path, {"tjpi": [[doc("1"), doc(""), doc("  ")]]})
    assert con.execute("SELECT count(*) FROM silver.processo").fetchone()[0] == 1
    assert linhas(con, "SELECT * FROM gold.qualidade")[0]["documentos_sem_numero"] == 2


# --------------------------------------------------------------------------- datas


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        ("2018-10-29T00:00:00.000Z", date(2018, 10, 29)),
        ("20181029000000", date(2018, 10, 29)),
        ("20181029", date(2018, 10, 29)),
        ("2018-10-29", date(2018, 10, 29)),
        ("1540771200000", date(2018, 10, 29)),
        ("lixo", None),
        ("", None),
        (None, None),
        ("19000101000000", None),  # antes de 1950: implausível
        ("20991231000000", None),  # depois da data de referência
    ],
)
def test_datas_de_ajuizamento_em_varios_formatos(tmp_path, bruto, esperado):
    con, _ = montar(tmp_path, {"tjpi": [[doc("1", ajuizamento=bruto)]]})
    p = processo(con, "1")
    assert p["data_ajuizamento"] == esperado
    assert p["ano_ajuizamento"] == (esperado.year if esperado else None)


# --------------------------------------------------------------------------- baixa e duração


def test_duracao_ate_a_primeira_baixa_depois_do_ajuizamento(tmp_path):
    movimentos = [
        mov(26, "2020-01-11T10:00:00.000Z", "Distribuição"),
        mov(22, "2019-05-01T00:00:00.000Z", "Baixa Definitiva"),  # antes do ajuizamento
        mov(22, "2020-04-20T00:00:00.000Z", "Baixa Definitiva"),
        mov(246, "2020-06-01T00:00:00.000Z", "Definitivo"),
        mov(848, "2021-01-01T00:00:00.000Z", "Trânsito em julgado"),
    ]
    con, _ = montar(tmp_path, {"tjpi": [[doc("1", movimentos=movimentos)]]})
    p = processo(con, "1")
    assert p["situacao"] == "baixado"
    assert p["data_baixa"] == date(2020, 4, 20)
    assert p["duracao_dias"] == (date(2020, 4, 20) - date(2020, 1, 10)).days
    assert p["qtd_movimentos"] == 5
    assert p["data_primeiro_movimento"] == date(2019, 5, 1)
    assert p["data_ultimo_movimento"] == date(2021, 1, 1)


def test_arquivamento_definitivo_tambem_conta_como_baixa(tmp_path):
    movimentos = [mov(246, "2020-03-10T00:00:00.000Z", "Definitivo")]
    con, _ = montar(tmp_path, {"tjpi": [[doc("1", movimentos=movimentos)]]})
    p = processo(con, "1")
    assert (p["situacao"], p["duracao_dias"]) == ("baixado", 60)


def test_pendente_usa_tempo_ate_o_ultimo_movimento(tmp_path):
    movimentos = [
        mov(26, "2020-01-10T10:00:00.000Z"),
        mov(11010, "2020-02-09T10:00:00.000Z"),
        mov(22, "2019-01-01T00:00:00.000Z"),  # baixa antes do ajuizamento: ignorada
    ]
    con, _ = montar(tmp_path, {"tjpi": [[doc("1", movimentos=movimentos)]]})
    p = processo(con, "1")
    assert p["situacao"] == "pendente"
    assert p["data_baixa"] is None
    assert p["duracao_dias"] == 30


def test_duracao_negativa_ou_sem_movimento_vira_nulo(tmp_path):
    so_antes = [mov(26, "2019-12-01T00:00:00.000Z")]
    con, _ = montar(
        tmp_path,
        {"tjpi": [[doc("1", movimentos=so_antes), doc("2", movimentos=[])]]},
    )
    assert processo(con, "1")["duracao_dias"] is None
    sem = processo(con, "2")
    assert (sem["qtd_movimentos"], sem["duracao_dias"], sem["situacao"]) == (0, None, "pendente")


def test_movimento_com_data_futura_e_ignorado_na_baixa(tmp_path):
    movimentos = [mov(22, "2099-01-01T00:00:00.000Z")]
    con, _ = montar(tmp_path, {"tjpi": [[doc("1", movimentos=movimentos)]]})
    assert processo(con, "1")["situacao"] == "pendente"
    m = linhas(con, "SELECT * FROM silver.movimento")[0]
    assert m["data_hora"] is None and m["movimento_codigo"] == 22


# --------------------------------------------------------------------------- formatos tolerados


def test_listas_aninhadas_objeto_solto_e_campos_ausentes(tmp_path):
    aninhado = doc(
        "1",
        movimentos=[
            mov(26, "2020-01-11T00:00:00.000Z"),
            [mov(60, "2020-01-12T00:00:00.000Z"), mov(22, "2020-02-09T00:00:00.000Z")],
            "lixo",
        ],
    )
    solto = doc("2", assuntos={"codigo": 10, "nome": "Assunto solto"})
    sem_listas = doc("3")
    del sem_listas["movimentos"]
    del sem_listas["assuntos"]
    con, _ = montar(tmp_path, {"tjpi": [[aninhado, solto, sem_listas]]})

    ordens = con.execute(
        "SELECT ordem, movimento_codigo FROM silver.movimento WHERE numero_processo = '1' "
        "ORDER BY ordem"
    ).fetchall()
    assert ordens == [(1, 26), (2, 60), (3, 22)]
    assert processo(con, "1")["situacao"] == "baixado"
    assuntos = con.execute(
        "SELECT assunto_codigo FROM silver.assunto WHERE numero_processo = '2'"
    ).fetchall()
    assert assuntos == [(10,)]
    assert processo(con, "3")["qtd_movimentos"] == 0
    assert linhas(con, "SELECT * FROM gold.qualidade")[0]["sem_assunto"] == 1


def test_movimento_guarda_orgao_do_movimento(tmp_path):
    m = mov(26, "2020-01-11T00:00:00.000Z")
    m["orgaoJulgador"] = {"codigoOrgao": 77, "nomeOrgao": "Vara X"}
    con, _ = montar(tmp_path, {"tjpi": [[doc("1", movimentos=[m])]]})
    linha = linhas(con, "SELECT * FROM silver.movimento")[0]
    assert (linha["orgao_codigo"], linha["orgao_nome"]) == (77, "Vara X")


# --------------------------------------------------------------------------- gold


def _baixado(numero: str, dias: int, **kw) -> dict:
    data = date.fromordinal(date(2020, 1, 10).toordinal() + dias)
    return doc(numero, movimentos=[mov(22, f"{data.isoformat()}T00:00:00.000Z")], **kw)


def test_gold_duracao_medianas_por_recorte(tmp_path):
    juizado = (436, "Procedimento do Juizado Especial Cível")
    docs = [
        _baixado("1", 10),
        _baixado("2", 20),
        _baixado("3", 30),
        _baixado("4", 100, grau="JE", classe=juizado),
        doc("5", movimentos=[mov(26, "2020-03-10T00:00:00.000Z")]),  # pendente, idade 60
    ]
    con, _ = montar(tmp_path, {"tjpi": [docs]})

    geral = linhas(con, "SELECT * FROM gold.duracao WHERE recorte = 'tribunal'")
    assert len(geral) == 1
    g = geral[0]
    assert (g["n_processos"], g["n_baixados"], g["taxa_baixa"]) == (5, 4, 0.8)
    assert g["mediana_dias_baixa"] == 25.0
    assert (g["p25_dias_baixa"], g["p75_dias_baixa"]) == (17.5, 47.5)
    assert g["media_dias_baixa"] == 40.0
    assert (g["n_pendentes_com_idade"], g["mediana_idade_pendentes"]) == (1, 60.0)

    por_grau = {
        r["grau"]: r
        for r in linhas(con, "SELECT * FROM gold.duracao WHERE recorte='tribunal+grau'")
    }
    assert por_grau["G1"]["mediana_dias_baixa"] == 20.0
    assert por_grau["JE"]["mediana_dias_baixa"] == 100.0

    recortes = {r[0] for r in con.execute("SELECT DISTINCT recorte FROM gold.duracao").fetchall()}
    assert recortes == {
        "tribunal",
        "tribunal+grau",
        "tribunal+classe",
        "tribunal+ano",
        "tribunal+grau+classe",
        "tribunal+grau+ano",
    }
    classe_436 = linhas(
        con, "SELECT * FROM gold.duracao WHERE recorte='tribunal+classe' AND classe_codigo=436"
    )
    assert classe_436[0]["n_processos"] == 1


def test_gold_entradas_assuntos_orgaos_e_sistemas(tmp_path):
    docs = [
        doc("1", ajuizamento="2019-05-01", assuntos=[{"codigo": 1, "nome": "A"}]),
        doc(
            "2",
            ajuizamento="2020-05-01",
            assuntos=[{"codigo": 1, "nome": "A"}, {"codigo": 2, "nome": "B"}],
            orgao=(2002, "Vara Única de Picos"),
        ),
        doc("3", ajuizamento="2020-07-01", classe=(7, "Proc. Comum (grafia antiga)")),
        doc("4", ajuizamento="2020-08-01", formato=None, sistema={"codigo": 3, "nome": "SAJ"}),
    ]
    con, _ = montar(tmp_path, {"tjpi": [docs]})

    entradas = con.execute(
        "SELECT ano_ajuizamento, n_processos FROM gold.entradas_ano ORDER BY 1"
    ).fetchall()
    assert entradas == [(2019, 1), (2020, 3)]
    assuntos_2020 = con.execute(
        "SELECT assunto_codigo, n_processos FROM gold.entradas_ano_assunto "
        "WHERE ano_ajuizamento = 2020 ORDER BY 1"
    ).fetchall()
    assert assuntos_2020 == [(1, 1), (2, 1), (7619, 2)]
    assert con.execute(
        "SELECT classe_nome FROM gold.dim_classe WHERE classe_codigo = 7"
    ).fetchone() == ("Procedimento Comum Cível",)

    orgaos = con.execute("SELECT orgao_codigo, n_processos FROM gold.orgao").fetchall()
    assert orgaos == [(1001, 3), (2002, 1)]
    sistemas = con.execute(
        "SELECT formato, sistema, sum(n_processos) FROM gold.formato_sistema GROUP BY ALL "
        "ORDER BY 1, 2"
    ).fetchall()
    assert sistemas == [("Eletrônico", "Pje", 3), ("Não informado", "SAJ", 1)]


def test_transformar_e_idempotente(tmp_path):
    docs = [documento(i) for i in range(30)]
    con, primeira = montar(tmp_path, {"tjpi": [docs]})
    antes = con.execute("SELECT * FROM gold.duracao ORDER BY ALL").fetchall()
    con.close()
    segunda = transformar(tmp_path / "bronze", tmp_path / "p.duckdb", data_referencia=REFERENCIA)
    assert primeira == segunda
    con = duckdb.connect(str(tmp_path / "p.duckdb"), read_only=True)
    assert con.execute("SELECT * FROM gold.duracao ORDER BY ALL").fetchall() == antes
    assert not (tmp_path / "p.duckdb.tmp").exists()


def test_exemplo_da_wiki_passa_pelo_pipeline(tmp_path):
    import json
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "resposta_wiki_exemplo1.json"
    resposta = json.loads(fixture.read_text(encoding="utf-8"))
    docs = [copy.deepcopy(h["_source"]) for h in resposta["hits"]["hits"]]
    con, _ = montar(tmp_path, {"trf1": [docs]})
    p = processo(con, "00008323520184013202", "JE")
    assert p["data_ajuizamento"] == date(2018, 10, 29)
    assert p["classe_codigo"] == 436
    assert p["sistema_nome"] == "Pje"
    assert p["qtd_movimentos"] >= 2


# --------------------------------------------------------------------------- casos de borda


def test_grau_ausente_vira_ni_e_entra_nas_juncoes(tmp_path):
    sem_grau = doc("1", grau=None)
    minusculo = doc("2", grau=" g1 ")
    con, _ = montar(tmp_path, {"tjpi": [[sem_grau, minusculo]]})
    graus = con.execute("SELECT numero_processo, grau FROM silver.processo ORDER BY 1").fetchall()
    assert graus == [("1", "NI"), ("2", "G1")]
    assert linhas(con, "SELECT * FROM gold.qualidade")[0]["sem_assunto"] == 0
    assunto = con.execute("SELECT n_processos FROM gold.entradas_ano_assunto").fetchall()
    assert assunto == [(2,)]
    por_grau = con.execute(
        "SELECT grau FROM gold.duracao WHERE recorte = 'tribunal+grau' ORDER BY 1"
    ).fetchall()
    assert por_grau == [("G1",), ("NI",)]


def test_numero_do_processo_e_normalizado_antes_de_deduplicar(tmp_path):
    formatado = doc("0000832-35.2018.4.01.3202", atualizacao="2023-01-01T00:00:00.000Z")
    cru = doc(" 00008323520184013202 ", atualizacao="2024-01-01T00:00:00.000Z")
    lixo = doc("sem número")
    con, _ = montar(tmp_path, {"tjpi": [[formatado, cru, lixo]]})
    numeros = con.execute("SELECT numero_processo FROM silver.processo").fetchall()
    assert numeros == [("00008323520184013202",)]
    q = linhas(con, "SELECT * FROM gold.qualidade")[0]
    assert (q["documentos_sem_numero"], q["duplicados_descartados"]) == (1, 1)


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [("201810291430", date(2018, 10, 29)), ("1540771200000", date(2018, 10, 29))],
)
def test_doze_digitos_e_compacto_treze_e_milissegundos(tmp_path, bruto, esperado):
    from panorama_justica.bronze import ano_ajuizamento

    con, _ = montar(tmp_path, {"tjpi": [[doc("1", ajuizamento=bruto)]]})
    assert processo(con, "1")["data_ajuizamento"] == esperado
    assert ano_ajuizamento(bruto) == esperado.year  # bronze e silver concordam


def test_caminho_com_colchetes_e_acentos(tmp_path):
    pasta = tmp_path / "teste [1]" / "Área"
    pasta.mkdir(parents=True)
    _con, contagens = montar(pasta, {"tjpi": [[doc("1")]]})
    assert contagens["silver.processo"] == 1


def test_wal_antigo_do_banco_e_descartado(tmp_path):
    con, _ = montar(tmp_path, {"tjpi": [[doc("1")]]})
    con.close()
    (tmp_path / "p.duckdb.wal").write_bytes(b"wal velho e incompativel")
    transformar(tmp_path / "bronze", tmp_path / "p.duckdb", data_referencia=REFERENCIA)
    with duckdb.connect(str(tmp_path / "p.duckdb"), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM silver.processo").fetchone()[0] == 1


def test_qualidade_com_tribunal_sem_processos_validos(tmp_path):
    con, _ = montar(tmp_path, {"tjpi": [[doc("1")]], "tjma": [[doc("")]]})
    q = {r["tribunal"]: r for r in linhas(con, "SELECT * FROM gold.qualidade")}
    assert q["TJMA"]["processos"] == 0 and q["TJMA"]["documentos_sem_numero"] == 1
    assert q["TJPI"]["processos"] == 1


def test_baixado_sem_data_de_ajuizamento_fica_fora_da_duracao(tmp_path):
    movimentos = [mov(22, "2020-04-20T00:00:00.000Z")]
    con, _ = montar(tmp_path, {"tjpi": [[doc("1", ajuizamento=None, movimentos=movimentos)]]})
    p = processo(con, "1")
    assert (p["situacao"], p["duracao_dias"]) == ("baixado", None)
    assert con.execute("SELECT count(*) FROM gold.duracao").fetchone()[0] == 0
