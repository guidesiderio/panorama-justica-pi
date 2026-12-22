# Operação: pipeline, coleta e publicação

## Camadas

| Etapa | Comando | Resultado |
| --- | --- | --- |
| Coleta | `panorama coletar` | Parquet zstd em `data/bronze/`, por tribunal e ano de ajuizamento |
| Transformação | `panorama transformar` | `data/panorama.duckdb`, a partir dos arquivos de `sql/` |
| Exportação | `panorama exportar` | JSON em `web/public/dados/`, lidos pelo painel com `fetch` |

No DuckDB:

- **bronze:** visão sobre os Parquet, com o `_source` original como JSON.
- **silver:** `processo` (um por tribunal, número e grau, com datas válidas, situação e duração), `movimento`, `assunto` e a tabela de códigos que contam como baixa.
- **gold:** `duracao` (medianas e quartis por tribunal, grau, classe e ano), `entradas_ano*`, `orgao`, `formato_sistema`, `qualidade`, `coleta` e dimensões com nomes canônicos.

O formato dos documentos e da bronze está em [dados.md](dados.md). Tudo em `data/` fica fora do git.

## Chave da API

A única chave pública divulgada, na [wiki do CNJ](https://datajud-wiki.cnj.jus.br/api-publica/acesso/), é recusada com HTTP 401 (`api key ... has been invalidated`) desde pelo menos 2026-12-09, em todos os tribunais. Última verificação registrada: 2026-12-10.

O pipeline usa `DATAJUD_API_KEY`, do ambiente ou do `.env` na raiz. Sem ela, lê a chave publicada na wiki. Se o `.env` tiver uma chave antiga, troque o valor ou apague a linha, porque ela tem prioridade.

```bash
uv run panorama verificar-chave     # sai com 0 se aceita, 3 se recusada, 1 em outra falha
```

Se a wiki continuar com a chave invalidada, o caminho é o atendimento do DataJud, no [portal do CNJ](https://www.cnj.jus.br/sistemas/datajud/).

## Coleta real

Com uma chave aceita:

```bash
uv run panorama amostra --tribunal tjpi --n 100        # JSON bruto em data/amostras/
uv run panorama perfil data/amostras/tjpi_100.json     # perfil dos campos em Markdown
uv run panorama coletar --tribunais tjpi,tjma,tjce --de 2015-01-01 --aleatoria 2026 --max 50000
uv run panorama transformar
uv run panorama exportar
uv run panorama relatorio --saida docs/numeros.md      # tabelas da análise
```

A coleta grava um checkpoint por tribunal, período e modo em `data/checkpoints/`. Repetir o mesmo comando continua de onde parou, inclusive com um `--max` maior; `--recomecar` ignora o checkpoint.

Há três modos:

- **Amostra aleatória** (`--aleatoria SEMENTE --max N`): ordena por `random_score` com semente fixa e fica com os N primeiros. É o modo da atualização mensal.
- **Ordem de indexação** (padrão): percorre o índice por `@timestamp`, do documento indexado há mais tempo ao mais recente. `--novos N` limita os documentos de cada execução.
- **Atualização** (`--atualizacao`): traz só o que foi indexado desde a execução anterior (na primeira vez, nos últimos 31 dias, ou desde `--indexados-desde`). Não combina com `--aleatoria`.

## Atualização mensal

O workflow [atualizacao-mensal.yml](../.github/workflows/atualizacao-mensal.yml) roda no dia 5 de cada mês e também à mão, em *Actions → Atualização mensal → Run workflow*, onde dá para mudar o tamanho da amostra. Ele não guarda estado entre execuções.

1. Verifica a chave. Se a API a recusar, termina com um aviso, sem alterar nada.
2. Sorteia de novo a amostra: 50.000 processos por tribunal, ajuizados desde 2015-01-01, com a semente 2026. Quem não mudou no índice continua na amostra. Se um tribunal falhar, a execução para sem commit.
3. Roda `transformar` e `exportar`.
4. Commita os JSON na `main` se algum agregado mudou. Diferença só no `meta.json` não gera commit.

A única configuração é o segredo `DATAJUD_API_KEY` do repositório, opcional: sem ele vale a chave da wiki. Para gravá-lo, rode `gh secret set DATAJUD_API_KEY`.

## Publicação do painel

A Vercel publica o painel a cada push na `main`, pela integração com o GitHub (Root Directory `web`); não há token no repositório. Para publicar à mão, rode `vercel deploy --prod --yes` na raiz do repositório, não dentro de `web/`.

O painel tem quatro seções (duração até a baixa, entradas, órgãos julgadores, processo eletrônico) e a página "Sobre os dados". Os filtros de tribunal, grau, classe e anos ficam no endereço (`#/?t=TJPI,TJMA&g=G1`). O tema segue o sistema ou a escolha do visitante.
