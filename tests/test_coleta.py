import json
from datetime import date

import httpx
import pyarrow.parquet as pq
import pytest
from servidor_falso import ServidorFalso, documento
from servidor_falso import _millis as _ms

from panorama_justica.cliente import ClienteDatajud, ErroDatajud
from panorama_justica.coleta import Checkpoint, coletar, identificar_coleta, montar_consulta


def cliente_para(servidor: ServidorFalso) -> ClienteDatajud:
    return ClienteDatajud(
        "chave-teste",
        http=httpx.Client(transport=servidor.transporte()),
        intervalo_minimo=0,
        dormir=lambda s: None,
    )


def ler_bronze(pasta):
    arquivos = sorted(pasta.rglob("*.parquet"))
    linhas = []
    for arquivo in arquivos:
        linhas += pq.read_table(arquivo).to_pylist()
    return arquivos, linhas


def test_montar_consulta_com_periodo_e_search_after():
    corpo = montar_consulta(
        tamanho=500, inicio=date(2015, 1, 1), fim=date(2015, 12, 31), search_after=[123]
    )
    assert corpo == {
        "size": 500,
        "query": {
            "bool": {
                "filter": [
                    {
                        "range": {
                            "dataAjuizamento": {
                                "gte": "2015-01-01",
                                "lte": "2015-12-31",
                                "format": "yyyy-MM-dd",
                            }
                        }
                    }
                ]
            }
        },
        "sort": [{"@timestamp": {"order": "asc"}}],
        "search_after": [123],
    }


def test_montar_consulta_sem_periodo_e_validacoes():
    corpo = montar_consulta(tamanho=10, contar_total=True)
    assert corpo["query"] == {"match_all": {}}
    assert corpo["track_total_hits"] is True
    assert "search_after" not in corpo
    with pytest.raises(ValueError):
        montar_consulta(tamanho=0)
    with pytest.raises(ValueError):
        montar_consulta(tamanho=10_001)
    with pytest.raises(ValueError):
        montar_consulta(tamanho=10, inicio=date(2020, 1, 1), fim=date(2019, 1, 1))


def test_identificar_coleta():
    assert identificar_coleta("TJPI", date(2015, 1, 1), None) == "tjpi_2015-01-01_fim"
    assert identificar_coleta("tjma", None, None) == "tjma_inicio_fim"


def test_coleta_completa_pagina_e_particiona(tmp_path):
    servidor = ServidorFalso([documento(i) for i in range(25)])
    resultado = coletar(
        cliente_para(servidor),
        "tjpi",
        destino_bronze=tmp_path / "bronze",
        dir_checkpoints=tmp_path / "ckpt",
        tamanho_pagina=10,
    )
    assert resultado.coletados == 25
    assert resultado.concluida
    assert resultado.paginas == 3
    assert resultado.total_estimado == 25
    # Só a primeira consulta pede a contagem total; as seguintes usam search_after.
    assert servidor.consultas[0].get("track_total_hits") is True
    assert "track_total_hits" not in servidor.consultas[1]

    arquivos, linhas = ler_bronze(tmp_path / "bronze")
    assert len(linhas) == 25
    assert len({linha["id"] for linha in linhas}) == 25
    partes = {a.relative_to(tmp_path / "bronze").parts[:2] for a in arquivos}
    assert ("tribunal=TJPI", "ano_ajuizamento=2016") in partes
    assert all(p[0] == "tribunal=TJPI" for p in partes)
    doc = json.loads(linhas[0]["documento"])
    assert doc["numeroProcesso"] == linhas[0]["numero_processo"]


def test_search_after_usa_sort_do_ultimo_hit(tmp_path):
    servidor = ServidorFalso([documento(i) for i in range(5)])
    coletar(
        cliente_para(servidor),
        "tjpi",
        destino_bronze=tmp_path / "b",
        dir_checkpoints=tmp_path / "c",
        tamanho_pagina=2,
    )
    ultimos = [c.get("search_after") for c in servidor.consultas]
    assert ultimos[0] is None
    assert ultimos[1] is not None and ultimos[2] is not None
    assert ultimos[1][0] < ultimos[2][0]


