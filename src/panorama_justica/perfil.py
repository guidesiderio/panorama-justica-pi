"""Perfil dos campos de uma amostra de documentos (usado para documentar o formato real)."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PerfilCampo:
    caminho: str
    presentes: int = 0
    tipos: Counter[str] = field(default_factory=Counter)
    exemplos: list[str] = field(default_factory=list)


def _tipo(valor: Any) -> str:
    if valor is None:
        return "null"
    if isinstance(valor, bool):
        return "bool"
    if isinstance(valor, int):
        return "int"
    if isinstance(valor, float):
        return "float"
    if isinstance(valor, str):
        return "str"
    if isinstance(valor, list):
        return "lista"
    return "objeto"


def _percorrer(valor: Any, caminho: str, achados: dict[str, list[Any]]) -> None:
    achados[caminho].append(valor)
    if isinstance(valor, dict):
        for chave, filho in valor.items():
            _percorrer(filho, f"{caminho}.{chave}" if caminho else chave, achados)
    elif isinstance(valor, list):
        for item in valor:
            _percorrer(item, f"{caminho}[]", achados)


def perfilar(documentos: list[dict[str, Any]], max_exemplos: int = 3) -> list[PerfilCampo]:
    """Lista cada caminho de campo com a quantidade de documentos em que aparece,
    os tipos observados e alguns exemplos distintos de valores simples."""
    perfis: dict[str, PerfilCampo] = {}
    for documento in documentos:
        achados: dict[str, list[Any]] = defaultdict(list)
        for chave, valor in documento.items():
            _percorrer(valor, chave, achados)
        for caminho, valores in achados.items():
            perfil = perfis.setdefault(caminho, PerfilCampo(caminho))
            perfil.presentes += 1
            for valor in valores:
                perfil.tipos[_tipo(valor)] += 1
                if (
                    not isinstance(valor, (dict, list))
                    and valor is not None
                    and len(perfil.exemplos) < max_exemplos
                ):
                    texto = str(valor)[:60]
                    if texto not in perfil.exemplos:
                        perfil.exemplos.append(texto)
    return sorted(perfis.values(), key=lambda p: p.caminho)


def perfil_markdown(perfis: list[PerfilCampo], total: int) -> str:
    """Tabela Markdown com o perfil dos campos."""
    linhas = [
        "| Campo | Presença | Tipos | Exemplos |",
        "| --- | --- | --- | --- |",
    ]
    for perfil in perfis:
        tipos = ", ".join(f"{t} ({n})" for t, n in perfil.tipos.most_common())
        exemplos = "; ".join(f"`{e}`" for e in perfil.exemplos).replace("|", "\\|")
        pct = 100 * perfil.presentes / total if total else 0
        linhas.append(f"| `{perfil.caminho}` | {pct:.0f}% | {tipos} | {exemplos} |")
    return "\n".join(linhas)
