# Progresso

Entradas mais recentes no topo.

## 2026-12-12 — Projeto concluído no Linear e deploy pela integração Git

- Projeto `panorama-justica-pi` marcado como Completed no Linear, com o "ok" do Guilherme.
- Vercel: Root Directory `web` no projeto ligado ao GitHub (cada push gerava deploy com erro). O workflow mensal deixa o deploy para o push; README e pendências atualizados; o `VERCEL_TOKEN` deixou de ser necessário.

## 2026-12-12 — PRO-17, PRO-18 e PRO-19: projeto concluído com dados de demonstração

Implementado com o Antigravity (`gemini-4-neon-high`), 0 rodada(s) de correção; revisão, testes e publicação pelo Claude.

- PRO-17: README ("Situação atual" virou "Projeto concluído com dados de demonstração", com o que o pipeline faz com dados reais e como rodar com chave; "Resultados principais" ajustada) e painel (carimbo do topo e "Esta edição" em "Sobre os dados" contam a decisão, não um bloqueio). Os dois textos foram para `web/src/lib/textos.ts`, com testes.
- PRO-18: `STATUS` de `BLOQUEADO` para `CONCLUIDO`; em `PENDENCIAS-PARA-VOCE.md` a chave do DataJud e o `VERCEL_TOKEN` passaram a opcionais (manutenção), e saíram o id e o trecho em base64 da chave invalidada.
- PRO-19: varredura de segredos no código e em todo o histórico do git (ver DECISOES 2026-12-12), sem achados; repositório tornado público.
- Testes: 100 no pytest, 43 no Vitest; ruff, ESLint e build passando.

## 2026-12-10 20:40 — fechamento da fábrica

A fábrica de projetos foi encerrada a pedido do Guilherme. O supervisor tinha parado às 17:50 com sessões cortadas pelo limite de uso; o trabalho que ficou sem commit foi conferido (testes e lint passando) e commitado na sessão de fechamento. Não há mais sessões automáticas.

- Commitada a mudança da coleta mensal para amostra aleatória reprodutível (`--aleatoria`, `random_score` com semente) e o filtro de ajuizamento que trata datas compactas AAAAMMDDhhmmss, com testes no servidor falso.
- Revisões independentes não chegaram a terminar.

**Próximo passo:** chave nova do DataJud → `panorama amostra`, coleta real, análise e painel com números reais.

## 2026-12-10 12:09 — sessão 2: atualização mensal, relatório da análise e revisão

**Feito**
- Retomei o trabalho não commitado de uma sessão interrompida (painel e deploy já estavam
  commitados): modo incremental da coleta, `verificar-chave`, workflow mensal, `panorama
  relatorio` e `docs/analise.md`. Um teste falhava porque o recuo do cursor tinha entrado
  depois dele; corrigi e acrescentei testes para os auxiliares do cursor e para o
  `gerado_em` da exportação.
- Revisão por subagente achou 5 bugs e alguns detalhes, todos corrigidos:
  - O incremental reabria a própria coleta-base. Com milhões de documentos e 50 mil por mês,
    nenhum processo novo entraria por anos. Agora há uma coleta de atualização separada
    (`--atualizacao`, cursor inicial 31 dias atrás ou `--indexados-desde`), e `--novos` só
    avança a coleta-base.
  - Workflow: só HTTP 404 no release conta como primeira coleta; o `tar` novo sobe antes de
    apagar o antigo; `timeout-minutes` no passo de coleta; commit só se algum JSON além do
    `meta.json` mudar; opção de forçar o deploy.
  - Erro 401/403 não leva mais o corpo da resposta (que cita o id da chave) para o log.
  - Pequenos: o cursor não recua de vez quando a reabertura vem vazia; `total_estimado`
    renovado a cada execução; rótulos de grau e classe no relatório.
- 95 testes, ruff e actionlint limpos; CI verde. Rodei o workflow mensal à mão: a chave foi
  recusada e ele terminou verde, com aviso, como planejado.

**Pela metade / bloqueado**
- A chave pública do DataJud segue invalidada (verificado às 12:30; a wiki não mudou). Primeiro
  passo com dados reais, coleta real e achados da análise dependem dela.
- Extras: Neon sem `DATABASE_URL`; dbt adiado (ver DECISOES).

**Próximo passo**
- Quando a chave funcionar: `panorama amostra` e perfil real em `docs/dados.md`, coleta-base
  local (`--max 50000` por tribunal) enviada ao release `dados-bronze`, `panorama relatorio`
  e achados em `docs/analise.md` e no README.

## 2026-12-09 21:01 — sessão 1: pipeline Python até a exportação

**Feito**
- Retomei o trabalho não commitado de uma sessão interrompida (estrutura, coletor, bronze,
  silver, testes), revisei e commitei. Corrigi a codificação do título do `AGENTS.md`, que
  quebrava o `ruff format`, e a versão do `setup-uv` no CI (não existe tag `v10`); CI verde.
- Coletor: `httpx` com retry/backoff/Retry-After, intervalo mínimo entre requisições,
  `search_after` por `@timestamp`, checkpoint para retomar, filtro por período, bronze em
  Parquet particionado por tribunal e ano. Testes com servidor falso, sem rede.
- Transformação no DuckDB (`sql/01_bronze.sql`, `02_silver.sql`, `03_gold.sql`,
  `panorama transformar`): deduplicação, datas em vários formatos, regra de baixa (TPU 22/246),
  duração e idade dos pendentes, gold com GROUPING SETS, órgãos, entradas por classe/assunto,
  formato/sistema, qualidade e coletas. Carga atômica em arquivo temporário.
- Revisão por subagente achou 6 problemas (grau nulo nas junções, data de 12 dígitos, número
  sem normalizar, caminho com colchetes, `.wal` antigo, banco aberto no Windows); todos
  corrigidos com testes. 79 testes passando.
- `panorama exemplo` (dados sintéticos no formato do DataJud, marcados) e `panorama exportar`
  (JSON pequenos em `web/public/dados/`, com `dados_sinteticos` no `meta.json`).

**Pela metade / bloqueado**
- A chave pública do DataJud continua invalidada (a wiki ainda publica a mesma, testado em
  2026-12-09 21:03). Primeiro passo com dados reais, coleta real e análise exploratória
  esperam a chave (ver `PENDENCIAS-PARA-VOCE.md`).

**Próximo passo**
- Painel em `web/` (Vite + React + TS, skill `frontend-design`) lendo `web/public/dados/*.json`,
  com aviso de dados sintéticos; depois deploy na Vercel e README completo.
- Quando a chave funcionar: `panorama amostra`, colar o perfil em `docs/dados.md`, conferir o
  risco de empate no `@timestamp` (ver DECISOES) e rodar a coleta real.

## 2026-12-09 — criação

Repositório criado pela fábrica de projetos com o plano inicial. Nenhum código ainda.
