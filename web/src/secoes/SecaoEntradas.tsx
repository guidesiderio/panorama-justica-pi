import * as Plot from '@observablehq/plot'
import { useCallback, useMemo, useState } from 'react'
import { Grafico } from '../componentes/Grafico'
import { Legenda } from '../componentes/Legenda'
import { Bloco, Secao } from '../componentes/Secao'
import { TabelaDados } from '../componentes/Tabela'
import { entradasPorAno, rankingPorAno, type CelulaRanking, type PontoAno } from '../lib/dados'
import { formatarNumero, nomeGrau, siglaLegivel } from '../lib/formato'
import { anoBR, base, corTribunais, encurtar, numeroBR } from '../lib/plot'
import type { Paleta } from '../lib/tema'
import { avisoFiltros, fraseEntradas } from '../lib/textos'
import type { Dados, Filtros, Sigla } from '../lib/tipos'

interface Props {
  dados: Dados
  filtros: Filtros
  paleta: Paleta
  anoIncompleto: number | null
}

type Dimensao = 'classes' | 'assuntos'

export function SecaoEntradas({ dados, filtros, paleta, anoIncompleto }: Props) {
  const pontos = useMemo(() => entradasPorAno(dados.entradas, filtros), [dados.entradas, filtros])
  const cor = useMemo(() => corTribunais(paleta, filtros.tribunais), [paleta, filtros.tribunais])
  const [dimensao, setDimensao] = useState<Dimensao>('classes')
  const [tribunalEscolhido, setTribunal] = useState<Sigla>(filtros.tribunais[0])
  const tribunal = filtros.tribunais.includes(tribunalEscolhido) ? tribunalEscolhido : filtros.tribunais[0]

  const ranking = useMemo(
    () =>
      rankingPorAno(
        dimensao === 'classes' ? dados.classesAno : dados.assuntosAno,
        tribunal,
        filtros.anoDe,
        filtros.anoAte,
      ),
    [dados.classesAno, dados.assuntosAno, dimensao, tribunal, filtros.anoDe, filtros.anoAte],
  )

  const construirEntradas = useCallback(
    (largura: number) => {
      if (pontos.length === 0) return null
      const completos = pontos.filter((p) => anoIncompleto == null || p.ano < anoIncompleto)
      const parciais = anoIncompleto == null ? [] : pontos.filter((p) => p.ano >= anoIncompleto - 1)
      const dica = (p: PontoAno) =>
        `${siglaLegivel(p.tribunal)} · ${p.ano}${p.ano === anoIncompleto ? ' (parcial)' : ''}\n${formatarNumero(p.n_processos)} processos na amostra`
      return Plot.plot(
        base(paleta, largura, {
          height: 300,
          marginRight: 16,
          x: { label: 'ano de ajuizamento', tickFormat: anoBR, ticks: largura < 520 ? 5 : undefined },
          y: { label: '↑ processos na amostra', grid: true, tickFormat: numeroBR, zero: true },
          color: cor,
          marks: [
            Plot.lineY(completos, { x: 'ano', y: 'n_processos', stroke: 'tribunal', strokeWidth: 2 }),
            Plot.lineY(parciais, {
              x: 'ano',
              y: 'n_processos',
              stroke: 'tribunal',
              strokeWidth: 2,
              strokeDasharray: '4 4',
            }),
            Plot.dot(pontos, { x: 'ano', y: 'n_processos', fill: 'tribunal', r: 3.5, stroke: paleta.superficie, strokeWidth: 1.5 }),
            Plot.tip(pontos, Plot.pointer({ x: 'ano', y: 'n_processos', title: dica })),
          ],
        }),
      )
    },
    [pontos, paleta, cor, anoIncompleto],
  )

  const construirRanking = useCallback(
    (largura: number) => {
      if (ranking.length === 0) return null
      const estreito = largura < 440
      const nomes = [...new Map(ranking.map((c) => [c.codigo, c.nome])).values()]
      const nAnos = new Set(ranking.map((c) => c.ano)).size
      const margemEsquerda = estreito ? 150 : 230
      // Em bandas estreitas, "2015" vira "’15" para os rótulos não se sobreporem.
      const anoCurto = (largura - margemEsquerda) / Math.max(nAnos, 1) < 34
      const formatoAno = (a: number) => (anoCurto ? `’${String(a).slice(2)}` : String(a))
      const rotulos = new Map(ranking.map((c) => [c.nome, `${c.posicao}. ${encurtar(c.nome, estreito ? 20 : 32)}`]))
      const dica = (c: CelulaRanking) =>
        `${c.nome}\n${c.ano}${c.ano === anoIncompleto ? ' (parcial)' : ''}: ${formatarNumero(c.n_processos)} processos\nNo período: ${formatarNumero(c.total)}`
      return Plot.plot(
        base(paleta, largura, {
          height: 36 + nomes.length * 30,
          marginLeft: margemEsquerda,
          marginRight: 4,
          padding: 0.06,
          x: { label: null, tickFormat: formatoAno, axis: 'top', type: 'band' },
          y: { label: null, domain: nomes, tickFormat: (n: string) => rotulos.get(n) ?? n },
          color: { type: 'linear', range: paleta.rampa(tribunal), zero: true },
          marks: [
            Plot.cell(ranking, { x: 'ano', y: 'nome', fill: 'n_processos', rx: 3 }),
            Plot.tip(ranking, Plot.pointer({ x: 'ano', y: 'nome', title: dica })),
          ],
        }),
      )
    },
    [ranking, paleta, tribunal, anoIncompleto],
  )

  const fraseTendencia = fraseEntradas(pontos, anoIncompleto)

  return (
    <Secao
      id="entradas"
      numero={2}
      titulo="O que entra na Justiça"
      pergunta="Como os processos da amostra se dividem por ano de ajuizamento, classe e assunto."
    >
      {fraseTendencia && <p className="lide">{fraseTendencia}</p>}
      <div className="grade-blocos">
        <Bloco
          titulo={`Processos da amostra por ano de ajuizamento${filtros.grau ? ` · ${nomeGrau(filtros.grau)}` : ''}`}
          texto="Contagem dos processos da amostra, pelo ano em que entraram."
          nota={
            <>
              Com dados reais, a atualização mensal sorteia até 50.000 processos por tribunal, ajuizados desde
              01/01/2015. Como o limite é igual para todos, os volumes não se comparam entre tribunais. A curva mostra
              como a amostra se divide entre os anos, não o total de processos que entraram.{' '}
              {dados.meta.dados_sinteticos && 'Os números desta edição são sintéticos e não vieram desse sorteio. '}
              {avisoFiltros(filtros, ['classe'])}
              {anoIncompleto != null && ` O trecho tracejado chega a ${anoIncompleto}, ano ainda incompleto.`}
            </>
          }
        >
          <Legenda
            tribunais={filtros.tribunais}
            paleta={paleta}
            tracejado={anoIncompleto != null ? `${anoIncompleto} (parcial)` : undefined}
          />
          <Grafico construir={construirEntradas} rotulo="Processos da amostra por ano de ajuizamento e tribunal" alturaMinima={300} />
          <TabelaDados
            linhas={pontos}
            chave={(p) => `${p.tribunal}-${p.ano}`}
            colunas={[
              { titulo: 'Tribunal', valor: (p) => siglaLegivel(p.tribunal) },
              { titulo: 'Ano', valor: (p) => p.ano },
              { titulo: 'Processos', valor: (p) => formatarNumero(p.n_processos), numerica: true },
            ]}
          />
        </Bloco>

        <Bloco
          titulo={`As 10 ${dimensao} mais frequentes · ${siglaLegivel(tribunal)}, ${filtros.anoDe}–${filtros.anoAte}`}
          texto="Quanto mais escura a célula, mais processos daquela linha na amostra do ano."
          nota={
            <>
              Classes e assuntos seguem as Tabelas Processuais Unificadas (TPU) do CNJ; um processo pode ter mais de um
              assunto. {avisoFiltros(filtros, ['grau', 'classe'])}
            </>
          }
        >
          <div className="seletores">
            <div className="segmentado" role="group" aria-label="Dimensão">
              {(['classes', 'assuntos'] as const).map((d) => (
                <button key={d} type="button" aria-pressed={dimensao === d} onClick={() => setDimensao(d)}>
                  {d === 'classes' ? 'Classes' : 'Assuntos'}
                </button>
              ))}
            </div>
            {filtros.tribunais.length > 1 && (
              <div className="segmentado" role="group" aria-label="Tribunal do ranking">
                {filtros.tribunais.map((t) => (
                  <button key={t} type="button" aria-pressed={tribunal === t} onClick={() => setTribunal(t)}>
                    {siglaLegivel(t)}
                  </button>
                ))}
              </div>
            )}
          </div>
          <Grafico
            construir={construirRanking}
            rotulo={`Mapa de calor das ${dimensao} mais frequentes por ano no ${siglaLegivel(tribunal)}`}
            alturaMinima={330}
          />
          <TabelaDados
            linhas={ranking.filter((c, i, arr) => arr.findIndex((x) => x.codigo === c.codigo) === i)}
            chave={(c) => String(c.codigo)}
            colunas={[
              { titulo: 'Posição', valor: (c) => c.posicao, numerica: true },
              { titulo: dimensao === 'classes' ? 'Classe' : 'Assunto', valor: (c) => c.nome },
              { titulo: 'Código TPU', valor: (c) => c.codigo, numerica: true },
              { titulo: 'Processos no período', valor: (c) => formatarNumero(c.total), numerica: true },
            ]}
          />
        </Bloco>
      </div>
    </Secao>
  )
}
