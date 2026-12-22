# Decisões técnicas

Formato: data, decisão, motivo, alternativas consideradas.

## 2026-12-09 — Bronze guarda o `_source` inteiro como texto JSON

**Decisão:** cada linha da bronze tem algumas colunas de apoio (número, grau, datas brutas) e o
documento completo na coluna `documento`, sem normalizar. A normalização fica no DuckDB (silver).
**Motivo:** a API muda de formato entre tribunais (datas, listas aninhadas); se a bronze for fiel
ao original, corrigir uma regra é só rodar o SQL de novo, sem recoletar.
**Alternativas:** esquema Arrow tipado com listas de structs (quebra quando um tribunal manda um
tipo diferente); JSON Lines (maior e mais lento para o DuckDB ler).

## 2026-12-09 — Paginação por `@timestamp` com `search_after`

**Decisão:** ordenar só por `@timestamp`, como faz o exemplo oficial da wiki, e retomar pelo
`sort` do último hit salvo no checkpoint.
**Motivo:** é o único campo de ordenação documentado pelo CNJ; ordenar por `_id` costuma ser
proibido no Elasticsearch 8 e o mapeamento dos outros campos não é público.
**Risco a verificar quando a chave voltar:** documentos com o mesmo `@timestamp` na fronteira de
uma página podem ser pulados. Conferir na coleta real comparando `coletados` com o
`total_estimado`; se a diferença for relevante, acrescentar um desempate (ex.: `numeroProcesso`
se for `keyword`).

## 2026-12-09 — Regra de baixa e de duração

**Decisão:** processo baixado = tem movimento TPU 22 (Baixa Definitiva) ou 246 (Arquivamento
Definitivo) em data igual ou posterior ao ajuizamento; vale o primeiro. Duração = dias do
ajuizamento à baixa. Para pendentes, a gold mostra separado a "idade" (ajuizamento até o último
movimento), que não é duração final. Datas antes de 1950 ou depois da data de referência viram
nulas. A lista de códigos fica em `silver.movimento_baixa_ref`.
**Motivo:** o Justiça em Números conta como baixado o processo com baixa definitiva; o 246 cobre
tribunais que só registram o arquivamento. Misturar idade de pendentes com duração de baixados
subestimaria o tempo.
**Alternativas:** trânsito em julgado (848) como fim (mede outra coisa, o fim do mérito);
análise de sobrevivência (Kaplan-Meier) para tratar a censura dos pendentes — fica como melhoria.

## 2026-12-09 — Deduplicação por tribunal + número + grau

**Decisão:** o mesmo processo pode ter vários documentos (o `id` inclui classe e órgão, e a
coleta pode repetir páginas). Fica o de maior `dataHoraUltimaAtualizacao`, desempate por
`@timestamp`, menor `id` e coleta mais recente.
O número é reduzido a dígitos e o grau vai para maiúsculas; grau ausente vira `NI` (não
informado) para não virar NULL nas junções nem se confundir com o "todos" da gold.
**Motivo:** o documento atualizado por último reflete a situação atual do processo.

## 2026-12-09 — Gold com GROUPING SETS em vez de tabela por combinação

**Decisão:** `gold.duracao` tem uma linha por combinação de recorte (tribunal; +grau; +classe;
+ano; +grau+classe; +grau+ano), com a coluna `recorte` dizendo quais dimensões estão abertas.
**Motivo:** medianas não se somam; o painel precisa da mediana já calculada para cada filtro.
Uma tabela só, com `recorte`, evita várias tabelas quase iguais.

## 2026-12-09 — Transformação grava num arquivo temporário

**Decisão:** `transformar` cria o DuckDB em `panorama.duckdb.tmp` e só no fim substitui o
banco. Os SQL usam marcadores `{{caminho_bronze}}` e `{{data_referencia}}`.
**Motivo:** uma falha no meio não deixa o banco pela metade; fixar a data de referência deixa o
resultado reprodutível (testes usam 2026-12-09).

## 2026-12-09 — Dados sintéticos enquanto a API recusa a chave

**Decisão:** `panorama exemplo` gera documentos inventados no formato do DataJud (códigos TPU
reais, órgãos com "(exemplo)" no nome, coleta `sintetico_*`), em `data/exemplo/`, separado da
coleta real. A exportação detecta a coleta sintética pela tabela `gold.coleta` e grava
`dados_sinteticos: true` no `meta.json`; o painel mostra um aviso nesse caso.
**Motivo:** a chave pública está invalidada; sem dados, não daria para construir nem testar o
painel. Os números sintéticos não representam nenhum tribunal e não podem ser lidos como
achados.
**Alternativas:** esperar a chave (trava o projeto); usar números do Justiça em Números
(agregados, não servem para o pipeline por processo).

## 2026-12-09 — Exportação em JSON com cortes fixos

