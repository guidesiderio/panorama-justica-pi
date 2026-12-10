import type { ReactNode } from 'react'

interface Props {
  id: string
  numero: number
  titulo: string
  pergunta: string
  children: ReactNode
}

/** Seção numerada como parágrafo de lei: "§ 1". */
export function Secao({ id, numero, titulo, pergunta, children }: Props) {
  return (
    <section id={id} className="secao" aria-labelledby={`${id}-titulo`}>
      <header className="secao-cabecalho">
        <span className="paragrafo" aria-hidden="true">
          §&thinsp;{numero}
        </span>
        <div>
          <h2 id={`${id}-titulo`}>{titulo}</h2>
          <p className="pergunta">{pergunta}</p>
        </div>
      </header>
      {children}
    </section>
  )
}

/** Bloco de um gráfico: título descritivo, texto, gráfico e nota. */
export function Bloco({
  titulo,
  texto,
  nota,
  children,
}: {
  titulo: string
  texto?: ReactNode
  nota?: ReactNode
  children: ReactNode
}) {
  return (
    <article className="bloco">
      <h3>{titulo}</h3>
      {texto && <p className="bloco-texto">{texto}</p>}
      {children}
      {nota && <p className="nota">{nota}</p>}
    </article>
  )
}
