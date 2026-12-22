import { useEffect, useMemo, useState } from 'react'
import { Filtros } from './componentes/Filtros'
import { anosDisponiveis, carregarDados, classesDisponiveis, grausDisponiveis, ordenarTribunais } from './lib/dados'
import { anoIncompleto, escreverHash, filtrosIniciais, lerHash, normalizarFiltros, type Pagina } from './lib/estado'
import { formatarData, formatarNumero } from './lib/formato'
import { paleta as criarPaleta, useTema, type PreferenciaTema } from './lib/tema'
import { avisoDadosDemonstracao } from './lib/textos'
import type { Dados, Filtros as TipoFiltros } from './lib/tipos'
import { SecaoDuracao } from './secoes/SecaoDuracao'
import { SecaoEletronico } from './secoes/SecaoEletronico'
import { SecaoEntradas } from './secoes/SecaoEntradas'
import { SecaoOrgaos } from './secoes/SecaoOrgaos'
import { Sobre } from './secoes/Sobre'

type Estado = { tipo: 'carregando' } | { tipo: 'erro'; mensagem: string } | { tipo: 'pronto'; dados: Dados }

export function App() {
  const [estado, setEstado] = useState<Estado>({ tipo: 'carregando' })
  const { preferencia, setPreferencia, modo } = useTema()
  const paleta = useMemo(() => criarPaleta(modo), [modo])

  useEffect(() => {
    carregarDados(import.meta.env.BASE_URL)
      .then((dados) => setEstado({ tipo: 'pronto', dados }))
      .catch((e: unknown) => setEstado({ tipo: 'erro', mensagem: e instanceof Error ? e.message : String(e) }))
  }, [])

  return (
    <div className="pagina">
      {estado.tipo !== 'pronto' && <Cabecalho preferencia={preferencia} setPreferencia={setPreferencia} />}
      {estado.tipo === 'carregando' && <p className="estado">Carregando os dados…</p>}
      {estado.tipo === 'erro' && (
        <p className="estado estado-erro" role="alert">
          {estado.mensagem}
        </p>
      )}
      {estado.tipo === 'pronto' && (
        <Painel dados={estado.dados} paleta={paleta} preferencia={preferencia} setPreferencia={setPreferencia} />
      )}
    </div>
  )
}

interface PropsTema {
  preferencia: PreferenciaTema
  setPreferencia: (p: PreferenciaTema) => void
}

function Cabecalho({
  preferencia,
  setPreferencia,
  linkPainel = '#/',
  linkSobre = '#/sobre',
}: PropsTema & { linkPainel?: string; linkSobre?: string }) {
  const opcoes: { valor: PreferenciaTema; rotulo: string }[] = [
    { valor: 'auto', rotulo: 'Auto' },
    { valor: 'claro', rotulo: 'Claro' },
    { valor: 'escuro', rotulo: 'Escuro' },
  ]
  return (
    <div className="faixa-topo">
      <a className="marca" href={linkPainel}>
        Panorama da Justiça do Piauí
      </a>
      <nav aria-label="Páginas">
        <a href={linkPainel}>Painel</a>
        <a href={linkSobre}>Sobre os dados</a>
      </nav>
      <div className="segmentado segmentado-pequeno" role="group" aria-label="Tema">
        {opcoes.map((o) => (
          <button key={o.valor} type="button" aria-pressed={preferencia === o.valor} onClick={() => setPreferencia(o.valor)}>
            {o.rotulo}
          </button>
        ))}
      </div>
    </div>
  )
}

