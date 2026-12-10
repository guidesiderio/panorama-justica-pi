from datetime import UTC, datetime

import httpx
import pytest

from panorama_justica.bronze import ANO_DESCONHECIDO, ano_ajuizamento, interpretar_data
from panorama_justica.config import extrair_chave_da_wiki, obter_chave, url_busca
from panorama_justica.perfil import perfil_markdown, perfilar


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("2018-10-29T00:00:00.000Z", datetime(2018, 10, 29, tzinfo=UTC)),
        ("20181029000000", datetime(2018, 10, 29, tzinfo=UTC)),
        ("20181029153012", datetime(2018, 10, 29, 15, 30, 12, tzinfo=UTC)),
        ("20181029", datetime(2018, 10, 29, tzinfo=UTC)),
        ("2018-10-29", datetime(2018, 10, 29, tzinfo=UTC)),
        (1540771200000, datetime(2018, 10, 29, tzinfo=UTC)),
        ("20181399000000", None),
        ("lixo", None),
        ("", None),
        (None, None),
        (True, None),
    ],
)
def test_interpretar_data(valor, esperado):
    assert interpretar_data(valor) == esperado


def test_ano_ajuizamento_descarta_implausiveis():
    assert ano_ajuizamento("20190101000000") == 2019
    assert ano_ajuizamento("18000101000000") == ANO_DESCONHECIDO
    assert ano_ajuizamento("29990101000000") == ANO_DESCONHECIDO
    assert ano_ajuizamento(None) == ANO_DESCONHECIDO


def test_url_busca():
    assert url_busca("TJMA").endswith("/api_publica_tjma/_search")
    with pytest.raises(ValueError):
        url_busca("tj ma")


HTML_WIKI = """
<p>APIKey atual :</p><pre><code>Authorization: APIKey
<span>abcDEF123456789xyzABCDEFG==</span></code></pre>
"""


def test_extrair_chave_da_wiki():
    assert extrair_chave_da_wiki(HTML_WIKI) == "abcDEF123456789xyzABCDEFG=="
    assert extrair_chave_da_wiki("<p>nada aqui</p>") is None


def test_obter_chave_prefere_env(monkeypatch):
    monkeypatch.setenv("DATAJUD_API_KEY", "da-env")
    assert obter_chave() == "da-env"


def test_obter_chave_cai_na_wiki(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("DATAJUD_API_KEY", raising=False)
    http = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, text=HTML_WIKI))
    )
    assert obter_chave(http) == "abcDEF123456789xyzABCDEFG=="

    vazio = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="")))
    with pytest.raises(RuntimeError, match="DATAJUD_API_KEY"):
        obter_chave(vazio)


def test_perfil_de_campos():
    docs = [
        {"a": 1, "b": {"c": "x"}, "lista": [{"k": 1}, {"k": 2}]},
        {"a": 2, "lista": []},
    ]
    perfis = {p.caminho: p for p in perfilar(docs)}
    assert perfis["a"].presentes == 2
    assert perfis["b.c"].presentes == 1
    assert perfis["lista[].k"].tipos["int"] == 2
    assert perfis["a"].exemplos == ["1", "2"]
    tabela = perfil_markdown(list(perfis.values()), total=2)
    assert "| `b.c` | 50% | str (1) | `x` |" in tabela
