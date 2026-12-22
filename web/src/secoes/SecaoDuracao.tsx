import * as Plot from '@observablehq/plot'
import { useCallback, useMemo } from 'react'
import { Grafico } from '../componentes/Grafico'
import { Legenda } from '../componentes/Legenda'
import { Bloco, Secao } from '../componentes/Secao'
import { TabelaDados } from '../componentes/Tabela'
import { duracaoPorAno, duracaoPorClasse, duracaoResumo } from '../lib/dados'
import {
  diasPorExtenso,
  formatarDias,
  formatarNumero,
  formatarPercentual,
  nomeGrau,
  siglaLegivel,
} from '../lib/formato'
import { anoBR, base, corTribunais, encurtar, numeroBR } from '../lib/plot'
import type { Paleta } from '../lib/tema'
import { avisoFiltros, fraseDuracao } from '../lib/textos'
import type { Dados, Duracao, Filtros } from '../lib/tipos'

interface Props {
  dados: Dados
  filtros: Filtros
  paleta: Paleta
  anoIncompleto: number | null
  anosTodos: [number, number]
}

function dicaDuracao(d: Duracao): string {
  return [
    `${siglaLegivel(d.tribunal)}${d.classe_nome ? ` · ${d.classe_nome}` : ''}${d.ano_ajuizamento ? ` · ${d.ano_ajuizamento}` : ''}`,
    `Mediana: ${formatarDias(d.mediana_dias_baixa)}`,
    `Metade central: ${formatarNumero(d.p25_dias_baixa)} a ${formatarNumero(d.p75_dias_baixa)} dias`,
    `Baixados: ${formatarNumero(d.n_baixados)} de ${formatarNumero(d.n_processos)} (${formatarPercentual(d.taxa_baixa)})`,
  ].join('\n')
}

