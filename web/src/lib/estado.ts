// Estado do painel: filtros iniciais e leitura/escrita na URL (#/?t=TJPI&g=G1...),
// para que um recorte possa ser compartilhado por link.

import { anosDisponiveis, ordenarTribunais } from './dados'
import type { Dados, Filtros, Meta } from './tipos'

export type Pagina = 'painel' | 'sobre'

export function filtrosIniciais(dados: Dados): Filtros {
  const anos = anosDisponiveis(dados.entradas)
  const inicio = anos[0] ?? dados.meta.ano_inicial
  return {
    tribunais: ordenarTribunais(dados.meta.tribunais.map((t) => t.sigla)),
    grau: null,
    classe: null,
    anoDe: inicio,
    anoAte: anos[anos.length - 1] ?? inicio,
  }
}

/**
 * Ano ainda em curso na data em que os dados foram gerados (contagem parcial).
 * Devolve null se a geração foi no último dia do ano.
 */
export function anoIncompleto(meta: Pick<Meta, 'gerado_em'>): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(meta.gerado_em)
  if (!m) return null
  const [ano, mes, dia] = [Number(m[1]), Number(m[2]), Number(m[3])]
  return mes === 12 && dia === 31 ? null : ano
}

export interface Rota {
  pagina: Pagina
  filtros: Partial<Filtros>
}

export interface Validos {
  tribunais: string[]
  anos: number[]
  graus?: string[]
  classes?: number[]
}

/** Lê "#/sobre" ou "#/?t=...". Valores inválidos ou fora de `validos` são ignorados. */
export function lerHash(hash: string, validos?: Validos): Rota {
  const semCerquilha = hash.replace(/^#/, '')
  const [caminho, consulta = ''] = semCerquilha.split('?')
  const pagina: Pagina = caminho.replace(/^\/+/, '') === 'sobre' ? 'sobre' : 'painel'
  const p = new URLSearchParams(consulta)
  const filtros: Partial<Filtros> = {}

  const t = p.get('t')
  if (t) {
    const lista = t.split(',').filter((s) => /^[A-Z0-9]+$/.test(s) && (!validos || validos.tribunais.includes(s)))
    if (lista.length > 0) filtros.tribunais = ordenarTribunais(lista)
  }
  const g = p.get('g')
  if (g && /^[A-Z0-9]+$/.test(g) && (!validos?.graus || validos.graus.includes(g))) filtros.grau = g
  const c = Number(p.get('c'))
  if (p.has('c') && Number.isInteger(c) && c > 0 && (!validos?.classes || validos.classes.includes(c))) {
    filtros.classe = c
  }

  const ano = (chave: string) => {
    const v = Number(p.get(chave))
    if (!p.has(chave) || !Number.isInteger(v)) return undefined
    if (validos && validos.anos.length > 0) {
      return Math.min(Math.max(v, validos.anos[0]), validos.anos[validos.anos.length - 1])
    }
    return v
  }
  const de = ano('de')
  const ate = ano('ate')
  if (de != null) filtros.anoDe = de
  if (ate != null) filtros.anoAte = ate
  if (filtros.anoDe != null && filtros.anoAte != null && filtros.anoDe > filtros.anoAte) {
    ;[filtros.anoDe, filtros.anoAte] = [filtros.anoAte, filtros.anoDe]
  }
  return { pagina, filtros }
}

/**
 * Escreve só o que difere dos filtros iniciais, para o link ficar curto. A página "sobre" também
 * leva os filtros, para que voltar ao painel pelo menu não perca o recorte.
 */
export function escreverHash(pagina: Pagina, filtros: Filtros, iniciais: Filtros): string {
  const caminho = pagina === 'sobre' ? '#/sobre' : '#/'
  const p = new URLSearchParams()
  const mesmaLista = (a: string[], b: string[]) => a.length === b.length && a.every((x, i) => x === b[i])
  if (!mesmaLista(ordenarTribunais(filtros.tribunais), iniciais.tribunais)) p.set('t', filtros.tribunais.join(','))
  if (filtros.grau != null) p.set('g', filtros.grau)
  if (filtros.classe != null) p.set('c', String(filtros.classe))
  if (filtros.anoDe !== iniciais.anoDe) p.set('de', String(filtros.anoDe))
  if (filtros.anoAte !== iniciais.anoAte) p.set('ate', String(filtros.anoAte))
  const consulta = p.toString().replace(/%2C/g, ',')
  return consulta ? `${caminho}?${consulta}` : caminho
}

/** Tira a classe escolhida se ela não existir no novo recorte (outro grau ou outros tribunais). */
export function normalizarFiltros(filtros: Filtros, classesValidas: number[]): Filtros {
  return filtros.classe != null && !classesValidas.includes(filtros.classe) ? { ...filtros, classe: null } : filtros
}
