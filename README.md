# Panorama da Justiça do Piauí com dados públicos

Pipeline de dados de ponta a ponta com a API Pública do DataJud (CNJ): coleta em Python dos
metadados de processos do TJ-PI, do TJ-MA e do TJ-CE, armazenamento em Parquet, transformação
no DuckDB (camadas bronze, silver e gold) e um painel estático.

## Pergunta que responde

- Quanto tempo um processo leva no TJ-PI, do ajuizamento à baixa, comparado ao TJ-MA e ao TJ-CE,
  por classe e por grau?
- Quais classes e assuntos mais entram por ano em cada tribunal, de 2015 em diante?
- Quais órgãos julgadores concentram mais processos e quais são mais rápidos?
- Qual a proporção de processos eletrônicos e em que sistema (PJe etc.)?

> **Situação atual:** a chave pública da API do DataJud publicada pelo CNJ está invalidada no
> servidor desde pelo menos 2026-12-09. O pipeline está pronto e testado com respostas
> gravadas e documentos sintéticos no formato oficial; a coleta real roda assim que houver uma
> chave válida (ver `PENDENCIAS-PARA-VOCE.md`).

## Arquitetura

```mermaid
flowchart LR
    API["API Pública DataJud<br/>(Elasticsearch _search)"] -->|httpx, retry, search_after,<br/>checkpoint| COL[coletor Python]
    COL -->|Parquet zstd<br/>tribunal=/ano_ajuizamento=| BR[(bronze)]
    BR -->|sql/01_bronze.sql| DUCK[(DuckDB)]
    DUCK -->|sql/02_silver.sql<br/>dedup, datas, baixa| SI[silver]
    SI -->|sql/03_gold.sql<br/>métricas| GO[gold]
```

## Como rodar do zero

Pré-requisitos: Python 3.12 e [uv](https://docs.astral.sh/uv/).

```bash
uv sync                                   # instala dependências
uv run pytest                             # testes (sem rede)
uv run ruff check . && uv run ruff format --check .

# chave: DATAJUD_API_KEY no .env; sem ela o pipeline lê a chave publicada na wiki do CNJ
uv run panorama amostra --tribunal tjpi --n 100          # primeiro passo: JSON bruto
uv run panorama perfil data/amostras/tjpi_100.json       # perfil dos campos em Markdown
uv run panorama coletar --tribunais tjpi,tjma,tjce --de 2015-01-01 --max 50000
uv run panorama transformar                               # bronze -> silver -> gold
```

A coleta grava um checkpoint por tribunal e período em `data/checkpoints/`; rodar de novo o
mesmo comando continua de onde parou (inclusive com `--max` maior). Os dados ficam em `data/`,
fora do git.

O formato dos documentos da API e da camada bronze está em [`docs/dados.md`](docs/dados.md).
Decisões técnicas em [`docs/DECISOES.md`](docs/DECISOES.md).

## Resultados principais

Ainda não há: dependem da coleta real.

## Limitações

- A API Pública só traz processos públicos (sem sigilo) e os metadados que cada tribunal envia
  ao DataJud; campos podem faltar ou vir em formatos diferentes por tribunal.
- O órgão julgador do documento é o atual, não o de origem.
- "Baixa" aqui é o primeiro movimento de Baixa Definitiva (TPU 22) ou Arquivamento Definitivo
  (TPU 246) depois do ajuizamento; processos sem esse movimento contam como pendentes.
