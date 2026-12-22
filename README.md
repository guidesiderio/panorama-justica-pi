# Panorama da Justiça do Piauí

Painel e pipeline de dados que comparam a tramitação de processos no TJ-PI, no TJ-MA e no TJ-CE, a partir dos metadados da API Pública do DataJud (CNJ). Serve a quem quer entender o tempo e o volume de processos nesses tribunais, e a quem procura um exemplo completo de coleta, transformação e publicação com Python e DuckDB.

**Painel:** https://panorama-justica-pi.vercel.app

> **Os números são de demonstração.** O painel mostra dados sintéticos, gerados no formato do DataJud, e eles não descrevem nenhum tribunal nem devem ser citados. A chave pública divulgada pelo CNJ é recusada pela API (HTTP 401) desde pelo menos 2026-12-09, então a coleta real ainda não rodou. O projeto foi concluído assim, com a coleta pronta para uma chave válida.

## O que o painel responde

- Quanto tempo um processo leva do ajuizamento à baixa, por tribunal, classe e grau.
- Quais classes e assuntos mais entram por ano, de 2015 em diante.
- Quais órgãos julgadores concentram mais processos e quais são mais rápidos.
- Qual a proporção de processos eletrônicos e em que sistema tramitam.

Os filtros ficam no endereço da página, então um recorte pode ser compartilhado por link. Cada gráfico tem uma tabela com os números.

## Como funciona

```mermaid
flowchart LR
    API[API do DataJud] --> BR[(Parquet<br/>bronze)]
    EX[Gerador sintético] --> BR
    BR --> DB[(DuckDB<br/>silver e gold)]
    DB --> JS[JSON agregados]
    JS --> WEB[Painel React]
```

As camadas, a coleta, a atualização mensal e a publicação estão em [docs/operacao.md](docs/operacao.md).

## Como rodar

**Só o painel.** Precisa do Node.js 24. Os JSON de demonstração já estão no repositório.

```bash
cd web
npm ci
npm run dev        # http://localhost:5173
```

**O pipeline com dados sintéticos.** Precisa do [uv](https://docs.astral.sh/uv/), que usa o Python 3.12. Não exige chave. O último comando substitui os JSON lidos pelo painel.

```bash
uv sync
uv run panorama --dados data/exemplo exemplo --n 20000
uv run panorama --dados data/exemplo transformar
uv run panorama --dados data/exemplo exportar
```

Para dados reais, é preciso uma chave aceita pela API: veja [como configurar a chave e coletar](docs/operacao.md#chave-da-api).

## Testes

```bash
uv run pytest                                          # sem acesso à rede
uv run ruff check . && uv run ruff format --check .
cd web && npm test && npm run lint && npm run build
```

## Limitações

Valem para a leitura do painel quando houver dados reais:

- **Amostra, não censo.** Volumes absolutos não se comparam entre tribunais.
- **Só processos públicos.** Os que correm em sigilo não aparecem, e campos podem faltar conforme o envio de cada tribunal.
- **"Baixa" é uma regra do projeto:** o primeiro movimento de Baixa Definitiva (TPU 22) ou Arquivamento Definitivo (TPU 246) a partir do ajuizamento. Sem ele, o processo conta como pendente.
- **A duração considera só os baixados,** o que subestima o tempo dos processos longos, ainda em curso.
- **O órgão julgador é o atual,** não o de origem.

O método e as demais limitações estão em [docs/analise.md](docs/analise.md).

## Mais documentação

- [Formato dos dados do DataJud](docs/dados.md)
- [Decisões técnicas](docs/DECISOES.md)
- [Objetivo e escopo](docs/PLANO.md)

## Licença

[MIT](LICENSE).
