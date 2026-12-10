import json
from pathlib import Path

import httpx
import pytest

from panorama_justica.cliente import ClienteDatajud, ErroDatajud, verificar_chave

FIXTURES = Path(__file__).parent / "fixtures"


class Relogio:
    """Relógio falso: `dormir` avança o tempo em vez de esperar."""

    def __init__(self) -> None:
        self.agora = 0.0
        self.esperas: list[float] = []

    def __call__(self) -> float:
        return self.agora

    def dormir(self, segundos: float) -> None:
        self.esperas.append(segundos)
        self.agora += segundos


def criar(handler, relogio: Relogio | None = None, **kwargs) -> tuple[ClienteDatajud, Relogio]:
    relogio = relogio or Relogio()
    cliente = ClienteDatajud(
        "chave-teste",
        http=httpx.Client(transport=httpx.MockTransport(handler)),
        dormir=relogio.dormir,
        relogio=relogio,
        **kwargs,
    )
    return cliente, relogio


def test_envia_cabecalho_e_corpo_e_devolve_json():
    recebido = {}
    resposta_wiki = json.loads((FIXTURES / "resposta_wiki_exemplo1.json").read_text("utf-8"))

    def handler(request: httpx.Request) -> httpx.Response:
        recebido["url"] = str(request.url)
        recebido["auth"] = request.headers["Authorization"]
        recebido["corpo"] = json.loads(request.content)
        return httpx.Response(200, json=resposta_wiki)

    cliente, _ = criar(handler)
    resposta = cliente.buscar("TJPI", {"size": 1})

    assert recebido["url"] == "https://api-publica.datajud.cnj.jus.br/api_publica_tjpi/_search"
    assert recebido["auth"] == "APIKey chave-teste"
    assert recebido["corpo"] == {"size": 1}
    assert resposta["hits"]["hits"][0]["_source"]["numeroProcesso"] == "00008323520184013202"


def test_tenta_de_novo_em_429_e_503_com_backoff():
    respostas = iter([429, 503, 200])

    def handler(request):
        status = next(respostas)
        return httpx.Response(status, json={"hits": {"hits": []}} if status == 200 else {})

    cliente, relogio = criar(handler, intervalo_minimo=0, backoff_base=2.0)
    assert cliente.buscar("tjpi", {}) == {"hits": {"hits": []}}
    assert cliente.requisicoes == 3
    # Backoff exponencial com jitter de até 10%: ~2s e ~4s.
    assert 2.0 <= relogio.esperas[0] <= 2.2
    assert 4.0 <= relogio.esperas[1] <= 4.4


def test_respeita_retry_after():
    respostas = iter(
        [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json={})]
    )
    cliente, relogio = criar(lambda r: next(respostas), intervalo_minimo=0)
    cliente.buscar("tjpi", {})
    assert relogio.esperas == [7.0]


def test_tenta_de_novo_em_timeout():
    chamadas = {"n": 0}

    def handler(request):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            raise httpx.ReadTimeout("demorou", request=request)
        return httpx.Response(200, json={"ok": True})

    cliente, _ = criar(handler, intervalo_minimo=0)
    assert cliente.buscar("tjpi", {}) == {"ok": True}


def test_desiste_apos_max_tentativas():
    cliente, relogio = criar(lambda r: httpx.Response(502), intervalo_minimo=0, max_tentativas=3)
    with pytest.raises(ErroDatajud, match="desisti após 3 tentativas") as erro:
        cliente.buscar("tjpi", {})
    assert erro.value.status == 502
    assert len(relogio.esperas) == 2


def test_nao_tenta_de_novo_com_chave_invalidada():
    corpo = (FIXTURES / "resposta_401_chave_invalidada.json").read_text("utf-8")
    cliente, relogio = criar(lambda r: httpx.Response(401, text=corpo))
    with pytest.raises(ErroDatajud, match="chave recusada") as erro:
        cliente.buscar("tjpi", {})
    assert erro.value.status == 401
    # O corpo do 401 cita o identificador da chave e não pode ir para o log.
    assert "api key" not in str(erro.value).lower()
    assert cliente.requisicoes == 1
    assert relogio.esperas == []


def test_intervalo_minimo_entre_requisicoes():
    cliente, relogio = criar(lambda r: httpx.Response(200, json={}), intervalo_minimo=1.5)
    for _ in range(3):
        cliente.buscar("tjpi", {})
    assert relogio.esperas == [1.5, 1.5]


def test_chave_vazia_e_sigla_invalida():
    with pytest.raises(ValueError):
        ClienteDatajud("")
    cliente, _ = criar(lambda r: httpx.Response(200, json={}))
    with pytest.raises(ValueError):
        cliente.buscar("tj/../pi", {})


def test_verificar_chave_aceita():
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content) == {"size": 0, "track_total_hits": True}
        return httpx.Response(200, json={"hits": {"total": {"value": 1234}, "hits": []}})

    cliente, _ = criar(handler)
    assert verificar_chave(cliente) == ("ok", "tjpi: chave aceita; 1234 documentos no índice")


def test_verificar_chave_recusada_nao_vaza_o_corpo():
    corpo = (FIXTURES / "resposta_401_chave_invalidada.json").read_text("utf-8")
    cliente, _ = criar(lambda r: httpx.Response(401, text=corpo))
    situacao, detalhe = verificar_chave(cliente, "tjma")
    assert situacao == "recusada"
    assert "tjma" in detalhe and "401" in detalhe
    assert "api key" not in detalhe.lower()


def test_verificar_chave_outro_erro():
    cliente, _ = criar(lambda r: httpx.Response(404, text="índice inexistente"), max_tentativas=1)
    assert verificar_chave(cliente)[0] == "erro"
