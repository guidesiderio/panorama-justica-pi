// Seleções e agregações feitas no navegador sobre os JSON da gold.
// Tudo aqui é puro (sem DOM) e testado em dados.test.ts.

import type {
  ContagemAno,
  Dados,
  Duracao,
  Entrada,
  Filtros,
  FormatoSistema,
  Orgao,
  Recorte,
  Sigla,
} from './tipos'

const ARQUIVOS = {
  meta: 'meta.json',
  duracao: 'duracao.json',
  entradas: 'entradas.json',
  classesAno: 'classes_ano.json',
  assuntosAno: 'assuntos_ano.json',
  orgaos: 'orgaos.json',
  formatoSistema: 'formato_sistema.json',
} as const

export async function carregarDados(base: string, buscar: typeof fetch = fetch): Promise<Dados> {
  const entradas = await Promise.all(
    Object.entries(ARQUIVOS).map(async ([chave, arquivo]) => {
      const resposta = await buscar(`${base}dados/${arquivo}`)
      if (!resposta.ok) throw new Error(`Não foi possível carregar ${arquivo} (HTTP ${resposta.status})`)
      return [chave, await resposta.json()] as const
    }),
  )
  return Object.fromEntries(entradas) as unknown as Dados
}

/** Ordem fixa dos tribunais: o Piauí primeiro, os vizinhos depois. Cor segue a entidade. */
export const ORDEM_TRIBUNAIS: Sigla[] = ['TJPI', 'TJMA', 'TJCE']

export function ordenarTribunais(siglas: Iterable<Sigla>): Sigla[] {
  const lista = [...new Set(siglas)]
  const pos = (s: Sigla) => {
    const i = ORDEM_TRIBUNAIS.indexOf(s)
    return i === -1 ? ORDEM_TRIBUNAIS.length : i
  }
  return lista.sort((a, b) => pos(a) - pos(b) || a.localeCompare(b))
}

// ---------------------------------------------------------------- opções dos filtros

export function anosDisponiveis(entradas: Entrada[]): number[] {
  return [...new Set(entradas.map((e) => e.ano))].sort((a, b) => a - b)
}

export function grausDisponiveis(entradas: Entrada[]): string[] {
  const ordem = ['G1', 'G2', 'JE', 'TR', 'SUP', 'NI']
  const pos = (g: string) => (ordem.includes(g) ? ordem.indexOf(g) : ordem.length)
  return [...new Set(entradas.map((e) => e.grau))].sort((a, b) => pos(a) - pos(b) || a.localeCompare(b))
}

export interface OpcaoClasse {
  codigo: number
  nome: string
  n_processos: number
}

/**
 * Classes com duração calculada (top N de cada tribunal), da mais frequente para a menos.
 * Com `recorte`, só as que existem em ao menos um dos tribunais escolhidos, no grau escolhido.
 */
export function classesDisponiveis(
  duracao: Duracao[],
  recorte?: { tribunais: Sigla[]; grau: string | null },
): OpcaoClasse[] {
  const recorteGold: Recorte = recorte?.grau != null ? 'tribunal+grau+classe' : 'tribunal+classe'
  const porCodigo = new Map<number, OpcaoClasse>()
  for (const d of duracao) {
    if (d.recorte !== recorteGold || d.classe_codigo == null) continue
    if (recorte && (!recorte.tribunais.includes(d.tribunal) || (recorte.grau != null && d.grau !== recorte.grau))) continue
    const atual = porCodigo.get(d.classe_codigo)
    if (atual) {
      atual.n_processos += d.n_processos
      if (atual.nome.startsWith('Classe ') && d.classe_nome) atual.nome = d.classe_nome
    } else {
      porCodigo.set(d.classe_codigo, {
        codigo: d.classe_codigo,
        nome: d.classe_nome ?? `Classe ${d.classe_codigo}`,
        n_processos: d.n_processos,
      })
    }
  }
  return [...porCodigo.values()].sort((a, b) => b.n_processos - a.n_processos || a.nome.localeCompare(b.nome))
}

// ---------------------------------------------------------------- duração

/** Qual recorte da gold responde a uma combinação de filtros de grau, classe e ano. */
export function recorteDuracao(opcoes: { grau: boolean; classe: boolean; ano?: boolean }): Recorte {
  const { grau, classe, ano = false } = opcoes
  if (ano) return grau ? 'tribunal+grau+ano' : 'tribunal+ano'
  if (grau && classe) return 'tribunal+grau+classe'
  if (grau) return 'tribunal+grau'
  if (classe) return 'tribunal+classe'
  return 'tribunal'
}

