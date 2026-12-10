import { describe, expect, it } from 'vitest'
import { anoIncompleto, escreverHash, filtrosIniciais, lerHash } from './estado'
import type { Dados, Filtros } from './tipos'

const iniciais: Filtros = { tribunais: ['TJPI', 'TJMA', 'TJCE'], grau: null, classe: null, anoDe: 2015, anoAte: 2026 }
const validos = { tribunais: ['TJPI', 'TJMA', 'TJCE'], anos: [2015, 2016, 2020, 2026] }

describe('filtrosIniciais', () => {
  it('seleciona todos os tribunais na ordem fixa e o intervalo inteiro de anos', () => {
    const dados = {
      meta: { ano_inicial: 2015, tribunais: [{ sigla: 'TJCE' }, { sigla: 'TJPI' }, { sigla: 'TJMA' }] },
      entradas: [
        { tribunal: 'TJPI', ano: 2018, grau: 'G1', n_processos: 1 },
        { tribunal: 'TJMA', ano: 2016, grau: 'G1', n_processos: 1 },
      ],
    } as unknown as Dados
    expect(filtrosIniciais(dados)).toEqual({ ...iniciais, anoDe: 2016, anoAte: 2018 })
  })
})

describe('anoIncompleto', () => {
  it('é o ano da geração, salvo no último dia do ano', () => {
    expect(anoIncompleto({ gerado_em: '2026-12-10T00:13:46+00:00' })).toBe(2026)
    expect(anoIncompleto({ gerado_em: '2025-12-31T10:00:00' })).toBeNull()
    expect(anoIncompleto({ gerado_em: 'lixo' })).toBeNull()
  })
})

describe('hash da URL', () => {
  it('filtros iniciais geram um link curto e voltam iguais', () => {
    expect(escreverHash('painel', iniciais, iniciais)).toBe('#/')
    expect(lerHash('#/', validos)).toEqual({ pagina: 'painel', filtros: {} })
  })

  it('ida e volta com todos os filtros', () => {
    const f: Filtros = { tribunais: ['TJPI', 'TJCE'], grau: 'G1', classe: 7, anoDe: 2016, anoAte: 2020 }
    const hash = escreverHash('painel', f, iniciais)
    expect(hash).toBe('#/?t=TJPI,TJCE&g=G1&c=7&de=2016&ate=2020')
    expect(lerHash(hash, validos).filtros).toEqual(f)
  })

  it('reconhece a página sobre', () => {
    expect(escreverHash('sobre', iniciais, iniciais)).toBe('#/sobre')
    expect(lerHash('#/sobre').pagina).toBe('sobre')
    expect(lerHash('').pagina).toBe('painel')
  })

  it('ignora valores inválidos, limita anos ao disponível e corrige intervalo invertido', () => {
    const r = lerHash('#/?t=TJXX,<script>,TJMA&g=g1&c=-3&de=2030&ate=1990', validos)
    expect(r.filtros).toEqual({ tribunais: ['TJMA'], anoDe: 2015, anoAte: 2026 })
  })
})
