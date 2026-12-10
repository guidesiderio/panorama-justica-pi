import { describe, expect, it } from 'vitest'
import {
  diasPorExtenso,
  formatarData,
  formatarDias,
  formatarNumero,
  formatarPercentual,
  nomeGrau,
  siglaLegivel,
} from './formato'

describe('formato', () => {
  it('formata números e porcentagens em pt-BR', () => {
    expect(formatarNumero(20000)).toBe('20.000')
    expect(formatarNumero(null)).toBe('—')
    expect(formatarPercentual(0.6099)).toBe('61%')
    expect(formatarPercentual(0.6099, 1)).toBe('61%')
    expect(formatarPercentual(0.6149, 1)).toBe('61,5%')
    expect(formatarPercentual(undefined)).toBe('—')
  })

  it('formata dias no singular e no plural', () => {
    expect(formatarDias(1)).toBe('1 dia')
    expect(formatarDias(1460.4)).toBe('1.460 dias')
  })

  it('traduz dias em anos e meses', () => {
    expect(diasPorExtenso(417)).toBe('cerca de 1 ano e 2 meses')
    expect(diasPorExtenso(365)).toBe('cerca de 1 ano')
    expect(diasPorExtenso(60)).toBe('cerca de 2 meses')
    expect(diasPorExtenso(31)).toBe('cerca de 1 mês')
    expect(diasPorExtenso(10)).toBe('menos de 1 mês')
    expect(diasPorExtenso(null)).toBe('—')
  })

  it('dá nomes legíveis a graus, siglas e datas', () => {
    expect(nomeGrau('G1')).toBe('1º grau')
    expect(nomeGrau(null)).toBe('Todos os graus')
    expect(nomeGrau('XYZ')).toBe('XYZ')
    expect(siglaLegivel('TJPI')).toBe('TJ-PI')
    expect(siglaLegivel('STJ')).toBe('STJ')
    expect(formatarData('2026-12-09T23:00:00')).toBe('09/12/2026')
    expect(formatarData(null)).toBe('—')
  })
})
