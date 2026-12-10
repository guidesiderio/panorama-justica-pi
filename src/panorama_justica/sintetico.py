"""Gerador de documentos sintéticos no formato do DataJud.

Serve para rodar o pipeline e desenvolver o painel enquanto a API não aceita a chave
pública. Os documentos seguem o glossário oficial (mesmos campos, listas e formatos de
data que variam por tribunal), mas **os valores são inventados**: nomes de órgãos levam
"(exemplo)" e a coleta se chama ``sintetico``, o que a exportação usa para marcar o painel.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from panorama_justica.bronze import gravar_pagina

COLETA_SINTETICA = "sintetico"

# Códigos e nomes reais da TPU, usados só para dar forma realista aos dados de exemplo.
# (código, nome, grau, peso, fator de duração)
CLASSES: list[tuple[int, str, str, float, float]] = [
    (7, "Procedimento Comum Cível", "G1", 0.22, 1.3),
    (436, "Procedimento do Juizado Especial Cível", "JE", 0.20, 0.6),
    (1116, "Execução Fiscal", "G1", 0.12, 2.2),
    (159, "Execução de Título Extrajudicial", "G1", 0.07, 1.6),
    (283, "Ação Penal - Procedimento Ordinário", "G1", 0.06, 1.4),
    (1118, "Termo Circunstanciado", "JE", 0.04, 0.5),
    (12154, "Execução de Título Judicial", "G1", 0.04, 1.1),
    (198, "Apelação Cível", "G2", 0.08, 0.7),
    (202, "Agravo de Instrumento", "G2", 0.05, 0.4),
    (417, "Apelação Criminal", "G2", 0.04, 0.8),
    (460, "Recurso Inominado Cível", "TR", 0.05, 0.5),
    (1690, "Habeas Corpus Criminal", "G2", 0.03, 0.1),
]

ASSUNTOS: list[tuple[int, str]] = [
    (7619, "Indenização por Dano Moral"),
    (7620, "Indenização por Dano Material"),
    (6226, "Bancários"),
    (11806, "Fornecimento de Energia Elétrica"),
    (5952, "Obrigação de Fazer / Não Fazer"),
    (10495, "IPTU/ Imposto Predial e Territorial Urbano"),
    (5946, "Dívida Ativa"),
    (3372, "Furto"),
    (5566, "Alimentos"),
    (10433, "Tráfico de Drogas e Condutas Afins"),
    (7771, "Contratos Bancários"),
    (9580, "Cartão de Crédito"),
]

MUNICIPIOS = {
    "TJPI": [("Teresina", 2211001), ("Parnaíba", 2207702), ("Picos", 2208007)],
    "TJMA": [("São Luís", 2111300), ("Imperatriz", 2105302), ("Caxias", 2103000)],
    "TJCE": [("Fortaleza", 2304400), ("Juazeiro do Norte", 2307304), ("Sobral", 2312908)],
}


@dataclass(frozen=True)
class PerfilTribunal:
    """Parâmetros do tribunal fictício (não são números reais)."""

    sigla: str
    mediana_dias: float
    dispersao: float
    pct_eletronico_2015: float
    sistemas: tuple[str, ...]
    formato_data: str  # "iso" ou "compacto"


PERFIS = {
    "tjpi": PerfilTribunal("TJPI", 720, 0.9, 0.45, ("PJe", "Themis"), "compacto"),
    "tjma": PerfilTribunal("TJMA", 600, 0.85, 0.6, ("PJe", "Themis"), "iso"),
    "tjce": PerfilTribunal("TJCE", 540, 0.8, 0.7, ("SAJ", "PJe"), "iso"),
}


def _formatar(momento: datetime, formato: str) -> str:
    if formato == "compacto":
        return momento.strftime("%Y%m%d%H%M%S")
    return momento.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _orgaos(sigla: str) -> list[tuple[int, str, int, float]]:
    """Órgãos fictícios: (código, nome, IBGE, fator de velocidade)."""
    rng = random.Random(f"orgaos-{sigla}")
    orgaos = []
    codigo = 10_000 * (list(MUNICIPIOS).index(sigla) + 1)
    for cidade, ibge in MUNICIPIOS[sigla]:
        quantidade = 8 if cidade == MUNICIPIOS[sigla][0][0] else 3
        for i in range(1, quantidade + 1):
            codigo += 1
            nome = f"{i}ª Vara de {cidade} (exemplo)"
            orgaos.append((codigo, nome, ibge, rng.uniform(0.6, 1.6)))
    return orgaos


def gerar_documentos(
    tribunal: str,
    quantidade: int,
    *,
    referencia: date,
    semente: int = 42,
    ano_inicial: int = 2015,
) -> list[dict[str, Any]]:
    """Gera ``quantidade`` documentos ``_source`` sintéticos de um tribunal."""
    perfil = PERFIS[tribunal.lower()]
    rng = random.Random(f"{semente}-{perfil.sigla}")
    orgaos = _orgaos(perfil.sigla)
    pesos_orgaos = [rng.uniform(0.3, 3.0) for _ in orgaos]
    pesos_classes = [c[3] for c in CLASSES]
    inicio = date(ano_inicial, 1, 1)
    dias_janela = (referencia - inicio).days
    tempo_indexacao = datetime(2024, 1, 1, tzinfo=UTC)
    ref_momento = datetime(referencia.year, referencia.month, referencia.day, 23, 0, tzinfo=UTC)

    documentos = []
    for i in range(quantidade):
        # Entradas crescem um pouco com o tempo.
        dia = int(dias_janela * math.sqrt(rng.random()))
        ajuizamento = datetime.combine(inicio + timedelta(days=dia), datetime.min.time(), UTC)
        codigo, nome_classe, grau, _, fator_classe = rng.choices(CLASSES, pesos_classes)[0]
        orgao = rng.choices(orgaos, pesos_orgaos)[0]
        anos_desde = (ajuizamento.year - ano_inicial) / max(1, referencia.year - ano_inicial)
        eletronico = rng.random() < perfil.pct_eletronico_2015 + (
            1 - perfil.pct_eletronico_2015
        ) * min(1.0, anos_desde * 1.4)
        mediana = perfil.mediana_dias * fator_classe * orgao[3]
        duracao = rng.lognormvariate(math.log(mediana), perfil.dispersao)

        movimentos: list[dict[str, Any]] = [
            {
                "codigo": 26,
                "nome": "Distribuição",
                "dataHora": _formatar(ajuizamento + timedelta(hours=10), perfil.formato_data),
            }
        ]
        fim = ajuizamento + timedelta(days=duracao)
        intermediarios = rng.randint(1, 6)
        limite = min(fim, ref_momento)
        for _ in range(intermediarios):
            momento = ajuizamento + (limite - ajuizamento) * rng.random()
            movimentos.append(
                {
                    "codigo": rng.choice([11010, 51, 85, 123, 60]),
                    "nome": "Movimento intermediário",
                    "dataHora": _formatar(momento, perfil.formato_data),
                }
            )
        if fim <= ref_momento:
            movimentos.append(
                {
                    "codigo": 22 if rng.random() < 0.85 else 246,
                    "nome": "Baixa Definitiva",
                    "dataHora": _formatar(fim, perfil.formato_data),
                }
            )
        movimentos.sort(key=lambda m: m["dataHora"])

        n_assuntos = 1 if rng.random() < 0.8 else 2
        assuntos = [{"codigo": c, "nome": n} for c, n in rng.sample(ASSUNTOS, n_assuntos)]
        numero = f"{i:07d}{rng.randint(0, 99):02d}{ajuizamento.year}8{rng.randint(10, 99)}0001"
        sistema = perfil.sistemas[0] if eletronico else perfil.sistemas[-1]
        documentos.append(
            {
                "numeroProcesso": numero,
                "classe": {"codigo": codigo, "nome": nome_classe},
                "sistema": {"codigo": 1, "nome": sistema},
                "formato": {
                    "codigo": 1 if eletronico else 2,
                    "nome": "Eletrônico" if eletronico else "Físico",
                },
                "tribunal": perfil.sigla,
                "dataHoraUltimaAtualizacao": _formatar(limite, "iso"),
                "grau": grau,
                "@timestamp": _formatar(tempo_indexacao + timedelta(seconds=i), "iso"),
                "dataAjuizamento": _formatar(ajuizamento, perfil.formato_data),
                "movimentos": movimentos,
                "id": f"{perfil.sigla}_{codigo}_{grau}_{orgao[0]}_{numero}",
                "nivelSigilo": 0,
                "orgaoJulgador": {
                    "codigoMunicipioIBGE": orgao[2],
                    "codigo": orgao[0],
                    "nome": orgao[1],
                },
                "assuntos": assuntos,
            }
        )
    return documentos


def gravar_exemplo(
    destino_bronze: Path,
    *,
    tribunais: list[str],
    quantidade: int,
    referencia: date,
    semente: int = 42,
    tamanho_pagina: int = 1_000,
) -> int:
    """Gera e grava na bronze os documentos sintéticos; devolve o total gravado."""
    total = 0
    for tribunal in tribunais:
        documentos = gerar_documentos(tribunal, quantidade, referencia=referencia, semente=semente)
        for pagina, inicio in enumerate(range(0, len(documentos), tamanho_pagina), start=1):
            bloco = documentos[inicio : inicio + tamanho_pagina]
            hits = [
                {"_id": d["id"], "_source": d, "sort": [inicio + k]} for k, d in enumerate(bloco)
            ]
            gravar_pagina(
                hits,
                destino=destino_bronze,
                tribunal=tribunal,
                coleta_id=f"{COLETA_SINTETICA}_{tribunal.lower()}",
                pagina=pagina,
            )
        total += len(documentos)
    return total
