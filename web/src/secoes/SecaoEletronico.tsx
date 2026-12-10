import * as Plot from '@observablehq/plot'
import { useCallback, useMemo } from 'react'
import { Grafico } from '../componentes/Grafico'
import { Legenda } from '../componentes/Legenda'
import { Bloco, Secao } from '../componentes/Secao'
import { TabelaDados } from '../componentes/Tabela'
import { participacaoEletronica, participacaoSistemas, type FatiaSistema, type ParticipacaoAno } from '../lib/dados'
import { formatarNumero, formatarPercentual, siglaLegivel } from '../lib/formato'
import { anoBR, base, corTribunais } from '../lib/plot'
import type { Paleta } from '../lib/tema'
import { avisoFiltros, fraseEletronico } from '../lib/textos'
import type { Dados, Filtros } from '../lib/tipos'

interface Props {
  dados: Dados
  filtros: Filtros
  paleta: Paleta
}

const pct = (v: number) => formatarPercentual(v)

export function SecaoEletronico({ dados, filtros, paleta }: Props) {
  const participacao = useMemo(() => participacaoEletronica(dados.formatoSistema, filtros), [dados.formatoSistema, filtros])
  const sistemas = useMemo(() => participacaoSistemas(dados.formatoSistema, filtros), [dados.formatoSistema, filtros])
  const cor = useMemo(() => corTribunais(paleta, filtros.tribunais), [paleta, filtros.tribunais])

  const construirParticipacao = useCallback(
    (largura: number) => {
      if (participacao.length === 0) return null
      const dica = (p: ParticipacaoAno) =>
        `${siglaLegivel(p.tribunal)} · ${p.ano}\n${formatarPercentual(p.participacao, 1)} eletrônicos\n(${formatarNumero(p.eletronicos)} de ${formatarNumero(p.total)})`
      return Plot.plot(
        base(paleta, largura, {
          height: 280,
          marginRight: 16,
          x: { label: 'ano de ajuizamento', tickFormat: anoBR, ticks: largura < 520 ? 5 : undefined },
          y: { label: '↑ processos eletrônicos', grid: true, domain: [0, 1], tickFormat: pct },
          color: cor,
          marks: [
            Plot.ruleY([0.9], { stroke: paleta.eixo, strokeDasharray: '3 3' }),
            Plot.lineY(participacao, { x: 'ano', y: 'participacao', stroke: 'tribunal', strokeWidth: 2 }),
            Plot.dot(participacao, { x: 'ano', y: 'participacao', fill: 'tribunal', r: 3.5, stroke: paleta.superficie, strokeWidth: 1.5 }),
            Plot.tip(participacao, Plot.pointer({ x: 'ano', y: 'participacao', title: dica })),
          ],
        }),
      )
    },
    [participacao, paleta, cor],
  )

  const construirSistemas = useCallback(
    (largura: number) => {
      if (sistemas.length === 0) return null
      const dica = (f: FatiaSistema) =>
        `${siglaLegivel(f.tribunal)} · ${f.sistema}\n${formatarPercentual(f.participacao, 1)} (${formatarNumero(f.n_processos)} processos)`
      // Um pequeno gráfico por tribunal (pequenos múltiplos), com o nome do tribunal em HTML acima.
      const caixa = document.createElement('div')
      caixa.className = 'multiplos'
      for (const tribunal of filtros.tribunais) {
        const fatias = sistemas.filter((f) => f.tribunal === tribunal)
        if (fatias.length === 0) continue
        const titulo = document.createElement('p')
        titulo.className = 'multiplo-titulo'
        titulo.textContent = siglaLegivel(tribunal)
        caixa.append(
          titulo,
          Plot.plot(
            base(paleta, largura, {
              height: 8 + fatias.length * 28,
              marginTop: 4,
              marginBottom: 4,
              marginLeft: 104,
              marginRight: 52,
              x: { axis: null, domain: [0, 1] },
              y: { label: null, domain: fatias.map((f) => f.sistema), tickSize: 0, padding: 0.3 },
              color: cor,
              marks: [
                Plot.barX(fatias, { y: 'sistema', x: 'participacao', fill: 'tribunal', rx: 3 }),
                Plot.text(fatias, {
                  y: 'sistema',
                  x: 'participacao',
                  text: (f: FatiaSistema) => formatarPercentual(f.participacao),
                  textAnchor: 'start',
                  dx: 6,
                  fill: paleta.tinta,
                }),
                Plot.tip(fatias, Plot.pointerY({ y: 'sistema', x: 'participacao', title: dica })),
              ],
            }),
          ),
        )
      }
      return caixa
    },
    [sistemas, paleta, cor, filtros.tribunais],
  )

  return (
    <Secao
      id="eletronico"
      numero={4}
      titulo="Do papel ao processo eletrônico"
      pergunta="Que parte dos processos nasce eletrônica e em qual sistema tramita."
    >
      <p className="lide">{fraseEletronico(participacao)}</p>
      <div className="grade-blocos">
        <Bloco
          titulo={`Participação de processos eletrônicos por ano, ${filtros.anoDe}–${filtros.anoAte}`}
          texto="Fração dos processos ajuizados no ano cujo formato é eletrônico. A linha tracejada marca 90%."
          nota={
            <>
              Só entram processos que informam o formato. O formato e o sistema são os do momento da coleta, não os do
              ajuizamento: um processo físico digitalizado depois aparece como eletrônico.{' '}
              {avisoFiltros(filtros, ['grau', 'classe'])}
            </>
          }
        >
          <Legenda tribunais={filtros.tribunais} paleta={paleta} />
          <Grafico construir={construirParticipacao} rotulo="Participação de processos eletrônicos por ano e tribunal" alturaMinima={280} />
          <TabelaDados
            linhas={participacao}
            chave={(p) => `${p.tribunal}-${p.ano}`}
            colunas={[
              { titulo: 'Tribunal', valor: (p) => siglaLegivel(p.tribunal) },
              { titulo: 'Ano', valor: (p) => p.ano },
              { titulo: 'Eletrônicos', valor: (p) => formatarNumero(p.eletronicos), numerica: true },
              { titulo: 'Com formato informado', valor: (p) => formatarNumero(p.total), numerica: true },
              { titulo: 'Participação', valor: (p) => formatarPercentual(p.participacao, 1), numerica: true },
            ]}
          />
        </Bloco>
        <Bloco
          titulo={`Sistema processual, ${filtros.anoDe}–${filtros.anoAte}`}
          texto="Parte dos processos de cada tribunal em cada sistema (PJe, SAJ, Themis etc.)."
          nota={avisoFiltros(filtros, ['grau', 'classe'])}
        >
          <Grafico construir={construirSistemas} rotulo="Participação de cada sistema processual por tribunal" alturaMinima={200} />
          <TabelaDados
            linhas={sistemas}
            chave={(f) => `${f.tribunal}-${f.sistema}`}
            colunas={[
              { titulo: 'Tribunal', valor: (f) => siglaLegivel(f.tribunal) },
              { titulo: 'Sistema', valor: (f) => f.sistema },
              { titulo: 'Processos', valor: (f) => formatarNumero(f.n_processos), numerica: true },
              { titulo: 'Participação', valor: (f) => formatarPercentual(f.participacao, 1), numerica: true },
            ]}
          />
        </Bloco>
      </div>
    </Secao>
  )
}
