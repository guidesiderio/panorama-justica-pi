# Formato dos dados do DataJud

Este documento descreve o que a API Pública do DataJud devolve e como o projeto guarda esses
dados. As fontes são o glossário oficial (https://datajud-wiki.cnj.jus.br/api-publica/glossario),
os exemplos da wiki e, quando a coleta real rodar, o perfil gerado a partir da amostra do TJ-PI.

> **Situação em 2026-12-09:** a chave pública publicada na wiki do CNJ está invalidada no
> servidor (HTTP 401, `api key ... has been invalidated`), inclusive para TJ-MA e sem chave.
> Por isso a seção "Perfil da amostra real" abaixo ainda não foi preenchida. O script do primeiro
> passo está pronto: `uv run panorama amostra --tribunal tjpi --n 100` grava
> `data/amostras/tjpi_100.json` e `uv run panorama perfil data/amostras/tjpi_100.json` imprime a
> tabela de perfil em Markdown para colar aqui.

## Requisição

- `POST https://api-publica.datajud.cnj.jus.br/api_publica_<sigla>/_search` (ex.: `api_publica_tjpi`).
- Cabeçalhos: `Authorization: APIKey <chave pública>` e `Content-Type: application/json`.
- Corpo em Elasticsearch Query DSL. Página máxima de 10.000 documentos (`size`).
- Paginação profunda com `search_after`, ordenando por `@timestamp` (como indica a wiki).
  A resposta traz em cada hit um array `sort`; o do último hit vai no `search_after` da próxima
  consulta.
- `hits.total` vem limitado a 10.000 (`relation: gte`) a menos que se peça `track_total_hits: true`.

## Resposta

```text
took, timed_out, _shards
hits
├── total { value, relation }
└── hits[]
    ├── _index   "api_publica_tjpi"
    ├── _id      chave Tribunal_Classe_Grau_OrgaoJulgador_NumeroProcesso
    ├── _source  o documento do processo (abaixo)
    └── sort     [millis do @timestamp]  (só quando a consulta ordena)
```

## Documento do processo (`_source`)

| Campo | Tipo | Descrição | Exemplo (wiki) |
| --- | --- | --- | --- |
| `id` | texto | Chave `Tribunal_Classe_Grau_OrgaoJulgador_NumeroProcesso` | `TRF1_436_JE_16403_00008323520184013202` |
| `tribunal` | texto | Sigla do tribunal | `TRF1` |
| `numeroProcesso` | texto | Numeração única CNJ sem formatação (20 dígitos) | `00008323520184013202` |
| `dataAjuizamento` | data | Data de ajuizamento na capa do processo | `2018-10-29T00:00:00.000Z` |
| `grau` | texto | Instância: `G1`, `G2`, `JE` (juizado), `TR` (turma recursal), `SUP` etc. | `JE` |
| `nivelSigilo` | inteiro | Nível de sigilo (a API pública só expõe processos públicos, `0`) | `0` |
| `formato.codigo` / `formato.nome` | inteiro / texto | Físico ou Eletrônico | `1` / `Eletrônico` |
| `sistema.codigo` / `sistema.nome` | inteiro / texto | Sistema processual de origem | `1` / `Pje` |
| `classe.codigo` / `classe.nome` | inteiro / texto | Classe processual (TPU) | `436` / `Procedimento do Juizado Especial Cível` |
| `assuntos[]` `.codigo` / `.nome` | lista | Assuntos (TPU) | `6177` / `Concessão` |
| `orgaoJulgador.codigo` / `.nome` | inteiro / texto | Serventia ou vara **atual** do processo | `16403` / `JEF Adj - Tefé` |
| `orgaoJulgador.codigoMunicipioIBGE` | inteiro | Município da serventia | `5128` |
| `movimentos[]` `.codigo` / `.nome` / `.dataHora` | lista | Movimentos (TPU) com data e hora | `26` / `Distribuição` / `2018-10-30T14:06:24.000Z` |
| `movimentos[].complementosTabelados[]` | lista | `codigo`, `valor`, `nome`, `descricao` do complemento | `tipo_de_distribuicao_redistribuicao` |
| `movimentos[].orgaoJulgador` | objeto | `codigoOrgao`, `nomeOrgao` onde o movimento ocorreu | |
| `dataHoraUltimaAtualizacao` | data | Última atualização na origem | `2023-07-21T19:10:08.483Z` |
| `@timestamp` | data | Atualização do documento no índice (usado na paginação) | `2023-08-14T11:50:51.994Z` |

### Cuidados conhecidos

- **Formato de data pode variar por tribunal.** Além do ISO 8601 da wiki, relatos de quem usa a
  API indicam `dataAjuizamento` no formato compacto `AAAAMMDDhhmmss` (ex.: `20181029000000`) em
  alguns tribunais; isso precisa ser confirmado na amostra real. O pipeline aceita os dois (e
  `AAAAMMDDhhmm`, `AAAAMMDD` e milissegundos com 13 dígitos) e trata o resto como data ausente.
- **O mesmo processo pode ter mais de um documento.** O `id` inclui classe, grau e órgão; se o
  processo muda de vara ou de classe, ou se aparece em outro grau, surgem documentos distintos.
  A camada silver deduplica por tribunal + número (só dígitos) + grau (maiúsculo; `NI` quando
  ausente).
- **`orgaoJulgador` é o órgão atual**, não necessariamente o de origem.
- **Movimentos e assuntos podem faltar** ou vir vazios em parte dos processos.

## Como o projeto guarda (camada bronze)

Parquet em `data/bronze/tribunal=<SIGLA>/ano_ajuizamento=<AAAA>/<coleta>-p<página>.parquet`
(ano `0` quando a data de ajuizamento falta ou é implausível). Colunas: `id`, `numero_processo`,
`grau`, `data_ajuizamento`, `data_hora_ultima_atualizacao`, `timestamp` (texto bruto),
`sort` (JSON), `documento` (o `_source` inteiro como JSON), `coleta_id`, `coletado_em` (UTC).

## Perfil da amostra real

Pendente até a API aceitar a chave (ver [operacao.md](operacao.md#chave-da-api)).
