import json
from datetime import date

import httpx
import pyarrow.parquet as pq
import pytest
from servidor_falso import ServidorFalso, documento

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