/** Uma linha por tribunal selecionado com a duração no recorte dos filtros de grau e classe. */
export function duracaoResumo(duracao: Duracao[], filtros: Filtros): Duracao[] {
  const recorte = recorteDuracao({ grau: filtros.grau != null, classe: filtros.classe != null })
  const linhas = duracao.filter(
    (d) =>
      d.recorte === recorte &&
      filtros.tribunais.includes(d.tribunal) &&
      (filtros.grau == null || d.grau === filtros.grau) &&
      (filtros.classe == null || d.classe_codigo === filtros.classe),
  )
  const ordem = ordenarTribunais(filtros.tribunais)
  return linhas.sort((a, b) => ordem.indexOf(a.tribunal) - ordem.indexOf(b.tribunal))
}

/** Mediana por ano de ajuizamento, no intervalo de anos e no grau escolhidos. */
export function duracaoPorAno(duracao: Duracao[], filtros: Filtros): Duracao[] {
  const recorte = recorteDuracao({ grau: filtros.grau != null, classe: false, ano: true })
  return duracao
    .filter(
      (d) =>
        d.recorte === recorte &&
        filtros.tribunais.includes(d.tribunal) &&
        (filtros.grau == null || d.grau === filtros.grau) &&
        d.ano_ajuizamento != null &&
        d.ano_ajuizamento >= filtros.anoDe &&
        d.ano_ajuizamento <= filtros.anoAte,
    )
    .sort((a, b) => {
      const ordem = ordenarTribunais(filtros.tribunais)
      return ordem.indexOf(a.tribunal) - ordem.indexOf(b.tribunal) || (a.ano_ajuizamento ?? 0) - (b.ano_ajuizamento ?? 0)
    })
}

/**
 * Duração por classe para os tribunais escolhidos. Mantém só as classes com mediana e,
 * se houver muitas, as `limite` com mais processos somando os tribunais.
 */
export function duracaoPorClasse(duracao: Duracao[], filtros: Filtros, limite = 12): Duracao[] {
  const recorte = recorteDuracao({ grau: filtros.grau != null, classe: true })
  const linhas = duracao.filter(
    (d) =>
      d.recorte === recorte &&
      filtros.tribunais.includes(d.tribunal) &&
      (filtros.grau == null || d.grau === filtros.grau) &&
      d.classe_codigo != null &&
      d.mediana_dias_baixa != null,
  )
  const totais = new Map<number, number>()
  for (const d of linhas) totais.set(d.classe_codigo!, (totais.get(d.classe_codigo!) ?? 0) + d.n_processos)
  const escolhidas = new Set(
    [...totais.entries()]
      .sort((a, b) => b[1] - a[1] || a[0] - b[0])
      .slice(0, limite)
      .map(([codigo]) => codigo),
  )
  return linhas.filter((d) => escolhidas.has(d.classe_codigo!))
}

// ---------------------------------------------------------------- entradas

export interface PontoAno {
  tribunal: Sigla
  ano: number
  n_processos: number
}

/** Processos ajuizados por ano e tribunal (soma dos graus ou só o grau escolhido). Anos sem dado viram 0. */
export function entradasPorAno(entradas: Entrada[], filtros: Filtros): PontoAno[] {
  const soma = new Map<string, number>()
  for (const e of entradas) {
    if (!filtros.tribunais.includes(e.tribunal)) continue
    if (filtros.grau != null && e.grau !== filtros.grau) continue
    if (e.ano < filtros.anoDe || e.ano > filtros.anoAte) continue
    const chave = `${e.tribunal}|${e.ano}`
    soma.set(chave, (soma.get(chave) ?? 0) + e.n_processos)
  }
  const anos = anosDisponiveis(entradas).filter((a) => a >= filtros.anoDe && a <= filtros.anoAte)
  const pontos: PontoAno[] = []
  for (const tribunal of ordenarTribunais(filtros.tribunais)) {
    for (const ano of anos) pontos.push({ tribunal, ano, n_processos: soma.get(`${tribunal}|${ano}`) ?? 0 })
  }
  return pontos
}

export interface CelulaRanking {
  codigo: number
  nome: string
  ano: number
  n_processos: number
  total: number
  posicao: number
}

/**
 * Para um tribunal, as `n` classes (ou assuntos) com mais processos no intervalo de anos,
 * com a contagem de cada ano (zero quando faltar) e a posição no ranking.
 */