**Decisão:** `panorama exportar` grava em `web/public/dados/` um JSON por conjunto (meta,
duração, entradas, classes e assuntos por ano, órgãos, formato/sistema), só de 2015 em diante,
com top 15 classes e assuntos por tribunal e órgãos com ao menos 30 processos (máximo 60 por
tribunal). Os arquivos ficam no git.
**Motivo:** o painel é estático e precisa carregar rápido (cerca de 200 KiB no total com 60 mil
processos); versionar os agregados deixa o deploy reprodutível sem rodar o pipeline.
**Alternativas:** Parquet + DuckDB-WASM no navegador (vários MiB de WASM para pouca vantagem).

## 2026-12-10 — Painel com Observable Plot, sem roteador nem biblioteca de estado

**Decisão:** React + Observable Plot, com cada gráfico montado por uma função
`construir(largura)` dentro de um componente `Grafico` que observa a largura
(`ResizeObserver`). As seleções sobre os JSON ficam em funções puras (`src/lib/dados.ts`,
testadas). Duas "páginas" (painel e sobre) por hash (`#/` e `#/sobre`), sem roteador.
**Motivo:** Plot faz gráficos estatísticos com pouco código, tooltip pronto (`tip` +
`pointer`) e escalas legíveis; o painel é pequeno e estático, então um roteador ou uma store
seriam peso sem ganho. O bundle fica em ~175 KiB gzip (Plot traz o d3).
**Alternativas:** ECharts (mais pesado e com visual mais "padrão"); Recharts (fraco para
mapa de calor e dispersão com escala log); DuckDB-WASM (vários MiB).

## 2026-12-10 — Filtros no endereço da página

**Decisão:** tribunal, grau, classe e intervalo de anos vão para o hash (`#/?t=TJPI&g=G1&c=7`),
gravando só o que difere do padrão; valores inválidos são ignorados e anos fora do disponível
são limitados. A troca de filtro usa `history.replaceState` (não enche o histórico).
**Motivo:** um recorte pode ser mandado por link, o que importa num painel de portfólio.

## 2026-12-10 — Regras visuais dos gráficos

**Decisão:** cor fixa por tribunal (TJ-PI laranja, TJ-MA azul, TJ-CE verde-água), nunca por
posição; sistemas processuais não ganham cores próprias (seriam uma segunda paleta categórica
competindo com a dos tribunais), e sim pequenos múltiplos por tribunal. Mapas de calor usam a
rampa de um matiz do tribunal. Todo gráfico tem legenda em HTML e tabela recolhível com os
números; filtros que não se aplicam a um gráfico (ex.: classe na série por ano) são avisados na
nota do gráfico. O ano em curso aparece marcado (faixa cinza ou trecho tracejado).
**Motivo:** a paleta tem dois tons abaixo de 3:1 de contraste no modo claro; tabela e rótulos
diretos garantem leitura sem depender da cor.

## 2026-12-10 — Projeto da Vercel a partir de `web/`

**Decisão:** o projeto `panorama-justica-pi` na Vercel é ligado à pasta `web/` (CLI,
`vercel link`), com deploy por `vercel deploy --prod --yes`. URL:
https://panorama-justica-pi.vercel.app.
**Motivo:** só o painel vai para a Vercel; o pipeline Python roda localmente ou no GitHub
Actions e entrega os JSON versionados. Não liguei a integração Git da Vercel para não fazer
deploy a cada commit de documentação.

## 2026-12-10 — Atualização mensal em dois fluxos pelo cursor de `@timestamp`

> **Substituída no mesmo dia** (commit `f609f5c`): o workflow mensal passou a sortear uma amostra
> aleatória com semente fixa, sem guardar estado nem usar o release `dados-bronze`. Os modos
> `--atualizacao` e `--novos` continuam no comando `coletar`. Ver [operacao.md](operacao.md).

