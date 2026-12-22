import { describe, expect, it } from 'vitest'
import {
  avisoDadosDemonstracao,
  avisoFiltros,
  fraseDuracao,
  fraseEletronico,
  fraseEntradas,
  notaEdicaoDemonstracao,
} from './textos'
import type { Duracao } from './tipos'

const d = (tribunal: string, mediana: number | null): Duracao => ({
  recorte: 'tribunal',
  tribunal,
  grau: null,
  classe_codigo: null,
  classe_nome: null,
  ano_ajuizamento: null,
  n_processos: 100,
  n_baixados: 50,
  taxa_baixa: 0.5,
  mediana_dias_baixa: mediana,
  p25_dias_baixa: null,
  p75_dias_baixa: null,
  media_dias_baixa: null,
  n_pendentes_com_idade: 50,
  mediana_idade_pendentes: null,
})

describe('fraseDuracao', () => {
  it('compara os tribunais e calcula a diferença entre o mais lento e o mais rápido', () => {
    expect(fraseDuracao([d('TJPI', 460), d('TJMA', 368), d('TJCE', 417)])).toBe(
      'No TJ-PI, metade dos processos baixados levou até 460 dias (cerca de 1 ano e 3 meses) ' +
        'do ajuizamento à baixa; no TJ-MA, 368 dias e no TJ-CE, 417 dias. ' +
        'A mediana do TJ-PI é 25% maior que a do TJ-MA.',
    )
  })

  it('com um só tribunal não compara', () => {
    expect(fraseDuracao([d('TJMA', 30)])).toBe(
      'No TJ-MA, metade dos processos baixados levou até 30 dias (cerca de 1 mês) do ajuizamento à baixa.',
    )
  })

  it('avisa quando não há mediana', () => {
    expect(fraseDuracao([d('TJPI', null)])).toMatch(/Não há processos baixados/)
  })
})

describe('fraseEntradas', () => {
  it('ignora o ano incompleto e descreve a variação', () => {
    const pontos = [
      { tribunal: 'TJPI', ano: 2015, n_processos: 100 },
      { tribunal: 'TJPI', ano: 2025, n_processos: 150 },
      { tribunal: 'TJPI', ano: 2026, n_processos: 10 },
      { tribunal: 'TJMA', ano: 2015, n_processos: 200 },
      { tribunal: 'TJMA', ano: 2025, n_processos: 100 },
    ]
    expect(fraseEntradas(pontos, 2026)).toBe(
      'Na amostra, as entradas cresceram 50% no TJ-PI e caíram 50% no TJ-MA de 2015 a 2025.',
    )
  })

  it('não repete o verbo quando a variação tem o mesmo sentido', () => {
    const pontos = ['TJPI', 'TJMA', 'TJCE'].flatMap((tribunal) => [
      { tribunal, ano: 2015, n_processos: 100 },
      { tribunal, ano: 2025, n_processos: 150 },
    ])
    expect(fraseEntradas(pontos, null)).toBe(
      'Na amostra, as entradas cresceram 50% no TJ-PI, 50% no TJ-MA e 50% no TJ-CE de 2015 a 2025.',
    )
  })

  it('mantém cada período quando os anos são diferentes', () => {
    const pontos = [
      { tribunal: 'TJPI', ano: 2015, n_processos: 100 },
      { tribunal: 'TJPI', ano: 2025, n_processos: 150 },
      { tribunal: 'TJMA', ano: 2016, n_processos: 100 },
      { tribunal: 'TJMA', ano: 2025, n_processos: 150 },
    ]
    expect(fraseEntradas(pontos, null)).toBe(
      'Na amostra, as entradas cresceram 50% no TJ-PI de 2015 a 2025 e 50% no TJ-MA de 2016 a 2025.',
    )
  })

  it('sem base de comparação devolve vazio', () => {
    expect(fraseEntradas([{ tribunal: 'TJPI', ano: 2015, n_processos: 0 }], null)).toBe('')
  })
})

describe('fraseEletronico', () => {
  it('diz quando cada tribunal passou do limiar', () => {
    const p = (tribunal: string, ano: number, participacao: number) => ({
      tribunal,
      ano,
      eletronicos: 0,
      total: 1,
      participacao,
    })
    expect(fraseEletronico([p('TJPI', 2015, 0.5), p('TJPI', 2016, 0.95), p('TJMA', 2016, 0.7)])).toBe(
      'Entre os processos que informam o formato, o TJ-PI passou de 90% em 2016 e o TJ-MA não chegou a 90% no período.',
    )
  })
})

describe('avisoFiltros', () => {
  const base = { tribunais: ['TJPI'], grau: null, classe: null, anoDe: 2015, anoAte: 2026 }
  it('fica calado sem filtro ativo', () => {
    expect(avisoFiltros(base, ['grau', 'classe', 'ano'], [2015, 2026])).toBeNull()
  })
  it('cita só os filtros ativos que o gráfico ignora', () => {
    expect(avisoFiltros({ ...base, grau: 'G1' }, ['classe'])).toBeNull()
    expect(avisoFiltros({ ...base, grau: 'G1' }, ['grau', 'classe'])).toBe(
      'O filtro de grau não se aplica a este gráfico, que usa todos os valores.',
    )
    expect(avisoFiltros({ ...base, classe: 7, anoDe: 2020 }, ['classe', 'ano'], [2015, 2026])).toBe(
      'Os filtros de classe e anos não se aplicam a este gráfico, que usa todos os valores.',
    )
  })
})

describe('textos de edição de demonstração', () => {
  it('não exibe avisos quando os dados não são sintéticos', () => {
    expect(avisoDadosDemonstracao(false)).toBeNull()
    expect(notaEdicaoDemonstracao(false)).toBeNull()
  })

  it('enquadra o projeto como concluído com dados de demonstração quando sintéticos', () => {
    const aviso = avisoDadosDemonstracao(true)
    expect(aviso).toMatch(/concluído com dados de demonstração/)
    expect(aviso).toMatch(/chave pública do DataJud foi invalidada/)
    expect(aviso).toMatch(/não devem ser citados/)
    expect(aviso).not.toMatch(/enquanto isso/i)

    const nota = notaEdicaoDemonstracao(true)
    expect(nota).toMatch(/Edição de demonstração/)
    expect(nota).toMatch(/projeto concluído/)
    expect(nota).toMatch(/mesmo pipeline gera os números reais/)
  })
})
