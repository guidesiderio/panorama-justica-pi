"""Cliente HTTP da API Pública do DataJud com retry, backoff e limite de taxa."""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from typing import Any

import httpx

from panorama_justica.config import url_busca

log = logging.getLogger(__name__)

# Respostas que valem nova tentativa: excesso de requisições e falhas do servidor.
STATUS_RETENTAVEIS = {408, 429, 500, 502, 503, 504}


class ErroDatajud(RuntimeError):
    """Falha definitiva ao consultar a API (sem nova tentativa possível)."""

    def __init__(self, mensagem: str, status: int | None = None) -> None:
        super().__init__(mensagem)
        self.status = status


class ClienteDatajud:
    """Faz consultas `_search` respeitando um intervalo mínimo entre requisições.

    ``dormir`` e ``relogio`` são injetáveis para os testes rodarem sem esperar.
    """

    def __init__(
        self,
        chave: str,
        *,
        http: httpx.Client | None = None,
        intervalo_minimo: float = 1.0,
        max_tentativas: int = 6,
        backoff_base: float = 2.0,
        backoff_max: float = 120.0,
        timeout: float = 120.0,
        dormir: Callable[[float], None] = time.sleep,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        if not chave:
            raise ValueError("A chave da API não pode ser vazia")
        self._http = http or httpx.Client(timeout=httpx.Timeout(timeout, connect=30.0))
        self._proprio = http is None
        self._cabecalhos = {
            "Authorization": f"APIKey {chave}",
            "Content-Type": "application/json",
            "User-Agent": "panorama-justica-pi/0.1 (pesquisa academica com dados publicos)",
        }
        self.intervalo_minimo = intervalo_minimo
        self.max_tentativas = max_tentativas
        self.backoff_base = backoff_base
        self.backoff_max = backoff_max
        self._dormir = dormir
        self._relogio = relogio
        self._ultima: float | None = None
        self.requisicoes = 0

    def __enter__(self) -> ClienteDatajud:
        return self

    def __exit__(self, *_: object) -> None:
        self.fechar()

    def fechar(self) -> None:
        if self._proprio:
            self._http.close()

    def _esperar_vez(self) -> None:
        if self._ultima is None:
            return
        decorrido = self._relogio() - self._ultima
        if decorrido < self.intervalo_minimo:
            self._dormir(self.intervalo_minimo - decorrido)

    def _espera_backoff(self, tentativa: int, resposta: httpx.Response | None) -> float:
        if resposta is not None:
            retry_after = resposta.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                return min(float(retry_after), self.backoff_max)
        espera = self.backoff_base * (2 ** (tentativa - 1))
        # Jitter de até 10% para não sincronizar com outros clientes.
        return min(espera * (1 + random.random() * 0.1), self.backoff_max)

    def buscar(self, tribunal: str, corpo: dict[str, Any]) -> dict[str, Any]:
        """Envia uma consulta Elasticsearch DSL e devolve o JSON da resposta."""
        url = url_busca(tribunal)
        for tentativa in range(1, self.max_tentativas + 1):
            self._esperar_vez()
            resposta: httpx.Response | None = None
            erro: Exception | None = None
            try:
                resposta = self._http.post(url, json=corpo, headers=self._cabecalhos)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                erro = exc
            finally:
                self._ultima = self._relogio()
                self.requisicoes += 1

            if resposta is not None and resposta.status_code == 200:
                return resposta.json()
            if resposta is not None and resposta.status_code not in STATUS_RETENTAVEIS:
                # Em 401/403 o corpo cita o identificador da chave: não vai para a mensagem.
                if resposta.status_code in (401, 403):
                    detalhe = "chave recusada pela API"
                else:
                    detalhe = resposta.text[:300]
                raise ErroDatajud(
                    f"{tribunal}: HTTP {resposta.status_code}: {detalhe}",
                    status=resposta.status_code,
                )
            if tentativa == self.max_tentativas:
                detalhe = f"HTTP {resposta.status_code}" if resposta is not None else repr(erro)
                raise ErroDatajud(
                    f"{tribunal}: desisti após {tentativa} tentativas ({detalhe})",
                    status=resposta.status_code if resposta is not None else None,
                )
            espera = self._espera_backoff(tentativa, resposta)
            motivo = f"HTTP {resposta.status_code}" if resposta is not None else type(erro).__name__
            log.warning("%s: %s; nova tentativa em %.1fs", tribunal, motivo, espera)
            self._dormir(espera)
        raise AssertionError("inalcançável")  # pragma: no cover


def verificar_chave(cliente: ClienteDatajud, tribunal: str = "tjpi") -> tuple[str, str]:
    """Faz uma busca mínima para saber se a API aceita a chave.

    Devolve ``("ok", detalhe)``, ``("recusada", detalhe)`` para HTTP 401/403 ou
    ``("erro", detalhe)`` para outras falhas. O detalhe nunca inclui o corpo da
    resposta, que pode citar a chave.
    """
    try:
        resposta = cliente.buscar(tribunal, {"size": 0, "track_total_hits": True})
    except ErroDatajud as exc:
        if exc.status in (401, 403):
            return "recusada", f"{tribunal}: HTTP {exc.status} (chave recusada pela API)"
        situacao = f"HTTP {exc.status}" if exc.status else "sem resposta"
        return "erro", f"{tribunal}: falha ao consultar a API ({situacao})"
    total = resposta.get("hits", {}).get("total", {})
    valor = total.get("value") if isinstance(total, dict) else total
    return "ok", f"{tribunal}: chave aceita; {valor} documentos no índice"
