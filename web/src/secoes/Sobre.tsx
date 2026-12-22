import { TabelaDados } from '../componentes/Tabela'
import { formatarData, formatarNumero, formatarPercentual, siglaLegivel } from '../lib/formato'
import { notaEdicaoDemonstracao } from '../lib/textos'
import type { Meta } from '../lib/tipos'

export function Sobre({ meta }: { meta: Meta }) {
  const total = meta.qualidade.reduce((s, q) => s + q.processos, 0)
  const notaDemo = notaEdicaoDemonstracao(meta.dados_sinteticos)
  return (
    <article className="sobre">
      <header className="secao-cabecalho">
        <span className="paragrafo" aria-hidden="true">
          §&thinsp;0
        </span>
        <div>
          <h2>Sobre os dados</h2>
          <p className="pergunta">De onde vêm os números, como foram tratados e o que eles não dizem.</p>
        </div>
      </header>

      <div className="sobre-colunas">
        <section>
          <h3>Fonte</h3>
          <p>
            A <a href="https://datajud-wiki.cnj.jus.br/api-publica/">API Pública do DataJud</a>, do Conselho Nacional de
            Justiça, publica os metadados dos processos enviados pelos tribunais: número, classe, assuntos, órgão
            julgador, grau, formato, sistema e a lista de movimentos com datas. Não há partes nem conteúdo das peças.
          </p>
          <p>
            Classes, assuntos e movimentos seguem as{' '}
            <a href="https://www.cnj.jus.br/sgt/consulta_publica_classes.php">Tabelas Processuais Unificadas (TPU)</a>{' '}
            do CNJ.
          </p>

          <h3>Como foi feito</h3>
          <ol className="etapas">
            <li>
              <strong>Coleta</strong> em Python: consultas paginadas com <code>search_after</code>, novas tentativas
              com espera crescente, intervalo mínimo entre requisições e ponto de retomada.
            </li>
            <li>
              <strong>Bronze</strong>: cada documento guardado inteiro em Parquet, particionado por tribunal e ano.
            </li>
            <li>
              <strong>Silver</strong> no DuckDB: datas validadas, número do processo normalizado, uma linha por
              processo e grau (fica o documento atualizado por último).
            </li>
            <li>
              <strong>Gold</strong>: medianas e quartis de duração em cada recorte, contagens por ano, classe, assunto
              e órgão.
            </li>
            <li>
              <strong>Exportação</strong> em JSON pequenos, lidos por este painel estático.
            </li>
          </ol>

          <h3>O que conta como “baixado”</h3>
          <p>
            Um processo é baixado quando tem um destes movimentos em data igual ou posterior ao ajuizamento (vale o
            primeiro). A duração vai do ajuizamento até ele.
          </p>
          <ul className="codigos">
            {meta.movimentos_baixa.map((m) => (
              <li key={m.codigo}>
                <code>TPU {m.codigo}</code> {m.descricao}
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h3>Limitações</h3>
          <ul className="limitacoes">
            <li>
              <strong>Amostra, não o total.</strong> Com dados reais, a atualização mensal sorteia uma amostra aleatória
              simples, com semente fixa (2026), de até 50.000 processos por tribunal, ajuizados desde 01/01/2015.
              Processos em sigilo não estão na API Pública e ficam fora do sorteio. Como o limite é igual para todos,
              o tamanho da amostra não mostra qual tribunal recebe mais processos, e diferenças pequenas podem ser
              acaso do sorteio.
              {meta.dados_sinteticos && ' Os números desta edição são sintéticos e não vieram desse sorteio.'}
            </li>
            <li>
              <strong>Pendentes ficam de fora da duração.</strong> A mediana usa só processos baixados; nos anos
              recentes isso favorece os rápidos. A idade dos pendentes aparece à parte.
            </li>
            <li>
              <strong>Qualidade do envio.</strong> O DataJud reflete o que cada tribunal envia: movimentos faltando,
              datas inválidas ou códigos locais mudam os números de um tribunal para outro.
            </li>
            <li>
              <strong>Mesmo processo, vários graus.</strong> Um processo que sobe ao 2º grau conta uma vez em cada
              grau.
            </li>
            <li>
              <strong>Formato e sistema</strong> são os do momento da coleta, não os do ajuizamento.
            </li>
          </ul>

          <h3>Esta edição</h3>
          <p>
            Gerada em {formatarData(meta.gerado_em)}, com {formatarNumero(total)} processos de{' '}
            {meta.tribunais.length} tribunais, ajuizados de {meta.ano_inicial} em diante.
            {notaDemo && (
              <>
                {' '}
                <strong>{notaDemo}</strong>
              </>
            )}
          </p>
        </section>
      </div>

      <TabelaDados
        legenda="Qualidade dos dados por tribunal"
        linhas={meta.qualidade}
        chave={(q) => q.tribunal}
        colunas={[
          { titulo: 'Tribunal', valor: (q) => siglaLegivel(q.tribunal) },
          { titulo: 'Documentos coletados', valor: (q) => formatarNumero(q.documentos_bronze), numerica: true },
          { titulo: 'Duplicados descartados', valor: (q) => formatarNumero(q.duplicados_descartados), numerica: true },
          { titulo: 'Processos', valor: (q) => formatarNumero(q.processos), numerica: true },
          { titulo: 'Baixados', valor: (q) => formatarPercentual(q.baixados / (q.processos || 1)), numerica: true },
          { titulo: 'Sem data de ajuizamento', valor: (q) => formatarNumero(q.sem_data_ajuizamento), numerica: true },
          { titulo: 'Sem movimentos', valor: (q) => formatarNumero(q.sem_movimentos), numerica: true },
          { titulo: 'Sem assunto', valor: (q) => formatarNumero(q.sem_assunto), numerica: true },
          { titulo: 'Ajuizamentos de', valor: (q) => formatarData(q.primeiro_ajuizamento) },
          { titulo: 'até', valor: (q) => formatarData(q.ultimo_ajuizamento) },
        ]}
      />
      <TabelaDados
        legenda="Coletas usadas"
        linhas={meta.coletas}
        chave={(c) => `${c.tribunal}-${c.coleta_id}`}
        colunas={[
          { titulo: 'Tribunal', valor: (c) => siglaLegivel(c.tribunal) },
          { titulo: 'Coleta', valor: (c) => <code>{c.coleta_id}</code> },
          { titulo: 'Documentos', valor: (c) => formatarNumero(c.documentos), numerica: true },
          { titulo: 'Início', valor: (c) => formatarData(c.primeira_gravacao) },
          { titulo: 'Fim', valor: (c) => formatarData(c.ultima_gravacao) },
        ]}
      />
    </article>
  )
}
