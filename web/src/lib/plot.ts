// Opções comuns dos gráficos do Observable Plot, ligadas ao tema.

import type { PlotOptions } from '@observablehq/plot'
import { formatarNumero } from './formato'
import type { Paleta } from './tema'
import type { Sigla } from './tipos'

export function base(paleta: Paleta, largura: number, extra: PlotOptions = {}): PlotOptions {
  return {
    width: largura,
    style: {
      fontFamily: "'IBM Plex Sans', system-ui, sans-serif",
      fontSize: '12px',
      color: paleta.tintaSecundaria,
      background: 'transparent',
      overflow: 'visible',
    },
    ...extra,
  }
}

/** Escala de cor fixa por tribunal: a cor segue a entidade, não a posição. */
export function corTribunais(paleta: Paleta, tribunais: Sigla[]) {
  return { domain: tribunais, range: tribunais.map((t) => paleta.tribunal(t)) }
}

export const numeroBR = (v: number) => formatarNumero(v)
export const anoBR = (v: number) => String(v)

/** Corta rótulos longos de eixo, mantendo o texto inteiro no tooltip e na tabela. */
export function encurtar(texto: string, max: number): string {
  return texto.length <= max ? texto : `${texto.slice(0, max - 1).trimEnd()}…`
}