export function SecaoDuracao({ dados, filtros, paleta, anoIncompleto, anosTodos }: Props) {
  const resumo = useMemo(() => duracaoResumo(dados.duracao, filtros), [dados.duracao, filtros])
  const porAno = useMemo(() => duracaoPorAno(dados.duracao, filtros), [dados.duracao, filtros])
  const porClasse = useMemo(() => duracaoPorClasse(dados.duracao, filtros), [dados.duracao, filtros])
  const cor = useMemo(() => corTribunais(paleta, filtros.tribunais), [paleta, filtros.tribunais])
  const comMediana = useMemo(() => resumo.filter((d) => d.mediana_dias_baixa != null), [resumo])

  const recorteTexto = [
    filtros.grau ? nomeGrau(filtros.grau) : null,
    filtros.classe ? (resumo[0]?.classe_nome ?? `classe ${filtros.classe}`) : null,
  ]
    .filter(Boolean)
    .join(' · ')

  const construirIntervalo = useCallback(
    (largura: number) => {
      if (comMediana.length === 0) return null
      return Plot.plot(
        base(paleta, largura, {
          height: 36 + comMediana.length * 52,
          marginLeft: 56,
          marginRight: 24,
          x: { label: 'dias do ajuizamento à baixa →', grid: true, tickFormat: numeroBR, nice: true, zero: true },
          y: { label: null, domain: comMediana.map((d) => d.tribunal), tickFormat: siglaLegivel, padding: 0.45 },
          color: cor,
          marks: [
            Plot.barX(comMediana, {
              y: 'tribunal',
              x1: 'p25_dias_baixa',
              x2: 'p75_dias_baixa',
              fill: 'tribunal',
              fillOpacity: 0.28,
              rx: 4,
            }),
            Plot.tickX(comMediana, { y: 'tribunal', x: 'mediana_dias_baixa', stroke: 'tribunal', strokeWidth: 3 }),
            Plot.text(comMediana, {
              y: 'tribunal',
              x: 'mediana_dias_baixa',
              text: (d: Duracao) => formatarNumero(d.mediana_dias_baixa),
              dy: -17,
              fill: paleta.tinta,
              fontWeight: 600,
            }),
            Plot.tip(
              comMediana,
              Plot.pointerY({ y: 'tribunal', x: 'mediana_dias_baixa', title: dicaDuracao, anchor: 'bottom' }),
            ),
          ],
        }),
      )
    },
    [comMediana, paleta, cor],
  )

  const construirAno = useCallback(
    (largura: number) => {
      const linhas = porAno.filter((d) => d.mediana_dias_baixa != null)
      if (linhas.length === 0) return null
      return Plot.plot(
        base(paleta, largura, {
          height: 300,
          marginRight: 16,
          x: { label: 'ano de ajuizamento', tickFormat: anoBR, ticks: largura < 520 ? 5 : undefined },
          y: { label: '↑ mediana (dias)', grid: true, tickFormat: numeroBR, zero: true },
          color: cor,
          marks: [
            anoIncompleto != null && anoIncompleto >= filtros.anoDe && anoIncompleto <= filtros.anoAte
              ? Plot.rectX([anoIncompleto], {
                  x1: (a: number) => a - 0.5,
                  x2: (a: number) => a + 0.5,
                  fill: paleta.grade,
                  fillOpacity: 0.6,
                })
              : null,
            Plot.lineY(linhas, { x: 'ano_ajuizamento', y: 'mediana_dias_baixa', stroke: 'tribunal', strokeWidth: 2 }),
            Plot.dot(linhas, {
              x: 'ano_ajuizamento',
              y: 'mediana_dias_baixa',
              fill: 'tribunal',
              r: 3.5,
              stroke: paleta.superficie,
              strokeWidth: 1.5,
            }),
            Plot.tip(linhas, Plot.pointer({ x: 'ano_ajuizamento', y: 'mediana_dias_baixa', title: dicaDuracao })),
          ],
        }),
      )
    },
    [porAno, paleta, cor, anoIncompleto, filtros.anoDe, filtros.anoAte],
  )

  const construirClasse = useCallback(
    (largura: number) => {
      if (porClasse.length === 0) return null
      const estreito = largura < 560
      const nome = (d: Duracao) => d.classe_nome ?? `Classe ${d.classe_codigo}`
      // Ordem: da classe com maior mediana (entre os tribunais) para a menor.
      const maxPorClasse = new Map<string, number>()
      for (const d of porClasse) maxPorClasse.set(nome(d), Math.max(maxPorClasse.get(nome(d)) ?? 0, d.mediana_dias_baixa ?? 0))
      const dominio = [...maxPorClasse.entries()].sort((a, b) => b[1] - a[1]).map(([n]) => n)
      return Plot.plot(
        base(paleta, largura, {
          height: 40 + dominio.length * 30,
          marginLeft: estreito ? 150 : 250,
          marginRight: 16,
          x: { label: 'mediana (dias) →', grid: true, tickFormat: numeroBR, zero: true, axis: 'top' },
          y: { label: null, domain: dominio, tickFormat: (n: string) => encurtar(n, estreito ? 22 : 38) },
          color: cor,
          marks: [
            Plot.ruleY(dominio, { stroke: paleta.grade, strokeWidth: 1 }),
            Plot.dot(porClasse, {
              y: nome,
              x: 'mediana_dias_baixa',
              fill: 'tribunal',
              r: 5,
              stroke: paleta.superficie,
              strokeWidth: 2,
            }),
            Plot.tip(porClasse, Plot.pointer({ y: nome, x: 'mediana_dias_baixa', title: dicaDuracao })),
          ],
        }),
      )
    },
    [porClasse, paleta, cor],
  )

  return (
    <Secao
      id="duracao"
      numero={1}
      titulo="Quanto tempo leva um processo"
      pergunta="Do ajuizamento à baixa definitiva, nos processos que já terminaram."
    >
      <div className="destaques">
        {filtros.tribunais.map((t) => {
          const d = resumo.find((r) => r.tribunal === t)
          return (
            <div key={t} className="destaque" style={{ borderColor: paleta.tribunal(t) }}>
              <p className="destaque-tribunal">{siglaLegivel(t)}</p>
              {d && d.mediana_dias_baixa != null ? (
                <>
                  <p className="destaque-numero">{diasPorExtenso(d.mediana_dias_baixa).replace(/^cerca de /, '')}</p>
                  <p className="destaque-legenda">
                    mediana de {formatarDias(d.mediana_dias_baixa)} até a baixa
                    <br />
                    {formatarPercentual(d.taxa_baixa)} dos {formatarNumero(d.n_processos)} processos da amostra já foram baixados
                  </p>
                </>
              ) : (
                <>
                  <p className="destaque-numero destaque-sem-dado">sem dado</p>
                  <p className="destaque-legenda">
                    {d ? 'nenhum processo baixado neste recorte' : 'esta classe não está entre as exportadas deste tribunal'}
                  </p>
                </>
              )}
            </div>
          )
        })}
      </div>
      <p className="nota nota-topo">
        Todos os anos de ajuizamento da amostra entram nestes números
        {avisoFiltros(filtros, ['ano'], anosTodos) ? '; o filtro de anos vale para as séries por ano, abaixo.' : '.'}
      </p>
      <p className="lide">{fraseDuracao(resumo)}</p>

      <div className="grade-blocos">
        <Bloco
          titulo={`Duração até a baixa, por tribunal${recorteTexto ? ` · ${recorteTexto}` : ''}`}
          texto="O traço marca a mediana; a faixa vai do 1º ao 3º quartil, onde está a metade central dos processos baixados."
          nota={
            <>
              Só entram processos com baixa definitiva (TPU 22) ou arquivamento definitivo (TPU 246). Os pendentes não
              têm duração final e aparecem na tabela pela idade. {avisoFiltros(filtros, ['ano'], anosTodos)}
            </>
          }
        >
          <Legenda tribunais={comMediana.map((d) => d.tribunal)} paleta={paleta} />
          <Grafico construir={construirIntervalo} rotulo="Duração mediana e quartis por tribunal" alturaMinima={140} />
          <TabelaDados
            linhas={resumo}
            chave={(d) => d.tribunal}
            colunas={[
              { titulo: 'Tribunal', valor: (d) => siglaLegivel(d.tribunal) },
              { titulo: 'Processos', valor: (d) => formatarNumero(d.n_processos), numerica: true },
              { titulo: 'Baixados', valor: (d) => formatarNumero(d.n_baixados), numerica: true },
              { titulo: '1º quartil', valor: (d) => formatarNumero(d.p25_dias_baixa), numerica: true },
              { titulo: 'Mediana (dias)', valor: (d) => formatarNumero(d.mediana_dias_baixa), numerica: true },
              { titulo: '3º quartil', valor: (d) => formatarNumero(d.p75_dias_baixa), numerica: true },
              { titulo: 'Idade mediana dos pendentes', valor: (d) => formatarNumero(d.mediana_idade_pendentes), numerica: true },
            ]}
          />
        </Bloco>

        <Bloco
          titulo={`Mediana da duração por ano de ajuizamento${filtros.grau ? ` · ${nomeGrau(filtros.grau)}` : ''}`}
          texto="Cada ponto reúne os processos que entraram naquele ano e já foram baixados."
          nota={
            <>
              Atenção: nos anos recentes só os processos rápidos já terminaram, então a mediana cai por construção
              (censura à direita); compare a taxa de baixa na tabela antes de concluir que a justiça ficou mais rápida.
              {anoIncompleto != null && ` A faixa cinza marca ${anoIncompleto}, ano ainda em curso.`}
              {avisoFiltros(filtros, ['classe']) && ` ${avisoFiltros(filtros, ['classe'])}`}
            </>
          }
        >
          <Legenda tribunais={filtros.tribunais} paleta={paleta} />
          <Grafico construir={construirAno} rotulo="Mediana da duração por ano de ajuizamento e tribunal" alturaMinima={300} />
          <TabelaDados
            linhas={porAno}
            chave={(d) => `${d.tribunal}-${d.ano_ajuizamento}`}
            colunas={[
              { titulo: 'Tribunal', valor: (d) => siglaLegivel(d.tribunal) },
              { titulo: 'Ano', valor: (d) => d.ano_ajuizamento },
              { titulo: 'Processos', valor: (d) => formatarNumero(d.n_processos), numerica: true },
              { titulo: 'Taxa de baixa', valor: (d) => formatarPercentual(d.taxa_baixa), numerica: true },
              { titulo: 'Mediana (dias)', valor: (d) => formatarNumero(d.mediana_dias_baixa), numerica: true },
            ]}
          />
        </Bloco>
      </div>

      <Bloco
        titulo={`Mediana da duração por classe processual${filtros.grau ? ` · ${nomeGrau(filtros.grau)}` : ''}`}
        texto="As classes mais frequentes na amostra, somando os tribunais escolhidos, da mais lenta para a mais rápida."
        nota={
          <>
            Classes fora das 15 mais frequentes de cada tribunal não entram na exportação.{' '}
            {avisoFiltros(filtros, ['classe', 'ano'], anosTodos)}
          </>
        }
      >
        <Legenda tribunais={filtros.tribunais} paleta={paleta} />
        <Grafico construir={construirClasse} rotulo="Mediana da duração por classe e tribunal" alturaMinima={320} />
        <TabelaDados
          linhas={porClasse}
          chave={(d) => `${d.tribunal}-${d.classe_codigo}`}
          colunas={[
            { titulo: 'Classe', valor: (d) => d.classe_nome ?? d.classe_codigo },
            { titulo: 'Tribunal', valor: (d) => siglaLegivel(d.tribunal) },
            { titulo: 'Baixados', valor: (d) => formatarNumero(d.n_baixados), numerica: true },
            { titulo: 'Mediana (dias)', valor: (d) => formatarNumero(d.mediana_dias_baixa), numerica: true },
          ]}
        />
      </Bloco>
    </Secao>
  )
}
