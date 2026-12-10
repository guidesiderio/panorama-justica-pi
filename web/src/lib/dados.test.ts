import { describe, expect, it } from 'vitest'
import {
  anosDisponiveis,
  carregarDados,
  classesDisponiveis,
  duracaoPorAno,
  duracaoPorClasse,
  duracaoResumo,
  entradasPorAno,
  grausDisponiveis,
  orgaosOrdenados,
  ordenarTribunais,
  participacaoEletronica,
  participacaoSistemas,
  rankingPorAno,
  recorteDuracao,
} from './dados'
import type { ContagemAno, Duracao, Entrada, Filtros, FormatoSistema, Orgao } from './tipos'

function dur(p: Partial<Duracao>): Duracao {
  return {
    recorte: 'tribunal',
    tribunal: 'TJPI',
    grau: null,
    classe_codigo: null,
    classe_nome: null,
    ano_ajuizamento: null,
    n_processos: 10,
    n_baixados: 5,
    taxa_baixa: 0.5,
    mediana_dias_baixa: 100,
    p25_dias_baixa: 50,
    p75_dias_baixa: 200,
    media_dias_baixa: 120,
    n_pendentes_com_idade: 5,
    mediana_idade_pendentes: 80,
    ...p,
  }
}

const filtros = (p: Partial<Filtros> = {}): Filtros => ({
  tribunais: ['TJPI', 'TJMA', 'TJCE'],
  grau: null,
  classe: null,
  anoDe: 2015,
  anoAte: 2026,
  ...p,
})

describe('ordenarTribunais', () => {
  it('põe o Piauí primeiro, depois os vizinhos e o resto em ordem alfabética', () => {
    expect(ordenarTribunais(['TJCE', 'TJSP', 'TJPI', 'TJBA', 'TJMA', 'TJPI'])).toEqual([
      'TJPI',
      'TJMA',
      'TJCE',
      'TJBA',
      'TJSP',
    ])
  })
})

describe('recorteDuracao', () => {
  it('escolhe o recorte da gold a partir dos filtros', () => {
    expect(recorteDuracao({ grau: false, classe: false })).toBe('tribunal')
    expect(recorteDuracao({ grau: true, classe: false })).toBe('tribunal+grau')
    expect(recorteDuracao({ grau: false, classe: true })).toBe('tribunal+classe')
    expect(recorteDuracao({ grau: true, classe: true })).toBe('tribunal+grau+classe')
    expect(recorteDuracao({ grau: false, classe: true, ano: true })).toBe('tribunal+ano')
    expect(recorteDuracao({ grau: true, classe: false, ano: true })).toBe('tribunal+grau+ano')
  })
})

describe('duracaoResumo', () => {
  const linhas = [
    dur({ tribunal: 'TJCE' }),
    dur({ tribunal: 'TJPI' }),
    dur({ tribunal: 'TJMA' }),
    dur({ recorte: 'tribunal+grau', grau: 'G1', mediana_dias_baixa: 300 }),
    dur({ recorte: 'tribunal+grau', grau: 'G2', mediana_dias_baixa: 30 }),
    dur({ recorte: 'tribunal+grau+classe', grau: 'G1', classe_codigo: 7, mediana_dias_baixa: 77 }),
    dur({ recorte: 'tribunal+classe', classe_codigo: 7, mediana_dias_baixa: 70 }),
  ]

  it('sem filtros usa o recorte por tribunal, na ordem fixa', () => {
    expect(duracaoResumo(linhas, filtros()).map((d) => d.tribunal)).toEqual(['TJPI', 'TJMA', 'TJCE'])
  })

  it('respeita o grau e a classe', () => {
    expect(duracaoResumo(linhas, filtros({ grau: 'G2' })).map((d) => d.mediana_dias_baixa)).toEqual([30])
    expect(duracaoResumo(linhas, filtros({ classe: 7 })).map((d) => d.mediana_dias_baixa)).toEqual([70])
    expect(duracaoResumo(linhas, filtros({ grau: 'G1', classe: 7 })).map((d) => d.mediana_dias_baixa)).toEqual([
      77,
    ])
  })

  it('omite tribunais fora da seleção', () => {
    expect(duracaoResumo(linhas, filtros({ tribunais: ['TJMA'] })).map((d) => d.tribunal)).toEqual(['TJMA'])
  })
})

