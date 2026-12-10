// Frases geradas a partir dos dados, para o texto de cada seção acompanhar os filtros.

import { diasPorExtenso, formatarDias, formatarPercentual, siglaLegivel } from './formato'
import type { Duracao } from './tipos'
import type { ParticipacaoAno, PontoAno } from './dados'

function listar(partes: string[]): string {
  if (partes.length <= 1) return partes.join('')
  return `${partes.slice(0, -1).join(', ')} e ${partes[partes.length - 1]}`
}

/** "No TJ-PI, metade dos processos baixados levou até 460 dias (cerca de 1 ano e 3 meses); no TJ-MA, 373 dias." */
export function fraseDuracao(resumo: Duracao[]): string {
  const comMediana = resumo.filter((d) => d.mediana_dias_baixa != null)
  if (comMediana.length === 0) return 'Não há processos baixados suficientes neste recorte para calcular a duração.'
  const [primeiro, ...resto] = comMediana
  let frase =
    `No ${siglaLegivel(primeiro.tribunal)}, metade dos processos baixados levou até ` +
    `${formatarDias(primeiro.mediana_dias_baixa)} (${diasPorExtenso(primeiro.mediana_dias_baixa)}) ` +
    `do ajuizamento à baixa`
  if (resto.length > 0) {
    frase += `; ${listar(resto.map((d) => `no ${siglaLegivel(d.tribunal)}, ${formatarDias(d.mediana_dias_baixa)}`))}`
  }
  const maisLento = comMediana.reduce((a, b) => ((b.mediana_dias_baixa ?? 0) > (a.mediana_dias_baixa ?? 0) ? b : a))
  const maisRapido = comMediana.reduce((a, b) => ((b.mediana_dias_baixa ?? 0) < (a.mediana_dias_baixa ?? 0) ? b : a))
  if (comMediana.length > 1 && maisRapido.mediana_dias_baixa! > 0 && maisLento !== maisRapido) {
    const razao = maisLento.mediana_dias_baixa! / maisRapido.mediana_dias_baixa!
    frase +=
      `. A mediana do ${siglaLegivel(maisLento.tribunal)} é ${formatarPercentual(razao - 1)} maior ` +
      `que a do ${siglaLegivel(maisRapido.tribunal)}`
  }
  return `${frase}.`
}

/** Variação das entradas entre o primeiro e o último ano completo do intervalo, por tribunal. */
export function fraseEntradas(pontos: PontoAno[], anoIncompleto: number | null): string {
  const porTribunal = new Map<string, PontoAno[]>()
  for (const p of pontos) {
    if (anoIncompleto != null && p.ano >= anoIncompleto) continue
    porTribunal.set(p.tribunal, [...(porTribunal.get(p.tribunal) ?? []), p])
  }
  const partes: string[] = []
  for (const [tribunal, serie] of porTribunal) {
    const ordenada = [...serie].sort((a, b) => a.ano - b.ano)
    const ini = ordenada[0]
    const fim = ordenada[ordenada.length - 1]
    if (!ini || !fim || ini.ano === fim.ano || ini.n_processos === 0) continue
    const variacao = fim.n_processos / ini.n_processos - 1
    const verbo = variacao >= 0 ? 'cresceram' : 'caíram'
    partes.push(
      `no ${siglaLegivel(tribunal)} as entradas ${verbo} ${formatarPercentual(Math.abs(variacao))} de ${ini.ano} a ${fim.ano}`,
    )
  }
  if (partes.length === 0) return ''
  const texto = listar(partes)
  return `${texto.charAt(0).toUpperCase()}${texto.slice(1)}.`
}

/** Ano em que cada tribunal passou de 90% de processos eletrônicos (se passou). */
export function fraseEletronico(pontos: ParticipacaoAno[], limiar = 0.9): string {
  const porTribunal = new Map<string, ParticipacaoAno[]>()
  for (const p of pontos) porTribunal.set(p.tribunal, [...(porTribunal.get(p.tribunal) ?? []), p])
  const partes: string[] = []
  for (const [tribunal, serie] of porTribunal) {
    const ordenada = [...serie].sort((a, b) => a.ano - b.ano)
    const marco = ordenada.find((p) => p.participacao >= limiar)
    partes.push(
      marco
        ? `o ${siglaLegivel(tribunal)} passou de ${formatarPercentual(limiar)} em ${marco.ano}`
        : `o ${siglaLegivel(tribunal)} não chegou a ${formatarPercentual(limiar)} no período`,
    )
  }
  if (partes.length === 0) return ''
  return `Entre os processos que informam o formato, ${listar(partes)}.`
}
