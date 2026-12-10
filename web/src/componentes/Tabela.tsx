import type { ReactNode } from 'react'

export interface Coluna<T> {
  titulo: string
  valor: (linha: T) => ReactNode
  numerica?: boolean
}

interface Props<T> {
  linhas: T[]
  colunas: Coluna<T>[]
  chave: (linha: T, i: number) => string
  legenda?: string
}

/** Tabela recolhível com os números de um gráfico (acessibilidade e conferência). */
export function TabelaDados<T>({ linhas, colunas, chave, legenda = 'Ver os números em tabela' }: Props<T>) {
  return (
    <details className="tabela-dados">
      <summary>{legenda}</summary>
      <div className="tabela-rolagem">
        <table>
          <thead>
            <tr>
              {colunas.map((c) => (
                <th key={c.titulo} scope="col" className={c.numerica ? 'num' : undefined}>
                  {c.titulo}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {linhas.map((l, i) => (
              <tr key={chave(l, i)}>
                {colunas.map((c) => (
                  <td key={c.titulo} className={c.numerica ? 'num' : undefined}>
                    {c.valor(l)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