def test_limite_e_retomada_pelo_checkpoint(tmp_path):
    servidor = ServidorFalso([documento(i) for i in range(23)])
    args = {
        "destino_bronze": tmp_path / "bronze",
        "dir_checkpoints": tmp_path / "ckpt",
        "tamanho_pagina": 5,
    }
    parcial = coletar(cliente_para(servidor), "tjpi", max_documentos=12, **args)
    assert parcial.coletados == 12
    assert not parcial.concluida
    # A última página pedida foi encurtada para não passar do limite.
    assert servidor.consultas[-1]["size"] == 2

    ckpt = Checkpoint.carregar(tmp_path / "ckpt" / "tjpi_inicio_fim.json")
    assert ckpt is not None and ckpt.coletados == 12 and ckpt.pagina == 3

    final = coletar(cliente_para(servidor), "tjpi", **args)
    assert final.coletados == 23
    assert final.concluida
    _, linhas = ler_bronze(tmp_path / "bronze")
    assert len(linhas) == 23
    assert len({linha["id"] for linha in linhas}) == 23

    # Rodar de novo uma coleta concluída não faz requisições nem duplica dados.
    antes = len(servidor.consultas)
    repetida = coletar(cliente_para(servidor), "tjpi", **args)
    assert repetida.paginas == 0
    assert len(servidor.consultas) == antes


def test_queda_no_meio_retoma_sem_duplicar(tmp_path):
    docs = [documento(i) for i in range(12)]
    args = {
        "destino_bronze": tmp_path / "bronze",
        "dir_checkpoints": tmp_path / "ckpt",
        "tamanho_pagina": 5,
    }

    class Queda(ServidorFalso):
        def _responder(self, request):
            if len(self.consultas) == 2:
                return httpx.Response(400, json={"error": "queda simulada"})
            return super()._responder(request)

    with pytest.raises(ErroDatajud):
        coletar(cliente_para(Queda(docs)), "tjpi", **args)
    _, linhas = ler_bronze(tmp_path / "bronze")
    assert len(linhas) == 10

    final = coletar(cliente_para(ServidorFalso(docs)), "tjpi", **args)
    assert final.concluida and final.coletados == 12
    _, linhas = ler_bronze(tmp_path / "bronze")
    assert sorted(linha["id"] for linha in linhas) == sorted(d["id"] for d in docs)


def test_regravar_pagina_substitui_arquivo(tmp_path):
    docs = [documento(i) for i in range(4)]
    args = {
        "destino_bronze": tmp_path / "bronze",
        "dir_checkpoints": tmp_path / "ckpt",
        "tamanho_pagina": 10,
    }
    coletar(cliente_para(ServidorFalso(docs)), "tjpi", **args)
    coletar(cliente_para(ServidorFalso(docs)), "tjpi", recomecar=True, **args)
    _, linhas = ler_bronze(tmp_path / "bronze")
    assert len(linhas) == 4


def test_filtro_de_periodo_e_data_iso(tmp_path):
    docs = [documento(i) for i in range(10)]
    docs.append(documento(99, ajuizamento="2017-03-15T00:00:00.000Z"))
    servidor = ServidorFalso(docs)
    resultado = coletar(
        cliente_para(servidor),
        "tjpi",
        destino_bronze=tmp_path / "bronze",
        dir_checkpoints=tmp_path / "ckpt",
        inicio=date(2017, 1, 1),
        fim=date(2017, 12, 31),
        tamanho_pagina=100,
    )
    _, linhas = ler_bronze(tmp_path / "bronze")
    assert resultado.coletados == len(linhas) > 0
    assert resultado.coleta_id == "tjpi_2017-01-01_2017-12-31"
    assert all(linha["data_ajuizamento"].startswith("2017") for linha in linhas), (
        "o servidor falso só devolve ajuizamentos de 2017"
    )
    assert any(linha["data_ajuizamento"] == "2017-03-15T00:00:00.000Z" for linha in linhas)


