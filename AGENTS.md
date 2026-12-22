# Panorama da Justiça do Piauí

Pipeline em Python e DuckDB com dados do DataJud (CNJ) e painel estático em `web/`. O projeto está concluído com dados de demonstração: só entra manutenção, e o escopo está em `docs/PLANO.md`.

## Comandos

```bash
uv sync                                                        # instalar
uv run pytest                                                  # testes, sem rede
uv run pytest tests/test_coleta.py::test_montar_consulta_aleatoria
uv run ruff check . && uv run ruff format --check .

cd web && npm ci                                               # Node 24
npm test && npm run lint && npm run build
npx vitest run src/lib/dados.test.ts                           # um arquivo só
```

## Armadilhas

- `panorama exportar` grava em `web/public/dados/` mesmo com `--dados data/exemplo`, e esses JSON são os do site. Para experimentar, passe `--destino` com outra pasta.
- Mantenha dados sintéticos em `data/exemplo`, separados da coleta real: a exportação marca `dados_sinteticos` pelo `coleta_id`, e é essa marca que faz o painel avisar que os números são de demonstração.
- `panorama exemplo` e `panorama transformar` usam a data de hoje como referência. Passe `--referencia` nos dois para obter o mesmo resultado em outro dia.
- O filtro de ajuizamento tem dois ramos porque os tribunais enviam `AAAAMMDDhhmmss`, que o Elasticsearch lê como milissegundos. Um `range` simples com data ISO deixa passar tudo.
- O código de saída 3 de `verificar-chave` (chave recusada) é usado pelo workflow mensal para terminar com aviso em vez de falha.
- A chave do `.env` tem prioridade sobre a publicada na wiki do CNJ. Uma chave antiga ali esconde uma nova. Nunca imprima o valor.
- O código cita `docs/analise.md` e `docs/DECISOES.md`; ao renomeá-los, ajuste as citações.

## Publicação

- Push na `main` roda o CI e publica o painel em produção pela integração Git da Vercel (Root Directory `web`).
- O workflow mensal (dia 5) commita os JSON direto na `main` quando os agregados mudam, o que também publica. Atualize a `main` local antes de um push.
- Publicação manual com `vercel deploy --prod` sai da raiz do repositório, porque o Root Directory já aponta para `web`.

## Convenções

- Documentação, commits e interface em português do Brasil; datas em AAAA-MM-DD.
- Decisão técnica nova vai para `docs/DECISOES.md`, com o motivo.