function Painel({
  dados,
  paleta,
  preferencia,
  setPreferencia,
}: PropsTema & { dados: Dados; paleta: ReturnType<typeof criarPaleta> }) {
  const iniciais = useMemo(() => filtrosIniciais(dados), [dados])
  const anos = useMemo(() => anosDisponiveis(dados.entradas), [dados.entradas])
  const graus = useMemo(() => grausDisponiveis(dados.entradas), [dados.entradas])
  const validos = useMemo(
    () => ({
      tribunais: iniciais.tribunais,
      anos,
      graus,
      classes: classesDisponiveis(dados.duracao).map((c) => c.codigo),
    }),
    [iniciais.tribunais, anos, graus, dados.duracao],
  )
  const classesDoRecorte = (f: TipoFiltros) => classesDisponiveis(dados.duracao, { tribunais: f.tribunais, grau: f.grau })
  const incompleto = anoIncompleto(dados.meta)

  const daUrl = (): { pagina: Pagina; filtros: TipoFiltros } => {
    const rota = lerHash(window.location.hash, validos)
    const filtros = { ...iniciais, ...rota.filtros }
    return { pagina: rota.pagina, filtros: normalizarFiltros(filtros, classesDoRecorte(filtros).map((c) => c.codigo)) }
  }
  const [rota, setRota] = useState(daUrl)
  const { pagina, filtros } = rota
  const classes = useMemo(
    () => classesDisponiveis(dados.duracao, { tribunais: filtros.tribunais, grau: filtros.grau }),
    [dados.duracao, filtros.tribunais, filtros.grau],
  )

  useEffect(() => {
    const aoMudar = () => setRota(daUrl())
    window.addEventListener('hashchange', aoMudar)
    return () => window.removeEventListener('hashchange', aoMudar)
    // daUrl depende só de iniciais e validos, que não mudam depois da carga
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [iniciais, validos])

  useEffect(() => {
    if (pagina === 'sobre') window.scrollTo({ top: 0 })
  }, [pagina])

  const setFiltros = (novos: TipoFiltros) => {
    const f = normalizarFiltros(novos, classesDoRecorte(novos).map((c) => c.codigo))
    setRota({ pagina, filtros: f })
    const hash = escreverHash(pagina, f, iniciais)
    window.history.replaceState(null, '', hash === '#/' ? window.location.pathname : hash)
  }

  const total = dados.meta.qualidade.reduce((s, q) => s + q.processos, 0)
  const nomes = ordenarTribunais(dados.meta.tribunais.map((t) => t.sigla))

  const linkPainel = escreverHash('painel', filtros, iniciais)
  const linkSobre = escreverHash('sobre', filtros, iniciais)
  const avisoDemo = avisoDadosDemonstracao(dados.meta.dados_sinteticos)

  return (
    <>
      <Cabecalho
        preferencia={preferencia}
        setPreferencia={setPreferencia}
        linkPainel={linkPainel}
        linkSobre={linkSobre}
      />
      <header className="manchete">
        <p className="sobretitulo">
          Edição de {formatarData(dados.meta.gerado_em)} · {formatarNumero(total)} processos na amostra · fonte: DataJud/CNJ
        </p>
        <h1>
          Quanto tempo a Justiça <em>do Piauí</em> leva para terminar um processo?
        </h1>
        <p className="subtitulo">
          Metadados públicos de processos do TJ-PI, comparados aos vizinhos{' '}
          {nomes
            .filter((s) => s !== 'TJPI')
            .map((s) => s.replace(/^TJ/, 'TJ-'))
            .join(' e ')}
          : duração até a baixa, o que entra, onde se concentra e quanto já é eletrônico.
        </p>
        {avisoDemo && (
          <div className="carimbo" role="note">
            <span className="carimbo-selo">Dados de exemplo</span>
            <p>
              {avisoDemo}
              {pagina !== 'sobre' && (
                <>
                  {' '}
                  <a href={linkSobre}>Sobre os dados</a>.
                </>
              )}
            </p>
          </div>
        )}
      </header>

      {pagina === 'sobre' ? (
        <main id="conteudo">
          <Sobre meta={dados.meta} />
        </main>
      ) : (
        <>
          <Filtros
            filtros={filtros}
            setFiltros={setFiltros}
            iniciais={iniciais}
            tribunais={nomes.map((s) => dados.meta.tribunais.find((t) => t.sigla === s)!)}
            graus={graus}
            classes={classes}
            anos={anos}
            paleta={paleta}
          />
          <main id="conteudo">
            <SecaoDuracao
              dados={dados}
              filtros={filtros}
              paleta={paleta}
              anoIncompleto={incompleto}
              anosTodos={[iniciais.anoDe, iniciais.anoAte]}
            />
            <SecaoEntradas dados={dados} filtros={filtros} paleta={paleta} anoIncompleto={incompleto} />
            <SecaoOrgaos dados={dados} filtros={filtros} paleta={paleta} />
            <SecaoEletronico dados={dados} filtros={filtros} paleta={paleta} />
          </main>
        </>
      )}

      <footer className="rodape">
        <p>
          Projeto pessoal de portfólio em engenharia de dados. Pipeline em Python, DuckDB e Parquet; painel em React e
          Observable Plot. Dados da <a href="https://datajud-wiki.cnj.jus.br/api-publica/">API Pública do DataJud</a>{' '}
          (CNJ). <a href={linkSobre}>Como os números foram calculados</a>.
        </p>
      </footer>
    </>
  )
}
