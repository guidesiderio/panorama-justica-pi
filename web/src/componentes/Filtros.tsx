import { useState } from 'react'
import type { OpcaoClasse } from '../lib/dados'
import { encurtar } from '../lib/plot'
import { nomeGrau, siglaLegivel } from '../lib/formato'
import type { Paleta } from '../lib/tema'
import type { Filtros as TipoFiltros, Sigla, Tribunal } from '../lib/tipos'

interface Props {
  filtros: TipoFiltros
  setFiltros: (f: TipoFiltros) => void
  iniciais: TipoFiltros
  tribunais: Tribunal[]
  graus: string[]
  classes: OpcaoClasse[]
  anos: number[]
  paleta: Paleta
}

export function Filtros({ filtros, setFiltros, iniciais, tribunais, graus, classes, anos, paleta }: Props) {
  const [copiado, setCopiado] = useState(false)

  const alternarTribunal = (sigla: Sigla) => {
    const marcado = filtros.tribunais.includes(sigla)
    if (marcado && filtros.tribunais.length === 1) return // sempre ao menos um
    const tribunaisNovos = marcado ? filtros.tribunais.filter((t) => t !== sigla) : [...filtros.tribunais, sigla]
    setFiltros({ ...filtros, tribunais: iniciais.tribunais.filter((t) => tribunaisNovos.includes(t)) })
  }

  const copiarLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setCopiado(true)
      window.setTimeout(() => setCopiado(false), 2000)
    } catch {
      setCopiado(false)
    }
  }

  const alterado = JSON.stringify(filtros) !== JSON.stringify(iniciais)

  return (
    <form className="filtros" aria-label="Filtros do painel" onSubmit={(e) => e.preventDefault()}>
      <fieldset className="filtro-tribunais">
        <legend>Tribunais</legend>
        <div className="chips">
          {tribunais.map((t) => {
            const ativo = filtros.tribunais.includes(t.sigla)
            return (
              <button
                key={t.sigla}
                type="button"
                className="chip"
                aria-pressed={ativo}
                title={t.nome}
                onClick={() => alternarTribunal(t.sigla)}
              >
                <span className="amostra" style={{ background: paleta.tribunal(t.sigla) }} aria-hidden="true" />
                {siglaLegivel(t.sigla)}
              </button>
            )
          })}
        </div>
      </fieldset>

      <label className="campo">
        <span>Grau</span>
        <select
          value={filtros.grau ?? ''}
          onChange={(e) => setFiltros({ ...filtros, grau: e.target.value || null })}
        >
          <option value="">Todos os graus</option>
          {graus.map((g) => (
            <option key={g} value={g}>
              {nomeGrau(g)}
            </option>
          ))}
        </select>
      </label>

      <label className="campo campo-largo">
        <span>Classe</span>
        <select
          value={filtros.classe ?? ''}
          onChange={(e) => setFiltros({ ...filtros, classe: e.target.value ? Number(e.target.value) : null })}
        >
          <option value="">Todas as classes</option>
          {classes.map((c) => (
            <option key={c.codigo} value={c.codigo}>
              {encurtar(c.nome, 48)}
            </option>
          ))}
        </select>
      </label>

      <div className="campo campo-anos">
        <span id="rotulo-anos">Ajuizados de</span>
        <div className="anos" role="group" aria-labelledby="rotulo-anos">
          <select
            aria-label="Ano inicial"
            value={filtros.anoDe}
            onChange={(e) => {
              const anoDe = Number(e.target.value)
              setFiltros({ ...filtros, anoDe, anoAte: Math.max(anoDe, filtros.anoAte) })
            }}
          >
            {anos.map((a) => (
              <option key={a}>{a}</option>
            ))}
          </select>
          <span aria-hidden="true">a</span>
          <select
            aria-label="Ano final"
            value={filtros.anoAte}
            onChange={(e) => {
              const anoAte = Number(e.target.value)
              setFiltros({ ...filtros, anoAte, anoDe: Math.min(anoAte, filtros.anoDe) })
            }}
          >
            {anos.map((a) => (
              <option key={a}>{a}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="acoes">
        <button type="button" className="botao-texto" disabled={!alterado} onClick={() => setFiltros(iniciais)}>
          Limpar filtros
        </button>
        <button type="button" className="botao-texto" onClick={copiarLink}>
          <span aria-live="polite">{copiado ? 'Link copiado' : 'Copiar link'}</span>
        </button>
      </div>
    </form>
  )
}
