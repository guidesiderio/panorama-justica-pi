-- Camada gold: métricas prontas para o painel e a análise.
-- Depende de 02_silver.sql. Todas as tabelas são recriadas a cada execução.
--
-- Convenções:
--   * Durações em dias. "baixados" usa a duração até a baixa; "pendentes" usa o tempo
--     decorrido até o último movimento conhecido (idade, não duração final).
--   * Medianas e quartis só fazem sentido com amostra razoável: a coluna `n_baixados`
--     acompanha cada métrica para o painel decidir o que mostrar.
--   * Nas tabelas com GROUPING SETS, NULL numa dimensão de agrupamento significa "todos";
--     a coluna `recorte` diz quais dimensões estão abertas naquela linha.
--   * Nomes de classe, assunto e órgão: o mais frequente para cada código (os tribunais
--     às vezes grafam o mesmo código de jeitos diferentes).

------------------------------------------------------------------------------------------
-- Dimensões com nome canônico por código
------------------------------------------------------------------------------------------

CREATE OR REPLACE TABLE gold.dim_classe AS
SELECT classe_codigo, mode(classe_nome) AS classe_nome
FROM silver.processo
WHERE classe_codigo IS NOT NULL
GROUP BY classe_codigo
ORDER BY classe_codigo;

CREATE OR REPLACE TABLE gold.dim_assunto AS
SELECT assunto_codigo, mode(assunto_nome) AS assunto_nome
FROM silver.assunto
WHERE assunto_codigo IS NOT NULL
GROUP BY assunto_codigo
ORDER BY assunto_codigo;

CREATE OR REPLACE TABLE gold.dim_orgao AS
SELECT
    tribunal,
    orgao_codigo,
    mode(orgao_nome) AS orgao_nome,
    mode(municipio_ibge) AS municipio_ibge
FROM silver.processo
WHERE orgao_codigo IS NOT NULL
GROUP BY tribunal, orgao_codigo
ORDER BY tribunal, orgao_codigo;

------------------------------------------------------------------------------------------
-- Duração por tribunal, grau, classe e ano de ajuizamento
------------------------------------------------------------------------------------------

CREATE OR REPLACE TABLE gold.duracao AS
WITH base AS (
    SELECT
        tribunal,
        grau,
        classe_codigo,
        ano_ajuizamento,
        situacao,
        duracao_dias
    FROM silver.processo
    WHERE data_ajuizamento IS NOT NULL
)
SELECT
    tribunal,
    grau,
    classe_codigo,
    ano_ajuizamento,
    concat_ws('+',
        'tribunal',
        CASE WHEN grouping(grau) = 0 THEN 'grau' END,
        CASE WHEN grouping(classe_codigo) = 0 THEN 'classe' END,
        CASE WHEN grouping(ano_ajuizamento) = 0 THEN 'ano' END
    ) AS recorte,
    count(*) AS n_processos,
    count(*) FILTER (situacao = 'baixado') AS n_baixados,
    round(count(*) FILTER (situacao = 'baixado') / count(*), 4) AS taxa_baixa,
    quantile_cont(duracao_dias, 0.5) FILTER (situacao = 'baixado') AS mediana_dias_baixa,
    quantile_cont(duracao_dias, 0.25) FILTER (situacao = 'baixado') AS p25_dias_baixa,
    quantile_cont(duracao_dias, 0.75) FILTER (situacao = 'baixado') AS p75_dias_baixa,
    round(avg(duracao_dias) FILTER (situacao = 'baixado'), 1) AS media_dias_baixa,
    count(duracao_dias) FILTER (situacao = 'pendente') AS n_pendentes_com_idade,
    quantile_cont(duracao_dias, 0.5) FILTER (situacao = 'pendente') AS mediana_idade_pendentes
FROM base
GROUP BY GROUPING SETS (
    (tribunal),
    (tribunal, grau),
    (tribunal, classe_codigo),
    (tribunal, ano_ajuizamento),
    (tribunal, grau, classe_codigo),
    (tribunal, grau, ano_ajuizamento)
)
ORDER BY recorte, tribunal, grau, classe_codigo, ano_ajuizamento;

------------------------------------------------------------------------------------------
-- Entradas (casos novos) por ano
------------------------------------------------------------------------------------------

CREATE OR REPLACE TABLE gold.entradas_ano AS
SELECT tribunal, ano_ajuizamento, grau, count(*) AS n_processos
FROM silver.processo
WHERE ano_ajuizamento IS NOT NULL
GROUP BY ALL
ORDER BY tribunal, ano_ajuizamento, grau;

CREATE OR REPLACE TABLE gold.entradas_ano_classe AS
SELECT tribunal, ano_ajuizamento, classe_codigo, count(*) AS n_processos
FROM silver.processo
WHERE ano_ajuizamento IS NOT NULL AND classe_codigo IS NOT NULL
GROUP BY ALL
ORDER BY tribunal, ano_ajuizamento, n_processos DESC, classe_codigo;

-- Um processo com vários assuntos conta uma vez em cada assunto; a soma por ano passa,
-- portanto, do total de processos.
CREATE OR REPLACE TABLE gold.entradas_ano_assunto AS
SELECT p.tribunal, p.ano_ajuizamento, a.assunto_codigo, count(DISTINCT (p.numero_processo, p.grau))
    AS n_processos
