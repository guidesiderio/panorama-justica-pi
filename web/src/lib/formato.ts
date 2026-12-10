// Formatação em português do Brasil.

const inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 })
const decimal1 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 })

export const SEM_DADO = '—'

export function formatarNumero(valor: number | null | undefined): string {
  return valor == null || Number.isNaN(valor) ? SEM_DADO : inteiro.format(valor)
}

/** Fração (0 a 1) em porcentagem, ex.: 0.6099 -> "61%" (ou "61,0%" com casas=1). */
export function formatarPercentual(fracao: number | null | undefined, casas = 0): string {
  if (fracao == null || Number.isNaN(fracao)) return SEM_DADO
  const fmt = casas === 0 ? inteiro : decimal1
  return `${fmt.format(fracao * 100)}%`
}

export function formatarDias(dias: number | null | undefined): string {
  if (dias == null || Number.isNaN(dias)) return SEM_DADO
  const n = Math.round(dias)
  return `${inteiro.format(n)} ${n === 1 ? 'dia' : 'dias'}`
}

/**
 * Tradução aproximada de dias em anos e meses, para leitura humana:
 * 417 -> "cerca de 1 ano e 2 meses". Usa ano de 365,25 dias e mês de 30,44 dias.
 */
export function diasPorExtenso(dias: number | null | undefined): string {
  if (dias == null || Number.isNaN(dias)) return SEM_DADO
  const totalMeses = Math.round(dias / 30.4375)
  if (totalMeses < 1) return 'menos de 1 mês'
  const anos = Math.floor(totalMeses / 12)
  const meses = totalMeses % 12
  const partes: string[] = []
  if (anos > 0) partes.push(`${anos} ${anos === 1 ? 'ano' : 'anos'}`)
  if (meses > 0) partes.push(`${meses} ${meses === 1 ? 'mês' : 'meses'}`)
  return `cerca de ${partes.join(' e ')}`
}

const NOMES_GRAU: Record<string, string> = {
  G1: '1º grau',
  G2: '2º grau',
  JE: 'Juizado Especial',
  TR: 'Turma Recursal',
  SUP: 'Tribunal superior',
  NI: 'Grau não informado',
}

export function nomeGrau(grau: string | null | undefined): string {
  if (grau == null) return 'Todos os graus'
  return NOMES_GRAU[grau] ?? grau
}

/** "TJPI" -> "TJ-PI". */
export function siglaLegivel(sigla: string): string {
  return /^TJ[A-Z]{2}$/.test(sigla) ? `TJ-${sigla.slice(2)}` : sigla
}

export function formatarData(iso: string | null | undefined): string {
  if (!iso) return SEM_DADO
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso)
  return m ? `${m[3]}/${m[2]}/${m[1]}` : iso
}
