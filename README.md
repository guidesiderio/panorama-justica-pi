# Panorama da Justiça do Piauí com dados públicos

Pipeline de dados de ponta a ponta com a API Pública do DataJud (CNJ): coleta em Python dos
metadados de processos do TJ-PI, do TJ-MA e do TJ-CE, armazenamento em Parquet, transformação
no DuckDB (camadas bronze, silver e gold) e um painel estático.

**Painel publicado:** https://panorama-justica-pi.vercel.app (mostra dados de demonstração,
sintéticos, marcados com o carimbo "dados de exemplo"; ver abaixo).

## Pergunta que responde

- Quanto tempo um processo leva no TJ-PI, do ajuizamento à baixa, comparado ao TJ-MA e ao TJ-CE,
  por classe e por grau?
- Quais classes e assuntos mais entram por ano em cada tribunal, de 2015 em diante?
- Quais órgãos julgadores concentram mais processos e quais são mais rápidos?
- Qual a proporção de processos eletrônicos e em que sistema (PJe etc.)?

> **Projeto concluído com dados de demonstração (decisão de 2026-12-11):** a única chave pública
> do DataJud divulgada pelo CNJ está invalidada no servidor desde pelo menos 2026-12-09 e não há
> chave nova divulgada. O projeto foi encerrado com dados sintéticos no formato oficial; se surgir
> uma chave válida, rodar a coleta real é manutenção opcional.
>
> Com dados reais, o pipeline faz coleta paginada com `search_after`, retry e checkpoint dos três
> tribunais → Parquet bronze → camadas silver e gold no DuckDB → JSON agregados do painel, com
> atualização mensal pelo GitHub Actions; todo o fluxo é testado com respostas gravadas e
> documentos sintéticos no formato oficial. Para rodar com uma chave válida, defina
> `DATAJUD_API_KEY` no `.env` e siga [Como rodar do zero](#como-rodar-do-zero)
> (`uv run panorama coletar`, `uv run panorama transformar` e `uv run panorama exportar`).

## Arquitetura

```mermaid
flowchart LR
    API["API Pública DataJud<br/>(Elasticsearch _search)"] -->|httpx, retry, search_after,<br/>checkpoint| COL[coletor Python]
    COL -->|Parquet zstd<br/>tribunal=/ano_ajuizamento=| BR[(bronze)]
    BR -->|sql/01_bronze.sql| DUCK[(DuckDB)]
    DUCK -->|sql/02_silver.sql<br/>dedup, datas, baixa| SI[silver]
    SI -->|sql/03_gold.sql<br/>métricas| GO[gold]
    GO -->|panorama exportar| JS[JSON em web/public/dados]
    JS -->|fetch| WEB["painel React + Observable Plot<br/>(web/, Vite)"]
    WEB -->|push na main| VER[Vercel]
```

Camadas no DuckDB:

- **bronze**: visão sobre os Parquet, com o `_source` original como JSON.
- **silver**: `processo` (um por tribunal + número + grau, com datas válidas, situação e
  duração), `movimento`, `assunto` e a tabela de códigos que contam como baixa.
- **gold**: `duracao` (medianas e quartis por tribunal, grau, classe e ano), `entradas_ano*`,
  `orgao`, `formato_sistema`, `qualidade`, `coleta` e dimensões com nomes canônicos.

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
uv run panorama exportar                                  # gold -> web/public/dados/*.json
uv run panorama relatorio --saida docs/numeros.md         # números da análise em Markdown
```

Sem chave válida, dá para rodar tudo com dados sintéticos (marcados como tal no painel),
numa pasta separada da coleta real:

```bash
uv run panorama --dados data/exemplo exemplo --n 20000
uv run panorama --dados data/exemplo transformar
uv run panorama --dados data/exemplo exportar
```

A coleta grava um checkpoint por tribunal e período em `data/checkpoints/`; rodar de novo o
mesmo comando continua de onde parou (inclusive com `--max` maior). Os dados ficam em `data/`,
fora do git.

### Painel (`web/`)

Pré-requisito: Node.js 24.

```bash
cd web
npm ci
npm run dev        # http://localhost:5173, lê web/public/dados/*.json
npm test           # Vitest: seleções, filtros na URL, textos e formatação
npm run lint && npm run build
```

A Vercel publica o painel sozinha a cada push na `main` que mude `web/` (projeto ligado ao
GitHub, com Root Directory `web`). Para publicar à mão, rode `vercel deploy --prod --yes` na
raiz do repositório, não dentro de `web/`.

O painel tem quatro seções (duração até a baixa, entradas, órgãos julgadores, processo
eletrônico) e a página "Sobre os dados". Os filtros de tribunal, grau, classe e anos ficam no
endereço (`#/?t=TJPI,TJMA&g=G1`), então um recorte pode ser compartilhado por link. Cada
gráfico tem a tabela com os números logo abaixo, e o tema segue o sistema (ou a escolha do
visitante).

### Atualização mensal (GitHub Actions)

O workflow [`atualizacao-mensal.yml`](.github/workflows/atualizacao-mensal.yml) roda no dia 5
de cada mês (e sob demanda, em *Actions → Atualização mensal → Run workflow*):

1. `panorama verificar-chave`: se a API recusar a chave, a execução termina com um aviso, sem
   mexer em nada.
2. Baixa a bronze e os checkpoints da execução anterior, guardados como asset do release
   `dados-bronze` (fora do git). Se o release existe mas o download falha, o job para, para
   não recomeçar do zero e sobrescrever o que estava guardado.
3. Coleta em dois fluxos, cada um com o próprio checkpoint:
   - **Atualização** (`coletar --atualizacao --novos 50000`): só o que o DataJud indexou
     desde a execução anterior (na primeira vez, nos últimos 31 dias). O cursor é o
     `search_after` por `@timestamp`, a hora de indexação, então chegam os processos novos e
     os antigos que tiveram movimento; a silver fica com a versão mais recente de cada um.
   - **Coleta-base** (`coletar --novos 20000`): avança mais um trecho do acervo, do documento
     indexado há mais tempo para o mais recente. Quando termina, o comando não faz nada.
4. Sobe a bronze nova para o release (mesmo se a coleta cair no meio) antes de apagar a
   antiga, roda `transformar` e `exportar` e, se algum agregado mudou, commita os JSON de
   `web/public/dados/`; o push publica na Vercel.

Configuração no repositório: só o segredo `DATAJUD_API_KEY` (opcional; sem ele vale a chave
da wiki). O deploy não precisa de token, porque o push dos JSON dispara a publicação pela
integração da Vercel com o GitHub. Na execução manual dá para mudar o tamanho da amostra.

Os mesmos comandos funcionam localmente:

```bash
uv run panorama verificar-chave            # 0 = aceita, 3 = recusada
uv run panorama coletar --tribunais tjpi,tjma,tjce --de 2015-01-01 --atualizacao --novos 50000
uv run panorama coletar --tribunais tjpi,tjma,tjce --de 2015-01-01 --novos 20000
```

Para o workflow aproveitar uma coleta-base grande feita localmente, empacote
`data/bronze` e `data/checkpoints` num `.tar` e suba para o release
(`gh release upload dados-bronze bronze.tar`, criando o release antes se preciso).

O formato dos documentos da API e da camada bronze está em [`docs/dados.md`](docs/dados.md).
Decisões técnicas em [`docs/DECISOES.md`](docs/DECISOES.md).

## Resultados principais

Por decisão de 2026-12-11, o projeto fecha sem números reais, devido à invalidação da chave
pública do DataJud. Os números exibidos no painel são de demonstração (sintéticos) e não devem ser
citados. O método, as perguntas e as limitações da análise estão em
[`docs/analise.md`](docs/analise.md).

## Limitações

- A API Pública só traz processos públicos (sem sigilo) e os metadados que cada tribunal envia
  ao DataJud; campos podem faltar ou vir em formatos diferentes por tribunal.
- O órgão julgador do documento é o atual, não o de origem.
- "Baixa" aqui é o primeiro movimento de Baixa Definitiva (TPU 22) ou Arquivamento Definitivo
  (TPU 246) depois do ajuizamento; processos sem esse movimento contam como pendentes.