def test_coleta_vazia(tmp_path):
    resultado = coletar(
        cliente_para(ServidorFalso([])),
        "tjce",
        destino_bronze=tmp_path / "bronze",
        dir_checkpoints=tmp_path / "ckpt",
    )
    assert resultado.coletados == 0 and resultado.concluida
    assert not (tmp_path / "bronze").exists()


def test_atualizacao_e_coleta_separada_e_reabre(tmp_path):
    from datetime import UTC, datetime, timedelta

    from panorama_justica.coleta import RECUO_REABERTURA_MS, cursor_inicial

    # Documentos indexados de 2 em 2 horas: o recuo de 1 hora só alcança o último.
    base = datetime(2024, 1, 1, tzinfo=UTC)
    docs = [documento(i, timestamp=base + timedelta(hours=2 * i)) for i in range(8)]
    ultimo_ms = _ms(docs[-1]["@timestamp"])
    servidor = ServidorFalso(docs)
    args = {
        "destino_bronze": tmp_path / "bronze",
        "dir_checkpoints": tmp_path / "ckpt",
        "tamanho_pagina": 5,
        "atualizacao": True,
    }
    # A primeira atualização parte do indexado a partir de `indexados_desde`, não do começo.
    inicial = coletar(
        cliente_para(servidor), "tjpi", novos=100, indexados_desde=date(2024, 1, 1), **args
    )
    assert inicial.coleta_id == "tjpi_inicio_fim_atualizacao"
    assert servidor.consultas[0]["search_after"] == cursor_inicial(date(2024, 1, 1))
    assert inicial.concluida and inicial.coletados == 8
    assert (tmp_path / "ckpt" / "tjpi_inicio_fim_atualizacao.json").exists()

    # Sem nada novo, a reabertura recua o cursor e só traz de novo o último documento
    # (a cópia repetida some na deduplicação da silver).
    vazio = coletar(cliente_para(servidor), "tjpi", novos=100, **args)
    assert vazio.paginas == 1 and vazio.concluida and vazio.coletados == 9
    assert servidor.consultas[-1]["search_after"] == [ultimo_ms - RECUO_REABERTURA_MS]
    assert servidor.consultas[-1]["track_total_hits"] is True

    # Um mês depois: três processos novos e um antigo atualizado (novo @timestamp).
    depois = datetime(2025, 1, 1, tzinfo=UTC)
    atualizado = documento(2, timestamp=depois)
    atualizado["dataHoraUltimaAtualizacao"] = "2025-01-01T00:00:00.000Z"
    novos_docs = [documento(i, timestamp=depois + timedelta(hours=i)) for i in (20, 21, 22)]
    servidor.documentos = sorted(
        [d for d in docs if d is not docs[2]] + [atualizado, *novos_docs],
        key=lambda d: _ms(d["@timestamp"]),
    )

    # O limite de 3 inclui a cópia do último documento trazida pelo recuo.
    parcial = coletar(cliente_para(servidor), "tjpi", novos=3, **args)
    assert parcial.coletados == 12 and not parcial.concluida
    assert servidor.consultas[-1]["search_after"] == [ultimo_ms - RECUO_REABERTURA_MS]

    # A coleta não foi concluída, então a próxima continua do cursor, sem recuar.
    final = coletar(cliente_para(servidor), "tjpi", novos=3, **args)
    assert final.coletados == 14 and final.concluida
    assert servidor.consultas[-1]["search_after"] == [_ms(novos_docs[0]["@timestamp"])]
    _, linhas = ler_bronze(tmp_path / "bronze")
    assert len(linhas) == 14
    versoes = [json.loads(linha["documento"]) for linha in linhas if linha["id"] == docs[2]["id"]]
    datas = sorted(v["dataHoraUltimaAtualizacao"] for v in versoes)
    assert datas == ["2024-05-01T10:00:00.000Z", "2025-01-01T00:00:00.000Z"]