**Decisão:** a atualização mensal roda dois fluxos de coleta, cada um com o próprio checkpoint.
O de **atualização** (`coletar --atualizacao`, coleta `..._atualizacao`) começa com o cursor
`search_after` posto num `@timestamp` recente (31 dias antes da primeira execução, ou
`--indexados-desde`) e, nas execuções seguintes, reabre do último cursor recuado 1 hora. A
**coleta-base** avança mais N documentos do acervo (`--novos`, limite por execução) e não é
reaberta quando termina. Como a ordem é por `@timestamp` (hora de indexação no DataJud), um
processo que recebe movimento é reindexado e aparece depois do cursor da atualização; a silver
deduplica pela maior `dataHoraUltimaAtualizacao`. A bronze e os checkpoints persistem entre
execuções como um `tar` no release `dados-bronze` do próprio repositório. Antes de tudo,
`verificar-chave` testa a API e, se a chave for recusada (código 3), o workflow termina com
aviso, sem falhar.
**Motivo:** a primeira versão (sessão interrompida) reabria a própria coleta-base. A revisão
mostrou que, com um acervo de milhões de documentos e 50 mil por mês, a coleta-base levaria
anos para chegar ao fim do índice, e até lá nenhum processo novo entraria. Pôr o cursor
inicial num `@timestamp` equivale a um filtro de faixa sem mudar a consulta nem o checkpoint.
O release guarda até 2 GB por arquivo de graça e não incha o histórico do git. O workflow não
falha por chave recusada porque isso depende do CNJ e viraria um alerta vermelho todo mês.
**Cuidados no workflow:** só HTTP 404 no release conta como primeira coleta (outra falha para
o job, para não sobrescrever a bronze com uma coleta do zero); o `tar` novo sobe com nome
próprio antes de apagar o antigo; o passo de coleta tem `timeout-minutes` menor que o do job,
porque estouro de passo é falha (a bronze ainda é guardada) e estouro de job é cancelamento;
só há commit e deploy quando algum JSON além do `meta.json` muda, porque o recuo do cursor
recoleta o último documento e muda a contagem da coleta todo mês. Se um tribunal falhar na
coleta, a bronze é guardada mas não há transformação nem commit naquele mês.
**Limites:** se o volume mensal de reindexação passar de N, a atualização fica atrasada em
relação ao índice (a próxima execução continua de onde parou); calibrar N com a API real. O
recuo de 1 hora cobre empates de `@timestamp` e atrasos curtos de indexação, não atrasos
maiores. As cópias repetidas contam no limite N.
**Alternativas:** reabrir a coleta-base (descartada, ver motivo); filtro `range` em
`@timestamp` na consulta (precisaria de outro estado além do cursor e mudaria a consulta da
coleta-base); `actions/cache` para a bronze (o cache expira após 7 dias sem uso, menos que o
intervalo mensal); artefatos do Actions (retenção limitada e download mais trabalhoso entre
execuções).

## 2026-12-10 — Extras que ficaram de fora nesta etapa

**Neon:** não há `DATABASE_URL` no `.env`, então a exportação da gold para o Neon fica para
quando houver. **dbt-duckdb:** os três arquivos SQL versionados com testes em pytest já dão
clareza; migrar para dbt agora só trocaria a ferramenta sem ganho visível com dados sintéticos.
Fica como melhoria se a gold crescer.

## 2026-12-11 — Projeto concluído com dados de demonstração

**Decisão:** o projeto termina com o painel mostrando dados sintéticos no formato oficial (carimbo
"dados de exemplo"). A coleta real, se uma chave válida do DataJud aparecer, passa a ser
manutenção opcional, não requisito. `STATUS` vai de `BLOQUEADO` para `CONCLUIDO`, e as pendências
da chave e do `VERCEL_TOKEN` ficam como opcionais.
**Motivo:** a única chave pública do DataJud está invalidada no servidor desde pelo menos
2026-12-09 e o CNJ não divulgou outra. O que o projeto quer mostrar (engenharia do pipeline,
testes, reprodutibilidade, painel) já está pronto e testado com respostas gravadas.
**Alternativas:** manter o projeto bloqueado esperando a chave (prazo indefinido); pedir chave
por canais do TJ-PI (fora do controle do projeto). Decidido com o Guilherme.

## 2026-12-12 — Varredura de segredos antes de tornar o repositório público

**Resultado:** o `.env` nunca foi versionado; nenhum valor dele (inteiro ou em base64) aparece
no histórico; nenhum padrão de token (OpenAI, GitHub, AWS, Vercel, chave privada, URL de
Postgres). Ficam públicos de propósito: o id da chave pública invalidada do CNJ na fixture
`tests/fixtures/resposta_401_chave_invalidada.json` (resposta real do servidor, chave que o
próprio CNJ publica), o número de processo de exemplo da wiki do CNJ num teste, e o e-mail do
autor nos metadados dos commits e no `pyproject.toml` (já público nos outros repositórios dele).

## 2026-12-12 — Deploy pela integração Git da Vercel, com Root Directory `web`

**Decisão:** o projeto da Vercel, que tinha sido ligado ao GitHub, passa a ter Root Directory
`web`. O painel é publicado pelo push na `main`; o workflow mensal só commita os JSON e não
chama mais a CLI da Vercel (saem o segredo `VERCEL_TOKEN`, as variáveis `VERCEL_*` e a opção
`forcar_deploy`). A CLI fica ligada na raiz do repositório (`.vercel/` fora do git). Substitui a
decisão de 2026-12-10 sobre deploy só pela CLI em `web/`.
**Motivo:** com a integração ligada e sem Root Directory, cada push gerava um deploy com erro
(`vite: command not found` na raiz). Com `web`, o push publica sozinho e o deploy mensal deixa
de depender de um token. Pedido do Guilherme.
**Alternativas:** desligar a integração Git e seguir com a CLI (manteria o `VERCEL_TOKEN` como
pendência para o deploy mensal).
