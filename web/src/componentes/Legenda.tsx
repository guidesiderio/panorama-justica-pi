import { siglaLegivel } from '../lib/formato'
import type { Paleta } from '../lib/tema'
import type { Sigla } from '../lib/tipos'

export function Legenda({ tribunais, paleta, tracejado }: { tribunais: Sigla[]; paleta: Paleta; tracejado?: string }) {
  return (
    <ul className="legenda" aria-label="Legenda">
      {tribunais.map((t) => (
        <li key={t}>
          <span className="amostra" style={{ background: paleta.tribunal(t) }} aria-hidden="true" />
          {siglaLegivel(t)}
        </li>
      ))}
      {tracejado && (
        <li>
          <span className="amostra amostra-tracejada" aria-hidden="true" />
          {tracejado}
        </li>
      )}
    </ul>
  )
}
