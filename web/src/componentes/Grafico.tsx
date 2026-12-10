import { useEffect, useRef, useState } from 'react'

interface Props {
  /** Monta o gráfico (Observable Plot) para a largura disponível. */
  construir: (largura: number) => Element | null
  /** Descrição curta para leitores de tela; os números ficam na tabela ao lado. */
  rotulo: string
  /** Altura mínima reservada antes de medir, para a página não pular. */
  alturaMinima?: number
}

/** Envolve um gráfico do Observable Plot e o redesenha quando a largura ou os dados mudam. */
export function Grafico({ construir, rotulo, alturaMinima = 240 }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const [largura, setLargura] = useState(0)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const medir = () => setLargura(Math.floor(el.getBoundingClientRect().width))
    medir()
    const observador = new ResizeObserver(medir)
    observador.observe(el)
    return () => observador.disconnect()
  }, [])

  useEffect(() => {
    const el = ref.current
    if (!el || largura <= 0) return
    const grafico = construir(largura)
    if (!grafico) return
    el.append(grafico)
    return () => grafico.remove()
  }, [construir, largura])

  return <div ref={ref} className="grafico" role="figure" aria-label={rotulo} style={{ minHeight: alturaMinima }} />
}
