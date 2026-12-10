-- Camada silver: processos deduplicados, com datas validadas, assuntos e movimentos
-- normalizados e a regra de baixa aplicada.
--
-- Parâmetro (substituído por panorama_justica.transformacao):
--   {{data_referencia}}  literal DATE (ex.: DATE '2026-12-09'); datas posteriores a ela
--                        são tratadas como inválidas (NULL).
-- Depende de 01_bronze.sql (visão bronze.documento).

------------------------------------------------------------------------------------------
-- Macros auxiliares
------------------------------------------------------------------------------------------

-- Lê as datas do DataJud, que chegam em formatos diferentes conforme o tribunal:
--   ISO 8601 ('2018-10-29T00:00:00.000Z'), compacto 'AAAAMMDDhhmmss' ('20181029000000'),
--   'AAAAMMDDhhmm', 'AAAAMMDD' e milissegundos desde 1970 (13 dígitos, ou seja, de 2001-09
--   em diante). Ilegível vira NULL. Mesma regra de panorama_justica.bronze.interpretar_data.
-- O fuso informado no texto ISO é ignorado: vale a data/hora como escrita (para contar
-- dias isso basta).
CREATE OR REPLACE MACRO silver.ler_data(texto) AS (
    CASE
        WHEN texto IS NULL OR trim(texto) = '' THEN NULL
        WHEN regexp_full_match(trim(texto), '[0-9]{14}')
            THEN try_strptime(trim(texto), '%Y%m%d%H%M%S')
        WHEN regexp_full_match(trim(texto), '[0-9]{12}')
            THEN try_strptime(trim(texto), '%Y%m%d%H%M')
        WHEN regexp_full_match(trim(texto), '[0-9]{8}')
            THEN try_strptime(trim(texto), '%Y%m%d')
        WHEN regexp_full_match(trim(texto), '[0-9]{13}')
            THEN epoch_ms(TRY_CAST(trim(texto) AS BIGINT))
        ELSE TRY_CAST(trim(texto) AS TIMESTAMP)
    END
);

-- Momento plausível: data entre 1950-01-01 e a data de referência (inclusive); senão NULL.
CREATE OR REPLACE MACRO silver.momento_valido(momento) AS (
    CASE
        WHEN CAST(momento AS DATE) BETWEEN DATE '1950-01-01' AND {{data_referencia}}
            THEN momento
    END
);

-- Lista de objetos JSON em `caminho` do documento, tolerante aos formatos vistos no
-- DataJud: campo ausente ou nulo vira lista vazia, objeto solto vira lista de um item e
-- listas aninhadas ([{...}, [{...}, {...}]]) são achatadas. Itens que não são objetos
-- são descartados por quem chama.
CREATE OR REPLACE MACRO silver.lista_json(doc, caminho) AS (
    CASE json_type(doc, caminho)
        WHEN 'ARRAY' THEN flatten(list_transform(
            json_extract(doc, caminho || '[*]'),
            lambda item: CASE
                WHEN json_type(item) = 'ARRAY' THEN json_extract(item, '$[*]')
                ELSE [item]
            END
        ))
        WHEN 'OBJECT' THEN [json_extract(doc, caminho)]
        ELSE CAST([] AS JSON[])
    END
);

-- Número do processo só com dígitos; vazio vira NULL.
CREATE OR REPLACE MACRO silver.normalizar_numero(numero) AS (
    nullif(regexp_replace(coalesce(numero, ''), '[^0-9]', '', 'g'), '')
);

-- Grau em maiúsculas; ausente vira 'NI' (não informado).
CREATE OR REPLACE MACRO silver.normalizar_grau(grau) AS (
    coalesce(upper(nullif(trim(grau), '')), 'NI')
);

------------------------------------------------------------------------------------------
-- Referência: movimentos que contam como baixa
------------------------------------------------------------------------------------------

-- Códigos da Tabela Processual Unificada (TPU) de movimentos do CNJ que marcam o fim do
-- processo na instância. Para mudar a regra de baixa, edite esta lista.
--   22  Baixa Definitiva: o processo sai do acervo do órgão (critério do Justiça em
--       Números para "processo baixado").
--   246 Definitivo: arquivamento definitivo (alguns tribunais registram só este).
CREATE OR REPLACE TABLE silver.movimento_baixa_ref AS
SELECT * FROM (
    VALUES
        (22, 'Baixa Definitiva'),
        (246, 'Definitivo (arquivamento definitivo)')
) AS t(codigo, descricao);

