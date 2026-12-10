-- Camada bronze: visão sobre os arquivos Parquet gravados pelo coletor.
--
-- Parâmetros (substituídos por panorama_justica.transformacao antes da execução):
--   {{arquivos_bronze}}  lista SQL com os caminhos dos Parquet da bronze, com barras normais
--                        (ex.: ['C:/dados/bronze/tribunal=TJPI/ano_ajuizamento=2020/c-p000001.parquet']).
--                        A lista é montada em Python, e não com glob, para caminhos com
--                        colchetes funcionarem.
--   {{data_referencia}}  (usado só a partir de 02_silver.sql)
--
-- Para rodar à mão no CLI do DuckDB, troque o marcador por um glob, ex.:
-- 'data/bronze/**/*.parquet'.
-- Todos os comandos usam CREATE OR REPLACE: rodar de novo dá o mesmo resultado.

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

-- A bronze continua nos arquivos Parquet; aqui é só uma visão. As colunas `tribunal` e
-- `ano_ajuizamento` vêm do caminho (particionamento Hive). `ano_ajuizamento` é o ano
-- usado na partição pelo coletor (0 = desconhecido), não o ano validado da silver.
CREATE OR REPLACE VIEW bronze.documento AS
SELECT
    upper(tribunal) AS tribunal,
    ano_ajuizamento AS ano_particao,
    id,
    numero_processo,
    grau,
    data_ajuizamento,
    data_hora_ultima_atualizacao,
    "timestamp",
    sort,
    documento,
    coleta_id,
    coletado_em
FROM read_parquet(
    {{arquivos_bronze}},
    hive_partitioning = true,
    union_by_name = true,
    hive_types = {'tribunal': VARCHAR, 'ano_ajuizamento': INTEGER}
);
