"""Configuração do projeto: tribunais, endpoints, caminhos e chave da API."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

import httpx

URL_BASE = "https://api-publica.datajud.cnj.jus.br"
URL_WIKI_ACESSO = "https://datajud-wiki.cnj.jus.br/api-publica/acesso/"

# Tribunais do recorte. A sigla em minúsculas forma o alias do índice na API.
TRIBUNAIS: dict[str, str] = {
    "tjpi": "Tribunal de Justiça do Piauí",
    "tjma": "Tribunal de Justiça do Maranhão",
    "tjce": "Tribunal de Justiça do Ceará",
}

RAIZ = Path(__file__).resolve().parents[2]
DIR_DADOS = Path(os.environ.get("PANORAMA_DADOS", RAIZ / "data"))
DIR_SQL = RAIZ / "sql"


@dataclass(frozen=True)
class Caminhos:
    """Locais de saída do pipeline, relativos a um diretório de dados."""

    base: Path

    @property
    def bronze(self) -> Path:
        return self.base / "bronze"

    @property
    def checkpoints(self) -> Path:
        return self.base / "checkpoints"

    @property
    def amostras(self) -> Path:
        return self.base / "amostras"

    @property
    def banco(self) -> Path:
        return self.base / "panorama.duckdb"


def url_busca(tribunal: str) -> str:
    """Endpoint `_search` do tribunal (sigla em minúsculas, ex.: ``tjpi``)."""
    sigla = tribunal.strip().lower()
    if not re.fullmatch(r"[a-z0-9]+", sigla):
        raise ValueError(f"Sigla de tribunal inválida: {tribunal!r}")
    return f"{URL_BASE}/api_publica_{sigla}/_search"


_PADRAO_CHAVE = re.compile(r"APIKey\s*(?:<[^>]+>\s*)*([A-Za-z0-9+/_-]{20,}={0,2})")


def extrair_chave_da_wiki(html: str) -> str | None:
    """Procura a chave pública vigente no HTML da página de acesso da wiki."""
    texto = re.sub(r"<[^>]+>", " ", html)
    achado = _PADRAO_CHAVE.search(texto)
    return achado.group(1) if achado else None


def obter_chave(cliente: httpx.Client | None = None) -> str:
    """Devolve a chave pública do DataJud.

    Ordem: variável ``DATAJUD_API_KEY`` (lida também do ``.env``) e, se ausente,
    a chave publicada na wiki do CNJ.
    """
    try:
        from dotenv import load_dotenv

        load_dotenv(RAIZ / ".env")
    except ImportError:  # pragma: no cover - python-dotenv é dependência declarada
        pass
    chave = os.environ.get("DATAJUD_API_KEY", "").strip()
    if chave:
        return chave
    proprio = cliente is None
    cliente = cliente or httpx.Client(timeout=30, follow_redirects=True)
    try:
        resposta = cliente.get(URL_WIKI_ACESSO)
        resposta.raise_for_status()
        chave_wiki = extrair_chave_da_wiki(resposta.text)
    finally:
        if proprio:
            cliente.close()
    if not chave_wiki:
        raise RuntimeError(
            "Chave pública do DataJud não encontrada. Defina DATAJUD_API_KEY no .env "
            f"com a chave publicada em {URL_WIKI_ACESSO}"
        )
    return chave_wiki
