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