describe('duracaoPorAno', () => {
  it('filtra o intervalo de anos e o grau', () => {
    const linhas = [
      dur({ recorte: 'tribunal+ano', ano_ajuizamento: 2014 }),
      dur({ recorte: 'tribunal+ano', ano_ajuizamento: 2016 }),
      dur({ recorte: 'tribunal+ano', ano_ajuizamento: 2020 }),
      dur({ recorte: 'tribunal+grau+ano', grau: 'G1', ano_ajuizamento: 2016 }),
    ]
    expect(duracaoPorAno(linhas, filtros({ anoDe: 2015, anoAte: 2018 })).map((d) => d.ano_ajuizamento)).toEqual([
      2016,
    ])
    const comGrau = duracaoPorAno(linhas, filtros({ grau: 'G1' }))
    expect(comGrau).toHaveLength(1)
    expect(comGrau[0].recorte).toBe('tribunal+grau+ano')
  })

  it('segue a ordem fixa dos tribunais (Piauí primeiro)', () => {
    const linhas = [
      dur({ recorte: 'tribunal+ano', tribunal: 'TJCE', ano_ajuizamento: 2016 }),
      dur({ recorte: 'tribunal+ano', tribunal: 'TJPI', ano_ajuizamento: 2017 }),
      dur({ recorte: 'tribunal+ano', tribunal: 'TJPI', ano_ajuizamento: 2016 }),
    ]
    expect(duracaoPorAno(linhas, filtros()).map((d) => `${d.tribunal}${d.ano_ajuizamento}`)).toEqual([
      'TJPI2016',
      'TJPI2017',
      'TJCE2016',
    ])
  })
})

describe('duracaoPorClasse', () => {
  it('fica com as classes de mais processos somando tribunais e ignora mediana nula', () => {
    const linhas = [
      dur({ recorte: 'tribunal+classe', classe_codigo: 1, n_processos: 5 }),
      dur({ recorte: 'tribunal+classe', tribunal: 'TJMA', classe_codigo: 1, n_processos: 50 }),
      dur({ recorte: 'tribunal+classe', classe_codigo: 2, n_processos: 40 }),
      dur({ recorte: 'tribunal+classe', classe_codigo: 3, n_processos: 30 }),
      dur({ recorte: 'tribunal+classe', classe_codigo: 4, n_processos: 999, mediana_dias_baixa: null }),
    ]
    const r = duracaoPorClasse(linhas, filtros(), 2)
    expect(new Set(r.map((d) => d.classe_codigo))).toEqual(new Set([1, 2]))
    expect(r).toHaveLength(3)
  })
})

describe('classesDisponiveis', () => {
  it('soma processos entre tribunais e ordena pelo total', () => {
    const linhas = [
      dur({ recorte: 'tribunal+classe', classe_codigo: 7, classe_nome: 'Procedimento Comum', n_processos: 10 }),
      dur({ recorte: 'tribunal+classe', tribunal: 'TJMA', classe_codigo: 7, classe_nome: null, n_processos: 10 }),
      dur({ recorte: 'tribunal+classe', classe_codigo: 1116, classe_nome: null, n_processos: 15 }),
      dur({ recorte: 'tribunal+grau+classe', grau: 'G1', classe_codigo: 99, n_processos: 1000 }),
    ]
    expect(classesDisponiveis(linhas)).toEqual([
      { codigo: 7, nome: 'Procedimento Comum', n_processos: 20 },
      { codigo: 1116, nome: 'Classe 1116', n_processos: 15 },
    ])
  })

  it('com recorte, fica só com classes dos tribunais e do grau escolhidos', () => {
    const linhas = [
      dur({ recorte: 'tribunal+classe', tribunal: 'TJMA', classe_codigo: 7, n_processos: 10 }),
      dur({ recorte: 'tribunal+classe', classe_codigo: 1116, n_processos: 15 }),
      dur({ recorte: 'tribunal+grau+classe', grau: 'G1', classe_codigo: 99, n_processos: 3 }),
      dur({ recorte: 'tribunal+grau+classe', grau: 'JE', classe_codigo: 436, n_processos: 4 }),
    ]
    expect(classesDisponiveis(linhas, { tribunais: ['TJPI'], grau: null }).map((c) => c.codigo)).toEqual([1116])
    expect(classesDisponiveis(linhas, { tribunais: ['TJPI', 'TJMA'], grau: 'G1' }).map((c) => c.codigo)).toEqual([99])
  })
})

