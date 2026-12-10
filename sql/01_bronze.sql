-- Camada bronze: visão sobre os arquivos Parquet gravados pelo coletor.
--
-- Parâmetros (substituídos por panorama_justica.transformacao antes da execução):
--   {{caminho_bronze}}   literal SQL com o caminho da pasta bronze, com barras normais
--                        (ex.: 'C:/dados/bronze'). Os arquivos ficam em
--                        tribunal=<SIGLA>/ano_ajuizamento=<AAAA>/<coleta>-p<pagina>.parquet.
--   {{data_referencia}}  literal SQL do tipo DATE (ex.: DATE '2026-12-09'); datas
--                        posteriores a ela são tratadas como inválidas.
--
-- Para rodar à mão no CLI do DuckDB, troque os dois marcadores pelos valores desejados.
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
    {{caminho_bronze}} || '/**/*.parquet',
    hive_partitioning = true,
    union_by_name = true,
    hive_types = {'tribunal': VARCHAR, 'ano_ajuizamento': INTEGER}
);
