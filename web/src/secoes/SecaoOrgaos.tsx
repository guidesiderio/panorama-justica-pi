import * as Plot from '@observablehq/plot'
import { useCallback, useMemo, useState } from 'react'
import { Grafico } from '../componentes/Grafico'
import { Legenda } from '../componentes/Legenda'
import { Bloco, Secao } from '../componentes/Secao'
import { orgaosOrdenados, type OrdemOrgao } from '../lib/dados'
import { formatarDias, formatarNumero, formatarPercentual, siglaLegivel } from '../lib/formato'
import { base, corTribunais, numeroBR } from '../lib/plot'
import type { Paleta } from '../lib/tema'
import type { Dados, Filtros, Orgao } from '../lib/tipos'

interface Props {
  dados: Dados
  filtros: Filtros
  paleta: Paleta
}

const COLUNAS: { chave: OrdemOrgao; titulo: string; padraoCrescente: boolean }[] = [
  { chave: 'nome', titulo: 'Órgão julgador', padraoCrescente: true },
  { chave: 'n_processos', titulo: 'Processos', padraoCrescente: false },
  { chave: 'taxa_baixa', titulo: 'Baixados', padraoCrescente: false },
  { chave: 'mediana_dias_baixa', titulo: 'Mediana até a baixa', padraoCrescente: true },
]

const LIMITE_INICIAL = 15

function dicaOrgao(o: Orgao): string {
  return [
    `${o.nome ?? `Órgão ${o.codigo}`} (${siglaLegivel(o.tribunal)})`,
    `${formatarNumero(o.n_processos)} processos, ${formatarPercentual(o.taxa_baixa)} baixados`,
    `Mediana até a baixa: ${formatarDias(o.mediana_dias_baixa)}`,
    `Idade mediana dos pendentes: ${formatarDias(o.mediana_idade_pendentes)}`,
  ].join('\n')
}

export function SecaoOrgaos({ dados, filtros, paleta }: Props) {
  const [ordem, setOrdem] = useState<OrdemOrgao>('n_processos')
  const [crescente, setCrescente] = useState(false)
  const [todos, setTodos] = useState(false)
  const cor = useMemo(() => corTribunais(paleta, filtros.tribunais), [paleta, filtros.tribunais])

  const lista = useMemo(
    () => orgaosOrdenados(dados.orgaos, filtros.tribunais, ordem, crescente),
    [dados.orgaos, filtros.tribunais, ordem, crescente],
  )
  const visiveis = todos ? lista : lista.slice(0, LIMITE_INICIAL)
  const maxProcessos = Math.max(1, ...lista.map((o) => o.n_processos))
  const maxMediana = Math.max(1, ...lista.map((o) => o.mediana_dias_baixa ?? 0))

  const ordenarPor = (chave: OrdemOrgao) => {
    if (chave === ordem) setCrescente(!crescente)
    else {
      setOrdem(chave)
      setCrescente(COLUNAS.find((c) => c.chave === chave)!.padraoCrescente)
    }
  }

  const construirDispersao = useCallback(
    (largura: number) => {
      const pontos = lista.filter((o) => o.mediana_dias_baixa != null)
      if (pontos.length === 0) return null
      return Plot.plot(
        base(paleta, largura, {
          height: 340,
          marginRight: 16,
          x: { label: 'processos na amostra →', type: 'log', grid: true, tickFormat: numeroBR, ticks: 5 },
          y: { label: '↑ mediana até a baixa (dias)', grid: true, tickFormat: numeroBR, zero: true },
          color: cor,
          marks: [
            Plot.dot(pontos, {
              x: 'n_processos',
              y: 'mediana_dias_baixa',
              fill: 'tribunal',
              fillOpacity: 0.85,
              r: 5.5,
              stroke: paleta.superficie,
              strokeWidth: 1.5,
            }),
            Plot.tip(pontos, Plot.pointer({ x: 'n_processos', y: 'mediana_dias_baixa', title: dicaOrgao })),
          ],
        }),
      )
    },
    [lista, paleta, cor],
  )

  return (
    <Secao
      id="orgaos"
      numero={3}
      titulo="Onde os processos se concentram"
      pergunta="Quais varas e órgãos julgadores têm mais processos na amostra de cada tribunal e quais terminam mais rápido."
    >
      <div className="grade-blocos grade-orgaos">
        <Bloco
          titulo="Processos na amostra e velocidade de cada órgão julgador"
          texto="Cada ponto é um órgão: à direita os que têm mais processos na amostra, no alto os mais lentos até a baixa."
          nota="Entram órgãos com ao menos 30 processos na amostra (até 60 por tribunal). Escala horizontal logarítmica. Os filtros de grau, classe e ano não se aplicam a esta seção."
        >
          <Legenda tribunais={filtros.tribunais} paleta={paleta} />
          <Grafico construir={construirDispersao} rotulo="Dispersão de órgãos julgadores por processos na amostra e mediana de duração" alturaMinima={340} />
        </Bloco>

        <Bloco
          titulo={`Ranking de órgãos julgadores (${formatarNumero(lista.length)})`}
          texto="Compare o número de processos só entre órgãos do mesmo tribunal."
        >
          <div className="tabela-rolagem">
            <table className="ranking">
              <thead>
                <tr>
                  {COLUNAS.map((c) => (
                    <th
                      key={c.chave}
                      scope="col"
                      className={c.chave === 'nome' ? undefined : 'num'}
                      aria-sort={ordem === c.chave ? (crescente ? 'ascending' : 'descending') : 'none'}
                    >
                      <button type="button" onClick={() => ordenarPor(c.chave)}>
                        {c.titulo}
                        <span className="seta" aria-hidden="true">
                          {ordem === c.chave ? (crescente ? '↑' : '↓') : '↕'}
                        </span>
                      </button>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {visiveis.map((o) => (
                  <tr key={`${o.tribunal}-${o.codigo}`}>
                    <td>
                      <span className="orgao-nome">{o.nome ?? `Órgão ${o.codigo}`}</span>
                      <span className="orgao-tribunal">
                        <span className="amostra" style={{ background: paleta.tribunal(o.tribunal) }} aria-hidden="true" />
                        {siglaLegivel(o.tribunal)}
                      </span>
                    </td>
                    <td className="num">
                      <span className="barra-celula">
                        {formatarNumero(o.n_processos)}
                        <span
                          className="barra"
                          style={{ width: `${(o.n_processos / maxProcessos) * 100}%`, background: paleta.tribunal(o.tribunal) }}
                          aria-hidden="true"
                        />
                      </span>
                    </td>
                    <td className="num">{formatarPercentual(o.taxa_baixa)}</td>
                    <td className="num">
                      <span className="barra-celula">
                        {formatarDias(o.mediana_dias_baixa)}
                        <span
                          className="barra"
                          style={{
                            width: `${((o.mediana_dias_baixa ?? 0) / maxMediana) * 100}%`,
                            background: paleta.tribunal(o.tribunal),
                          }}
                          aria-hidden="true"
                        />
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {lista.length > LIMITE_INICIAL && (
            <button type="button" className="botao-texto" onClick={() => setTodos(!todos)}>
              {todos ? `Mostrar só os ${LIMITE_INICIAL} primeiros` : `Mostrar todos os ${lista.length}`}
            </button>
          )}
        </Bloco>
      </div>
    </Secao>
  )
}