describe('entradas', () => {
  const entradas: Entrada[] = [
    { tribunal: 'TJPI', ano: 2015, grau: 'G1', n_processos: 10 },
    { tribunal: 'TJPI', ano: 2015, grau: 'JE', n_processos: 5 },
    { tribunal: 'TJPI', ano: 2017, grau: 'G1', n_processos: 7 },
    { tribunal: 'TJMA', ano: 2016, grau: 'G2', n_processos: 3 },
  ]

  it('lista anos e graus disponíveis em ordem', () => {
    expect(anosDisponiveis(entradas)).toEqual([2015, 2016, 2017])
    expect(grausDisponiveis(entradas)).toEqual(['G1', 'G2', 'JE'])
  })

  it('soma os graus, completa anos vazios com zero e respeita a seleção', () => {
    const pontos = entradasPorAno(entradas, filtros({ tribunais: ['TJMA', 'TJPI'] }))
    expect(pontos).toEqual([
      { tribunal: 'TJPI', ano: 2015, n_processos: 15 },
      { tribunal: 'TJPI', ano: 2016, n_processos: 0 },
      { tribunal: 'TJPI', ano: 2017, n_processos: 7 },
      { tribunal: 'TJMA', ano: 2015, n_processos: 0 },
      { tribunal: 'TJMA', ano: 2016, n_processos: 3 },
      { tribunal: 'TJMA', ano: 2017, n_processos: 0 },
    ])
  })

  it('filtra grau e intervalo de anos', () => {
    const pontos = entradasPorAno(entradas, filtros({ tribunais: ['TJPI'], grau: 'G1', anoDe: 2016 }))
    expect(pontos).toEqual([
      { tribunal: 'TJPI', ano: 2016, n_processos: 0 },
      { tribunal: 'TJPI', ano: 2017, n_processos: 7 },
    ])
  })
})

describe('rankingPorAno', () => {
  const c = (codigo: number, ano: number, n: number, tribunal = 'TJPI'): ContagemAno => ({
    tribunal,
    ano,
    codigo,
    nome: codigo === 3 ? null : `C${codigo}`,
    n_processos: n,
  })
  const contagens = [c(1, 2015, 5), c(1, 2016, 5), c(2, 2015, 20), c(3, 2016, 8), c(4, 2016, 100, 'TJMA')]

  it('escolhe o top N pelo total do período e preenche anos com zero', () => {
    const r = rankingPorAno(contagens, 'TJPI', 2015, 2016, 2)
    expect(r.map((x) => [x.codigo, x.ano, x.n_processos, x.posicao])).toEqual([
      [2, 2015, 20, 1],
      [2, 2016, 0, 1],
      [1, 2015, 5, 2],
      [1, 2016, 5, 2],
    ])
    expect(r[0].total).toBe(20)
  })

  it('o intervalo de anos muda o ranking e nomes nulos ganham rótulo', () => {
    const r = rankingPorAno(contagens, 'TJPI', 2016, 2016, 1)
    expect(r).toEqual([{ codigo: 3, nome: 'Código 3', ano: 2016, n_processos: 8, total: 8, posicao: 1 }])
  })
})

