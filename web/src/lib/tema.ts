// Tema claro/escuro e paleta dos gráficos.
// A paleta dos tribunais foi validada (CVD e visão normal, todos os pares) contra as superfícies
// abaixo com o validador da skill dataviz; ver docs/DECISOES.md. No modo claro, laranja e
// verde-água ficam abaixo de 3:1 de contraste: por isso todo gráfico tem rótulo direto ou tabela.

import { useCallback, useEffect, useState } from 'react'
import type { Sigla } from './tipos'

export type PreferenciaTema = 'auto' | 'claro' | 'escuro'
export type ModoTema = 'claro' | 'escuro'

export interface Paleta {
  modo: ModoTema
  superficie: string
  tinta: string
  tintaSecundaria: string
  grade: string
  eixo: string
  /** Cor de identidade de cada tribunal (segue a entidade, nunca a posição). */
  tribunal: (sigla: Sigla) => string
  /** Rampa sequencial de um só matiz para o tribunal (do fundo até a cor forte). */
  rampa: (sigla: Sigla) => [string, string]
}

const CORES: Record<ModoTema, Record<string, { cor: string; rampa: [string, string] }>> = {
  claro: {
    TJPI: { cor: '#f47230', rampa: ['#fbeee4', '#9a3a0e'] },
    TJMA: { cor: '#257de0', rampa: ['#e9f1fb', '#0e3d7e'] },
    TJCE: { cor: '#00b894', rampa: ['#e4f6f0', '#00604c'] },
  },
  escuro: {
    TJPI: { cor: '#e76624', rampa: ['#2b221c', '#f7a37a'] },
    TJMA: { cor: '#338ced', rampa: ['#1d2530', '#84b9f3'] },
    TJCE: { cor: '#00a888', rampa: ['#18281f', '#5fd9bb'] },
  },
}

const NEUTRA: Record<ModoTema, { cor: string; rampa: [string, string] }> = {
  claro: { cor: '#6b6358', rampa: ['#f1ece3', '#3b352d'] },
  escuro: { cor: '#a39a8c', rampa: ['#26231e', '#e6dfd2'] },
}

export function paleta(modo: ModoTema): Paleta {
  const base =
    modo === 'claro'
      ? { superficie: '#fbf8f2', tinta: '#1d1a15', tintaSecundaria: '#6b6358', grade: '#e8e1d4', eixo: '#c4b9a6' }
      : { superficie: '#1c1a16', tinta: '#efe9de', tintaSecundaria: '#a39a8c', grade: '#2f2b25', eixo: '#4a443b' }
  return {
    modo,
    ...base,
    tribunal: (s) => (CORES[modo][s] ?? NEUTRA[modo]).cor,
    rampa: (s) => (CORES[modo][s] ?? NEUTRA[modo]).rampa,
  }
}

const CHAVE = 'panorama-tema'

function lerPreferencia(): PreferenciaTema {
  try {
    const v = localStorage.getItem(CHAVE)
    return v === 'claro' || v === 'escuro' ? v : 'auto'
  } catch {
    return 'auto'
  }
}

function sistemaEscuro(): boolean {
  return typeof matchMedia === 'function' && matchMedia('(prefers-color-scheme: dark)').matches
}

/** Preferência do visitante (guardada no navegador) e o modo efetivo. */
export function useTema() {
  const [preferencia, setPreferenciaEstado] = useState<PreferenciaTema>(lerPreferencia)
  const [escuroSistema, setEscuroSistema] = useState(sistemaEscuro)

  useEffect(() => {
    if (typeof matchMedia !== 'function') return
    const mq = matchMedia('(prefers-color-scheme: dark)')
    const ouvir = (e: MediaQueryListEvent) => setEscuroSistema(e.matches)
    mq.addEventListener('change', ouvir)
    return () => mq.removeEventListener('change', ouvir)
  }, [])

  const modo: ModoTema = preferencia === 'auto' ? (escuroSistema ? 'escuro' : 'claro') : preferencia

  useEffect(() => {
    const raiz = document.documentElement
    if (preferencia === 'auto') raiz.removeAttribute('data-theme')
    else raiz.setAttribute('data-theme', preferencia === 'escuro' ? 'dark' : 'light')
  }, [preferencia])

  const setPreferencia = useCallback((p: PreferenciaTema) => {
    setPreferenciaEstado(p)
    try {
      if (p === 'auto') localStorage.removeItem(CHAVE)
      else localStorage.setItem(CHAVE, p)
    } catch {
      // armazenamento indisponível (aba anônima etc.): vale só nesta visita
    }
  }, [])

  return { preferencia, setPreferencia, modo }
}