------------------------------------------------------------------------------------------
-- Deduplicação
------------------------------------------------------------------------------------------

-- Um processo (tribunal + número + grau) pode aparecer em vários documentos: o id do
-- DataJud inclui classe e órgão julgador, e a mesma página pode ter sido coletada mais de
-- uma vez. Fica o documento com a maior dataHoraUltimaAtualizacao; empate se resolve pelo
-- maior @timestamp, depois pelo menor id e, por fim, pela coleta mais recente.
-- O número é normalizado para só dígitos (a numeração CNJ às vezes vem com pontos e traço) e
-- o grau para maiúsculas; grau ausente vira 'NI' (não informado), para não virar NULL nas
-- junções nem se confundir com o "todos" dos GROUPING SETS da gold.
-- Documentos sem número de processo não entram (contados em gold.qualidade).
CREATE OR REPLACE TEMP TABLE escolhido AS
WITH candidatos AS (
    SELECT
        tribunal,
        silver.normalizar_numero(numero_processo) AS numero_processo,
        silver.normalizar_grau(grau) AS grau,
        id,
        documento,
        data_ajuizamento AS data_ajuizamento_texto,
        silver.ler_data(data_hora_ultima_atualizacao) AS data_hora_ultima_atualizacao,
        silver.ler_data("timestamp") AS momento_indexacao,
        coletado_em
    FROM bronze.documento
    WHERE silver.normalizar_numero(numero_processo) IS NOT NULL
)
SELECT
    row_number() OVER (ORDER BY tribunal, numero_processo, grau) AS chave,
    *
FROM candidatos
QUALIFY row_number() OVER (
    PARTITION BY tribunal, numero_processo, grau
    ORDER BY
        data_hora_ultima_atualizacao DESC NULLS LAST,
        momento_indexacao DESC NULLS LAST,
        id ASC NULLS LAST,
        coletado_em DESC NULLS LAST
) = 1;

------------------------------------------------------------------------------------------
-- Movimentos e assuntos
------------------------------------------------------------------------------------------

-- `ordem` é a posição do item na lista do documento (depois de achatar listas aninhadas).
CREATE OR REPLACE TABLE silver.movimento AS
WITH itens AS (
    SELECT e.chave, u.item, u.ordem
    FROM escolhido AS e,
        unnest(silver.lista_json(e.documento, '$.movimentos')) WITH ORDINALITY AS u(item, ordem)
)
SELECT
    e.tribunal,
    e.numero_processo,
    e.grau,
    i.ordem,
    TRY_CAST(i.item ->> '$.codigo' AS INTEGER) AS movimento_codigo,
    i.item ->> '$.nome' AS movimento_nome,
    silver.momento_valido(silver.ler_data(i.item ->> '$.dataHora')) AS data_hora,
    TRY_CAST(i.item ->> '$.orgaoJulgador.codigoOrgao' AS BIGINT) AS orgao_codigo,
    i.item ->> '$.orgaoJulgador.nomeOrgao' AS orgao_nome,
    e.chave
FROM itens AS i
JOIN escolhido AS e USING (chave)
WHERE json_type(i.item) = 'OBJECT'
ORDER BY e.tribunal, e.numero_processo, e.grau, i.ordem;

CREATE OR REPLACE TABLE silver.assunto AS
WITH itens AS (
    SELECT e.chave, u.item, u.ordem
    FROM escolhido AS e,
        unnest(silver.lista_json(e.documento, '$.assuntos')) WITH ORDINALITY AS u(item, ordem)
)
SELECT
    e.tribunal,
    e.numero_processo,
    e.grau,
    TRY_CAST(i.item ->> '$.codigo' AS INTEGER) AS assunto_codigo,
    i.item ->> '$.nome' AS assunto_nome,
    i.ordem,
    e.chave
FROM itens AS i
JOIN escolhido AS e USING (chave)
WHERE json_type(i.item) = 'OBJECT'
ORDER BY e.tribunal, e.numero_processo, e.grau, i.ordem;