describe('orgaosOrdenados', () => {
  const o = (codigo: number, p: Partial<Orgao>): Orgao => ({
    tribunal: 'TJPI',
    codigo,
    nome: `Vara ${codigo}`,
    municipio_ibge: null,
    n_processos: 100,
    n_baixados: 50,
    n_pendentes: 50,
    taxa_baixa: 0.5,
    mediana_dias_baixa: 100,
    mediana_idade_pendentes: 50,
    primeiro_ano: 2015,
    ultimo_ano: 2026,
    ...p,
  })
  const orgaos = [
    o(1, { mediana_dias_baixa: 300 }),
    o(2, { mediana_dias_baixa: null }),
    o(3, { mediana_dias_baixa: 100 }),
    o(4, { tribunal: 'TJMA', mediana_dias_baixa: 1 }),
  ]

  it('ordena pela mediana nos dois sentidos com nulos sempre no fim', () => {
    expect(orgaosOrdenados(orgaos, ['TJPI'], 'mediana_dias_baixa', true).map((x) => x.codigo)).toEqual([3, 1, 2])
    expect(orgaosOrdenados(orgaos, ['TJPI'], 'mediana_dias_baixa', false).map((x) => x.codigo)).toEqual([1, 3, 2])
  })

  it('filtra tribunais e ordena por nome', () => {
    expect(orgaosOrdenados(orgaos, ['TJPI', 'TJMA'], 'nome', true).map((x) => x.codigo)).toEqual([1, 2, 3, 4])
  })
})

describe('formato e sistema', () => {
  const fs: FormatoSistema[] = [
    { tribunal: 'TJPI', ano: 2015, formato: 'Eletrônico', sistema: 'PJe', n_processos: 30 },
    { tribunal: 'TJPI', ano: 2015, formato: 'Físico', sistema: 'Themis', n_processos: 10 },
    { tribunal: 'TJPI', ano: 2015, formato: null, sistema: null, n_processos: 60 },
    { tribunal: 'TJPI', ano: 2016, formato: 'eletronico', sistema: 'PJe', n_processos: 5 },
    { tribunal: 'TJMA', ano: 2015, formato: 'Físico', sistema: '', n_processos: 4 },
  ]

  it('calcula a fração eletrônica entre os que informam o formato, sem diferenciar acento', () => {
    expect(participacaoEletronica(fs, filtros())).toEqual([
      { tribunal: 'TJPI', ano: 2015, eletronicos: 30, total: 40, participacao: 0.75 },
      { tribunal: 'TJPI', ano: 2016, eletronicos: 5, total: 5, participacao: 1 },
      { tribunal: 'TJMA', ano: 2015, eletronicos: 0, total: 4, participacao: 0 },
    ])
  })

  it('divide por sistema, com vazio e nulo como "Não informado"', () => {
    const r = participacaoSistemas(fs, filtros({ anoAte: 2015 }))
    expect(r.map((f) => [f.tribunal, f.sistema, f.n_processos])).toEqual([
      ['TJPI', 'Não informado', 60],
      ['TJPI', 'PJe', 30],
      ['TJPI', 'Themis', 10],
      ['TJMA', 'Não informado', 4],
    ])
    expect(r[0].participacao).toBeCloseTo(0.6)
    expect(r[3].participacao).toBe(1)
  })
})

describe('carregarDados', () => {
  it('busca todos os arquivos com a base informada', async () => {
    const pedidos: string[] = []
    const falso = (async (url: string) => {
      pedidos.push(url)
      return new Response(JSON.stringify({ arquivo: url }), { status: 200 })
    }) as unknown as typeof fetch
    const dados = await carregarDados('/painel/', falso)
    expect(pedidos).toContain('/painel/dados/meta.json')
    expect(pedidos).toHaveLength(7)
    expect(dados.formatoSistema).toEqual({ arquivo: '/painel/dados/formato_sistema.json' })
  })

  it('falha com mensagem clara quando um arquivo não vem', async () => {
    const falso = (async () => new Response('x', { status: 404 })) as unknown as typeof fetch
    await expect(carregarDados('/', falso)).rejects.toThrow(/HTTP 404/)
  })
})