export function rankingPorAno(
  contagens: ContagemAno[],
  tribunal: Sigla,
  anoDe: number,
  anoAte: number,
  n = 10,
): CelulaRanking[] {
  const linhas = contagens.filter((c) => c.tribunal === tribunal && c.ano >= anoDe && c.ano <= anoAte)
  const totais = new Map<number, { nome: string; total: number }>()
  for (const c of linhas) {
    const atual = totais.get(c.codigo)
    if (atual) atual.total += c.n_processos
    else totais.set(c.codigo, { nome: c.nome ?? `Código ${c.codigo}`, total: c.n_processos })
  }
  const top = [...totais.entries()]
    .sort((a, b) => b[1].total - a[1].total || a[0] - b[0])
    .slice(0, n)
  const anos = [...new Set(linhas.map((c) => c.ano))].sort((a, b) => a - b)
  const porChave = new Map(linhas.map((c) => [`${c.codigo}|${c.ano}`, c.n_processos]))
  const celulas: CelulaRanking[] = []
  top.forEach(([codigo, { nome, total }], i) => {
    for (const ano of anos) {
      celulas.push({ codigo, nome, ano, n_processos: porChave.get(`${codigo}|${ano}`) ?? 0, total, posicao: i + 1 })
    }
  })
  return celulas
}

// ---------------------------------------------------------------- órgãos

export type OrdemOrgao = 'n_processos' | 'mediana_dias_baixa' | 'taxa_baixa' | 'nome'

export function orgaosOrdenados(orgaos: Orgao[], tribunais: Sigla[], ordem: OrdemOrgao, crescente: boolean): Orgao[] {
  const sinal = crescente ? 1 : -1
  return orgaos
    .filter((o) => tribunais.includes(o.tribunal))
    .sort((a, b) => {
      if (ordem === 'nome') return sinal * (a.nome ?? '').localeCompare(b.nome ?? '', 'pt-BR')
      const va = a[ordem]
      const vb = b[ordem]
      // Sem valor vai sempre para o fim, qualquer que seja a direção.
      if (va == null && vb == null) return 0
      if (va == null) return 1
      if (vb == null) return -1
      return sinal * (va - vb) || b.n_processos - a.n_processos
    })
}

// ---------------------------------------------------------------- formato e sistema

export const NAO_INFORMADO = 'Não informado'

export interface ParticipacaoAno {
  tribunal: Sigla
  ano: number
  eletronicos: number
  total: number
  participacao: number
}

function ehEletronico(formato: string | null): boolean {
  return (formato ?? '').normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase() === 'eletronico'
}

/** Fração de processos eletrônicos por ano, entre os que informam o formato. */
export function participacaoEletronica(fs: FormatoSistema[], filtros: Filtros): ParticipacaoAno[] {
  const acc = new Map<string, ParticipacaoAno>()
  for (const r of fs) {
    if (!filtros.tribunais.includes(r.tribunal) || r.formato == null) continue
    if (r.ano < filtros.anoDe || r.ano > filtros.anoAte) continue
    const chave = `${r.tribunal}|${r.ano}`
    const atual = acc.get(chave) ?? { tribunal: r.tribunal, ano: r.ano, eletronicos: 0, total: 0, participacao: 0 }
    atual.total += r.n_processos
    if (ehEletronico(r.formato)) atual.eletronicos += r.n_processos
    acc.set(chave, atual)
  }
  const ordem = ordenarTribunais(filtros.tribunais)
  return [...acc.values()]
    .map((p) => ({ ...p, participacao: p.total > 0 ? p.eletronicos / p.total : 0 }))
    .sort((a, b) => ordem.indexOf(a.tribunal) - ordem.indexOf(b.tribunal) || a.ano - b.ano)
}

export interface FatiaSistema {
  tribunal: Sigla
  sistema: string
  n_processos: number
  participacao: number
}

/** Participação de cada sistema processual no total do tribunal, no intervalo de anos. */
export function participacaoSistemas(fs: FormatoSistema[], filtros: Filtros): FatiaSistema[] {
  const acc = new Map<string, FatiaSistema>()
  const totais = new Map<Sigla, number>()
  for (const r of fs) {
    if (!filtros.tribunais.includes(r.tribunal)) continue
    if (r.ano < filtros.anoDe || r.ano > filtros.anoAte) continue
    const sistema = r.sistema?.trim() || NAO_INFORMADO
    const chave = `${r.tribunal}|${sistema}`
    const atual = acc.get(chave) ?? { tribunal: r.tribunal, sistema, n_processos: 0, participacao: 0 }
    atual.n_processos += r.n_processos
    acc.set(chave, atual)
    totais.set(r.tribunal, (totais.get(r.tribunal) ?? 0) + r.n_processos)
  }
  const ordem = ordenarTribunais(filtros.tribunais)
  return [...acc.values()]
    .map((f) => ({ ...f, participacao: f.n_processos / (totais.get(f.tribunal) || 1) }))
    .sort(
      (a, b) =>
        ordem.indexOf(a.tribunal) - ordem.indexOf(b.tribunal) ||
        b.n_processos - a.n_processos ||
        a.sistema.localeCompare(b.sistema),
    )
}