------------------------------------------------------------------------------------------
-- Processo
------------------------------------------------------------------------------------------

CREATE OR REPLACE TABLE silver.processo AS
WITH base AS (
    SELECT
        chave,
        tribunal,
        numero_processo,
        grau,
        id,
        CAST(silver.momento_valido(silver.ler_data(data_ajuizamento_texto)) AS DATE)
            AS data_ajuizamento,
        TRY_CAST(documento ->> '$.classe.codigo' AS INTEGER) AS classe_codigo,
        documento ->> '$.classe.nome' AS classe_nome,
        documento ->> '$.formato.nome' AS formato_nome,
        documento ->> '$.sistema.nome' AS sistema_nome,
        TRY_CAST(documento ->> '$.orgaoJulgador.codigo' AS BIGINT) AS orgao_codigo,
        documento ->> '$.orgaoJulgador.nome' AS orgao_nome,
        TRY_CAST(documento ->> '$.orgaoJulgador.codigoMunicipioIBGE' AS INTEGER)
            AS municipio_ibge,
        TRY_CAST(documento ->> '$.nivelSigilo' AS INTEGER) AS nivel_sigilo,
        data_hora_ultima_atualizacao
    FROM escolhido
),
resumo_movimentos AS (
    SELECT
        chave,
        count(*) AS qtd_movimentos,
        CAST(min(data_hora) AS DATE) AS data_primeiro_movimento,
        CAST(max(data_hora) AS DATE) AS data_ultimo_movimento
    FROM silver.movimento
    GROUP BY chave
),
-- Baixa = primeiro movimento de baixa na data do ajuizamento ou depois dela. Movimentos de
-- baixa anteriores ao ajuizamento são erro de cadastro e ficam de fora. Sem data de
-- ajuizamento válida, vale o primeiro movimento de baixa (a duração fica NULL de qualquer
-- forma).
baixa AS (
    SELECT m.chave, CAST(min(m.data_hora) AS DATE) AS data_baixa
    FROM silver.movimento AS m
    JOIN base AS b USING (chave)
    WHERE m.movimento_codigo IN (SELECT codigo FROM silver.movimento_baixa_ref)
        AND m.data_hora IS NOT NULL
        AND (b.data_ajuizamento IS NULL OR CAST(m.data_hora AS DATE) >= b.data_ajuizamento)
    GROUP BY m.chave
),
juntos AS (
    SELECT
        b.*,
        coalesce(r.qtd_movimentos, 0) AS qtd_movimentos,
        r.data_primeiro_movimento,
        r.data_ultimo_movimento,
        x.data_baixa
    FROM base AS b
    LEFT JOIN resumo_movimentos AS r USING (chave)
    LEFT JOIN baixa AS x USING (chave)
)
SELECT
    tribunal,
    numero_processo,
    grau,
    id,
    data_ajuizamento,
    CAST(year(data_ajuizamento) AS INTEGER) AS ano_ajuizamento,
    classe_codigo,
    classe_nome,
    formato_nome,
    sistema_nome,
    orgao_codigo,
    orgao_nome,
    municipio_ibge,
    nivel_sigilo,
    qtd_movimentos,
    data_primeiro_movimento,
    data_ultimo_movimento,
    data_baixa,
    CASE WHEN data_baixa IS NOT NULL THEN 'baixado' ELSE 'pendente' END AS situacao,
    -- Baixado: dias do ajuizamento à baixa. Pendente: dias do ajuizamento ao último
    -- movimento conhecido (tempo decorrido, não duração final). Negativo vira NULL.
    CASE
        WHEN date_diff('day', data_ajuizamento, coalesce(data_baixa, data_ultimo_movimento))
            >= 0
            THEN date_diff('day', data_ajuizamento, coalesce(data_baixa, data_ultimo_movimento))
    END AS duracao_dias,
    data_hora_ultima_atualizacao,
    chave
FROM juntos
ORDER BY tribunal, numero_processo, grau;

-- A chave interna só serve para ligar as tabelas durante a carga.
ALTER TABLE silver.movimento DROP COLUMN chave;
ALTER TABLE silver.assunto DROP COLUMN chave;
ALTER TABLE silver.processo DROP COLUMN chave;