def test_atualizacao_comeca_31_dias_antes_de_hoje(tmp_path):
    from datetime import UTC, datetime

    from panorama_justica.coleta import cursor_inicial

    antigo = documento(0, timestamp=datetime(2026, 1, 1, tzinfo=UTC))
    recente = documento(1, timestamp=datetime(2026, 11, 20, tzinfo=UTC))
    servidor = ServidorFalso([antigo, recente])
    resultado = coletar(
        cliente_para(servidor),
        "tjpi",
        destino_bronze=tmp_path / "b",
        dir_checkpoints=tmp_path / "c",
        atualizacao=True,
        hoje=date(2026, 12, 10),
    )
    assert servidor.consultas[0]["search_after"] == cursor_inicial(date(2026, 11, 9))
    assert resultado.coletados == 1
    _, linhas = ler_bronze(tmp_path / "b")
    assert [linha["id"] for linha in linhas] == [recente["id"]]


def test_reabertura_sem_hits_nao_recua_o_cursor_de_vez(tmp_path):
    from datetime import UTC, datetime

    doc = documento(0, timestamp=datetime(2024, 1, 1, tzinfo=UTC))
    servidor = ServidorFalso([doc])
    args = {
        "destino_bronze": tmp_path / "b",
        "dir_checkpoints": tmp_path / "c",
        "atualizacao": True,
        "indexados_desde": date(2023, 1, 1),
    }
    coletar(cliente_para(servidor), "tjpi", **args)
    caminho = tmp_path / "c" / "tjpi_inicio_fim_atualizacao.json"
    cursor = Checkpoint.carregar(caminho).search_after
    # O documento sai do índice: a reabertura não acha nada e o cursor fica onde estava.
    servidor.documentos = []
    resultado = coletar(cliente_para(servidor), "tjpi", **args)
    assert resultado.concluida and resultado.paginas == 0
    assert Checkpoint.carregar(caminho).search_after == cursor


def test_novos_na_coleta_base_avanca_sem_reabrir(tmp_path):
    servidor = ServidorFalso([documento(i) for i in range(10)])
    args = {"destino_bronze": tmp_path / "b", "dir_checkpoints": tmp_path / "c"}
    primeira = coletar(cliente_para(servidor), "tjpi", novos=4, tamanho_pagina=3, **args)
    assert primeira.coletados == 4 and not primeira.concluida
    # `novos` conta só esta execução; `max_documentos` conta o acumulado.
    segunda = coletar(
        cliente_para(servidor), "tjpi", novos=8, max_documentos=7, tamanho_pagina=3, **args
    )
    assert segunda.coletados == 7 and not segunda.concluida
    terceira = coletar(cliente_para(servidor), "tjpi", novos=100, tamanho_pagina=3, **args)
    assert terceira.coletados == 10 and terceira.concluida
    # Concluída e sem `atualizacao`: não reabre nem consulta a API.
    consultas = len(servidor.consultas)
    quarta = coletar(cliente_para(servidor), "tjpi", novos=100, tamanho_pagina=3, **args)
    assert quarta.paginas == 0 and quarta.coletados == 10
    assert len(servidor.consultas) == consultas
    with pytest.raises(ValueError):
        coletar(cliente_para(servidor), "tjpi", novos=0, **args)


def test_recuar_cursor_e_cursor_como_data():
    from datetime import UTC, datetime

    from panorama_justica.coleta import cursor_como_data, cursor_inicial, recuar_cursor

    assert recuar_cursor([10_000, "x"], margem_ms=3_000) == [7_000, "x"]
    assert recuar_cursor([1_000], margem_ms=3_000) == [0]
    assert recuar_cursor(None) is None and recuar_cursor([]) == []
    assert recuar_cursor(["abc"]) == ["abc"] and recuar_cursor([True]) == [True]
    assert cursor_inicial(date(2024, 1, 1)) == [1_704_067_200_000 - 1]
    assert cursor_como_data([1_704_067_200_000]) == datetime(2024, 1, 1, tzinfo=UTC)
    assert cursor_como_data(["abc"]) is None and cursor_como_data(None) is None
    assert cursor_como_data([10**20]) is None
