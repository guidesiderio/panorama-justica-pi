# Progresso

Entradas mais recentes no topo.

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
