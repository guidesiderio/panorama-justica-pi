// Frases geradas a partir dos dados, para o texto de cada seção acompanhar os filtros.

import { diasPorExtenso, formatarDias, formatarPercentual, siglaLegivel } from './formato'
import type { Duracao, Filtros } from './tipos'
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

/** Variação das entradas na amostra entre o primeiro e o último ano completo do intervalo, por tribunal. */
export function fraseEntradas(pontos: PontoAno[], anoIncompleto: number | null): string {
  const porTribunal = new Map<string, PontoAno[]>()
  for (const p of pontos) {
    if (anoIncompleto != null && p.ano >= anoIncompleto) continue
    porTribunal.set(p.tribunal, [...(porTribunal.get(p.tribunal) ?? []), p])
  }
  const variacoes: { verbo: string; valor: string; periodo: string }[] = []
  for (const [tribunal, serie] of porTribunal) {
    const ordenada = [...serie].sort((a, b) => a.ano - b.ano)
    const ini = ordenada[0]
    const fim = ordenada[ordenada.length - 1]
    if (!ini || !fim || ini.ano === fim.ano || ini.n_processos === 0) continue
    const variacao = fim.n_processos / ini.n_processos - 1
    variacoes.push({
      verbo: variacao >= 0 ? 'cresceram' : 'caíram',
      valor: `${formatarPercentual(Math.abs(variacao))} no ${siglaLegivel(tribunal)}`,
      periodo: `de ${ini.ano} a ${fim.ano}`,
    })
  }
  if (variacoes.length === 0) return ''
  // Verbo e período iguais aos do tribunal vizinho aparecem uma vez só.
  const partes = variacoes.map(({ verbo, valor, periodo }, i) =>
    [
      verbo !== variacoes[i - 1]?.verbo && verbo,
      valor,
      periodo !== variacoes[i + 1]?.periodo && periodo,
    ]
      .filter(Boolean)
      .join(' '),
  )
  return `Na amostra, as entradas ${listar(partes)}.`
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

export type DimensaoFiltro = 'grau' | 'classe' | 'ano'

const NOMES_FILTRO: Record<DimensaoFiltro, string> = { grau: 'grau', classe: 'classe', ano: 'anos' }

/**
 * Aviso para quando o visitante escolheu um filtro que o gráfico não sabe dividir.
 * Só fala dos filtros realmente ativos; devolve null se nenhum se aplica.
 */
export function avisoFiltros(filtros: Filtros, naoSeAplica: DimensaoFiltro[], anosTodos?: [number, number]): string | null {
  const ativos = naoSeAplica.filter((d) => {
    if (d === 'grau') return filtros.grau != null
    if (d === 'classe') return filtros.classe != null
    return anosTodos != null && (filtros.anoDe !== anosTodos[0] || filtros.anoAte !== anosTodos[1])
  })
  if (ativos.length === 0) return null
  const nomes = listar(ativos.map((d) => NOMES_FILTRO[d]))
  return ativos.length === 1
    ? `O filtro de ${nomes} não se aplica a este gráfico, que usa todos os valores.`
    : `Os filtros de ${nomes} não se aplicam a este gráfico, que usa todos os valores.`
}

/** Aviso exibido no topo do painel quando a edição usa dados de demonstração. */
export function avisoDadosDemonstracao(sinteticos: boolean): string | null {
  if (!sinteticos) return null
  return (
    'Projeto de portfólio concluído com dados de demonstração: a chave pública do DataJud foi invalidada ' +
    'pelo CNJ, então os números são sintéticos no formato oficial, gerados pelo próprio pipeline. ' +
    'Eles não representam nenhum tribunal e não devem ser citados.'
  )
}

/** Complemento da seção "Esta edição" em "Sobre os dados" quando a edição é de demonstração. */
export function notaEdicaoDemonstracao(sinteticos: boolean): string | null {
  if (!sinteticos) return null
  return (
    'Edição de demonstração de um projeto concluído: os números são sintéticos e não representam nenhum ' +
    'tribunal. Com uma chave válida do DataJud, o mesmo pipeline gera os números reais.'
  )
}
