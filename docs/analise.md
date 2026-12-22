# Análise exploratória

> **Situação em 2026-12-10:** a coleta real ainda não rodou, porque a chave pública do
> DataJud está invalidada (ver [operacao.md](operacao.md#chave-da-api)). Este documento já traz o método, as
> perguntas e as limitações, que não dependem dos números. A seção "Achados" fica vazia de
> propósito: nenhum número sintético deve ser lido como achado.

## Como gerar os números

Depois da coleta real e da transformação:

```bash
uv run panorama relatorio --saida docs/numeros.md
```

O comando lê a camada gold e escreve, em Markdown, as tabelas de recorte e qualidade,
duração até a baixa por tribunal e grau, classes mais frequentes, entradas por ano, órgãos mais
rápidos e mais lentos e participação do processo eletrônico. Com os dados de exemplo
(`uv run panorama --dados data/exemplo relatorio`) o relatório sai com um aviso de dados
sintéticos no topo.

## Perguntas e como cada uma é medida

| Pergunta | Medida | Tabela gold |
| --- | --- | --- |
| Quanto tempo um processo leva no TJ-PI, comparado ao TJ-MA e ao TJ-CE? | Mediana e quartis de dias do ajuizamento à baixa, só entre baixados; idade mediana dos pendentes à parte | `gold.duracao` (recortes por tribunal, grau, classe e ano) |
| Quais classes e assuntos mais entram por ano? | Processos por ano de ajuizamento | `gold.entradas_ano_classe`, `gold.entradas_ano_assunto` |
| Quais varas concentram mais processos e quais são mais rápidas? | Processos por órgão julgador atual; mediana até a baixa com ao menos 30 baixados | `gold.orgao` |
| Que parte dos processos é eletrônica, e em que sistema? | Processos por formato e sistema | `gold.formato_sistema` |

## O que conferir quando os dados reais chegarem

1. **Tamanho e cobertura da amostra.** Comparar `coletados` com `total_estimado` de cada
   coleta (checkpoint) e o período de ajuizamento coberto (`gold.qualidade`).
2. **Campos faltantes.** Proporção sem data de ajuizamento, sem movimentos, sem assunto e sem
   órgão, por tribunal. Um tribunal com muitos processos sem movimento terá a taxa de baixa
   subestimada.
3. **Duplicados.** Quantos documentos a deduplicação descartou e se algum tribunal repete o
   mesmo processo com classes ou órgãos diferentes (o `id` do DataJud inclui os dois).
4. **Códigos de baixa.** Se algum tribunal quase não usa o movimento 22 (Baixa Definitiva),
   conferir se registra o fim do processo com outro código e avaliar incluí-lo em
   `silver.movimento_baixa_ref`.
5. **Empates de `@timestamp`.** Ver o risco descrito em `docs/DECISOES.md` (paginação).
6. **Validação externa.** Comparar a taxa de baixa e a participação eletrônica com o relatório
   Justiça em Números do CNJ do mesmo ano; diferenças grandes indicam viés da amostra.

## Limitações

- **Amostra, não censo.** A atualização mensal sorteia a amostra (`--aleatoria`, ver
  [operacao.md](operacao.md#coleta-real)). Sem essa opção, a coleta segue a ordem de indexação
  no DataJud (`@timestamp`) e não é sorteada: os primeiros documentos coletados são os que o
  índice atualizou há mais tempo, que tendem a ser processos parados ou já encerrados. Isso pode
  puxar a taxa de baixa para cima e a idade dos pendentes para baixo. O modo `--atualizacao` puxa
  para o lado oposto: traz os documentos indexados no último mês, que tendem a ser processos
  novos ou com movimento recente. A soma dos dois não é uma amostra aleatória; conferir o peso
  de cada coleta (`coleta_id` termina em `_atualizacao` no modo `--atualizacao`).
- **Só processos públicos.** A API Pública não expõe processos em sigilo (família, criminal com
  segredo de justiça), então essas áreas ficam sub-representadas.
- **O que "baixa" significa.** Aqui, baixa é o primeiro movimento TPU 22 (Baixa Definitiva) ou
  246 (Arquivamento Definitivo) depois do ajuizamento. Não é o trânsito em julgado nem o fim do
  mérito; um processo pode ser baixado num grau e seguir em outro (cada grau conta como um
  processo na silver).
- **Pendentes são censurados.** A duração só é conhecida para os baixados. A mediana entre
  baixados subestima o tempo dos processos longos, que ainda não terminaram. Uma análise de
  sobrevivência (Kaplan-Meier) trataria essa censura e fica como melhoria.
- **Órgão atual.** O órgão julgador do documento é o atual; processos redistribuídos contam na
  vara de destino.
- **Ano em curso incompleto.** O último ano tem só os meses até a coleta.

## Achados

_Ainda não há. Esta seção será escrita a partir do `panorama relatorio` com a coleta real._
