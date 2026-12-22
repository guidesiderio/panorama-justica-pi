# Plano: Panorama da Justiça do Piauí com dados públicos

## Objetivo

Pipeline de dados de ponta a ponta com a API pública do DataJud (CNJ): coleta em Python dos metadados de processos do TJ-PI (e de TJ-MA e TJ-CE para comparação), armazenamento em Parquet, transformação no DuckDB e um painel publicado na Vercel. É peça de portfólio, então a qualidade da engenharia (idempotência, testes, documentação, reprodutibilidade) conta tanto quanto o painel.

Perguntas que o painel responde:
- Quanto tempo um processo leva no TJ-PI (do ajuizamento à baixa ou ao último movimento) comparado ao TJ-MA e ao TJ-CE, por classe e por grau.
- Quais assuntos e classes mais entram por ano em cada tribunal; tendência de 2015 em diante.
- Quais órgãos julgadores (varas) concentram mais processos e quais são mais rápidos.
- Proporção de processos eletrônicos, por sistema (PJe etc.).

## Definição de pronto

Definida com o Guilherme em 2026-12-11. O projeto termina quando todos os itens abaixo estiverem marcados; depois disso só entra manutenção (algo que quebrou), não melhorias novas. Itens fora do escopo não são sugeridos.

**Base comum:** repositório público e sem segredos; README completo com o link do projeto no ar; projeto no ar e funcionando; CI verde.

Decisão de 2026-12-11: o projeto termina com dados de demonstração, porque a chave pública do DataJud está invalidada.

- [x] Pipeline, testes, painel e atualização mensal com dados de demonstração.
- [x] README e painel dizendo que o projeto está concluído com dados de demonstração e por quê.
- [x] Projeto marcado como concluído; a chave do DataJud passa a ser opcional (ver [operacao.md](operacao.md#chave-da-api)).

Se a chave voltar, rodar a coleta real é tarefa de manutenção, não requisito.

**Fora do escopo:** mais tribunais, página por vara, Kaplan-Meier, comparação com o Justiça em Números.

## Fontes

- API Pública do DataJud: https://www.cnj.jus.br/sistemas/datajud/api-publica/ e wiki https://datajud-wiki.cnj.jus.br/api-publica/ (endpoints `https://api-publica.datajud.cnj.jus.br/api_publica_<tribunal>/_search`, autenticação `Authorization: APIKey <chave pública>`, consulta em Elasticsearch DSL, paginação com `search_after`). Pegue a chave pública atual na wiki e guarde em `.env` como `DATAJUD_API_KEY` (com fallback documentado em `docs/operacao.md`).
- Tutorial: https://www.cnj.jus.br/wp-content/uploads/2023/05/tutorial-api-publica-datajud-beta.pdf
- Tabelas Processuais Unificadas (TPU) do CNJ para nomes de classes, assuntos e movimentos, se a API não trouxer os nomes.

## Stack

Python 3.12 + uv, `httpx` com retry e backoff, `pyarrow`/Parquet particionado por tribunal e ano de ajuizamento, DuckDB com SQL versionado em `sql/` (camadas bronze → silver → gold), front-end Vite + React + TS com gráficos (Observable Plot ou ECharts) lendo JSON/Parquet agregados gerados pelo pipeline, deploy estático na Vercel.

## Tarefas (núcleo)

- [x] Estrutura do repositório (uv, ruff, pytest, CI no GitHub Actions, `.gitignore` com `data/`), README inicial.
- [ ] Primeiro passo da ideia: script que busca 100 processos do TJ-PI e salva em JSON; documentar o formato real de um documento (campos, tipos, exemplos) em `docs/dados.md`. *(script e formato pela wiki prontos; falta rodar com uma chave válida e colar o perfil real)*
- [x] Coletor robusto: paginação com `search_after`, retry, limite de taxa educado, checkpoint para retomar, filtro por período de ajuizamento, parâmetros por tribunal; grava Parquet bruto (bronze). Teste com respostas gravadas (fixtures), sem rede.
- [ ] Coleta real: amostra significativa de TJ-PI, TJ-MA e TJ-CE (comece com algumas dezenas de milhares por tribunal; aumente se a API e o tempo permitirem; registre o tamanho e o recorte em `docs/DECISOES.md`).
- [x] Transformação no DuckDB: silver (processo, assuntos, movimentos normalizados, datas válidas, deduplicação por número do processo + grau) e gold (métricas de duração, contagens por ano/assunto/classe/órgão). Testes das regras de duração e de deduplicação.
- [ ] Análise exploratória em `docs/analise.md` com os achados principais e as limitações (amostra, campos faltantes, o que "baixa" significa). *(método, limitações e o gerador de números `panorama relatorio` prontos; faltam os achados, que dependem da coleta real)*
- [x] Exportação dos agregados para o front-end (arquivos pequenos e versionados).
- [x] Painel: comparação entre tribunais, assuntos por ano, ranking de varas, filtros por tribunal/ano/classe, textos explicando cada gráfico, página "sobre os dados". Visual cuidadoso (skill `frontend-design`).
- [x] Deploy na Vercel em produção; URL no README.
- [x] README completo com diagrama Mermaid da arquitetura e como reproduzir do zero. *(a seção de resultados é preenchida com a coleta real)*

## Extras

- [x] Atualização mensal automática por GitHub Actions (amostra sorteada de novo a cada mês e novo deploy). *(o deploy sai do push dos JSON, pela integração da Vercel com o GitHub; ver DECISOES 2026-12-12)*
- [ ] Modelos de dados com dbt-duckdb (ou SQLMesh) com testes de dados, se ganhar clareza. *(adiado: ver DECISOES 2026-12-10)*
- [ ] Exportar a camada gold também para o Neon, se houver `DATABASE_URL` (para o projeto pergunte-aos-dados). *(sem `DATABASE_URL` no `.env` por enquanto)*

## Melhorias futuras

- Mais tribunais do Nordeste; série histórica mais longa.
- Página por vara com indicadores.
- Comparação com os números oficiais do Justiça em Números para validar a amostra.
- Duração com análise de sobrevivência (Kaplan-Meier), tratando os pendentes como censurados.