FROM silver.processo AS p
JOIN silver.assunto AS a USING (tribunal, numero_processo, grau)
WHERE p.ano_ajuizamento IS NOT NULL AND a.assunto_codigo IS NOT NULL
GROUP BY ALL
ORDER BY p.tribunal, p.ano_ajuizamento, n_processos DESC, a.assunto_codigo;

------------------------------------------------------------------------------------------
-- Órgãos julgadores (varas)
------------------------------------------------------------------------------------------

-- O órgão é o atual do processo (campo orgaoJulgador do documento).
CREATE OR REPLACE TABLE gold.orgao AS
SELECT
    p.tribunal,
    p.orgao_codigo,
    count(*) AS n_processos,
    count(*) FILTER (p.situacao = 'baixado') AS n_baixados,
    count(*) FILTER (p.situacao = 'pendente') AS n_pendentes,
    round(count(*) FILTER (p.situacao = 'baixado') / count(*), 4) AS taxa_baixa,
    quantile_cont(p.duracao_dias, 0.5) FILTER (p.situacao = 'baixado') AS mediana_dias_baixa,
    quantile_cont(p.duracao_dias, 0.5) FILTER (p.situacao = 'pendente')
        AS mediana_idade_pendentes,
    min(p.ano_ajuizamento) AS primeiro_ano,
    max(p.ano_ajuizamento) AS ultimo_ano
FROM silver.processo AS p
WHERE p.orgao_codigo IS NOT NULL
GROUP BY ALL
ORDER BY p.tribunal, n_processos DESC, p.orgao_codigo;

------------------------------------------------------------------------------------------
-- Processo eletrônico e sistema
------------------------------------------------------------------------------------------

CREATE OR REPLACE TABLE gold.formato_sistema AS
SELECT
    tribunal,
    ano_ajuizamento,
    coalesce(formato_nome, 'Não informado') AS formato,
    coalesce(sistema_nome, 'Não informado') AS sistema,
    count(*) AS n_processos
FROM silver.processo
GROUP BY ALL
ORDER BY tribunal, ano_ajuizamento NULLS FIRST, n_processos DESC;

------------------------------------------------------------------------------------------
-- Qualidade dos dados
------------------------------------------------------------------------------------------

-- Uma linha por tribunal com o que entrou na bronze e o que se perdeu ou ficou incompleto.
CREATE OR REPLACE TABLE gold.qualidade AS
WITH bronze AS (
    SELECT
        tribunal,
        count(*) AS documentos_bronze,
        count(*) FILTER (nullif(trim(numero_processo), '') IS NULL) AS documentos_sem_numero,
        count(DISTINCT id) AS ids_distintos
    FROM bronze.documento
    GROUP BY tribunal
),
silver AS (
    SELECT
        tribunal,
        count(*) AS processos,
        count(*) FILTER (data_ajuizamento IS NULL) AS sem_data_ajuizamento,
        count(*) FILTER (qtd_movimentos = 0) AS sem_movimentos,
        count(*) FILTER (classe_codigo IS NULL) AS sem_classe,
        count(*) FILTER (orgao_codigo IS NULL) AS sem_orgao,
        count(*) FILTER (situacao = 'baixado') AS baixados,
        min(data_ajuizamento) AS primeiro_ajuizamento,
        max(data_ajuizamento) AS ultimo_ajuizamento,
        max(data_hora_ultima_atualizacao) AS ultima_atualizacao
    FROM silver.processo
    GROUP BY tribunal
),
sem_assunto AS (
    SELECT p.tribunal, count(*) AS sem_assunto
    FROM silver.processo AS p
    ANTI JOIN silver.assunto AS a USING (tribunal, numero_processo, grau)
    GROUP BY p.tribunal
)
SELECT
    b.tribunal,
    b.documentos_bronze,
    b.documentos_sem_numero,
    b.documentos_bronze - b.documentos_sem_numero - coalesce(s.processos, 0)
        AS duplicados_descartados,
    coalesce(s.processos, 0) AS processos,
    coalesce(s.sem_data_ajuizamento, 0) AS sem_data_ajuizamento,
    coalesce(s.sem_movimentos, 0) AS sem_movimentos,
    coalesce(x.sem_assunto, 0) AS sem_assunto,
    coalesce(s.sem_classe, 0) AS sem_classe,
    coalesce(s.sem_orgao, 0) AS sem_orgao,
    coalesce(s.baixados, 0) AS baixados,
    s.primeiro_ajuizamento,
    s.ultimo_ajuizamento,
    s.ultima_atualizacao
FROM bronze AS b
LEFT JOIN silver AS s USING (tribunal)
LEFT JOIN sem_assunto AS x USING (tribunal)
ORDER BY b.tribunal;

-- Coletas que alimentaram a bronze (a exportação usa para avisar quando os dados são
-- sintéticos, coleta `sintetico_*`).
CREATE OR REPLACE TABLE gold.coleta AS
SELECT
    tribunal,
    coleta_id,
    count(*) AS documentos,
    min(coletado_em) AS primeira_gravacao,
    max(coletado_em) AS ultima_gravacao
FROM bronze.documento
GROUP BY ALL
ORDER BY tribunal, coleta_id;
