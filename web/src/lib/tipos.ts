// Formato dos JSON gerados por `uv run panorama exportar` (src/panorama_justica/exportacao.py).

export type Sigla = string // "TJPI", "TJMA", "TJCE"

export interface Tribunal {
  sigla: Sigla
  nome: string
}

export interface Qualidade {
  tribunal: Sigla
  documentos_bronze: number
  documentos_sem_numero: number
  duplicados_descartados: number
  processos: number
  sem_data_ajuizamento: number
  sem_movimentos: number
  sem_assunto: number
  sem_classe: number
  sem_orgao: number
  baixados: number
  primeiro_ajuizamento: string | null
  ultimo_ajuizamento: string | null
  ultima_atualizacao: string | null
}

export interface Coleta {
  tribunal: Sigla
  coleta_id: string
  documentos: number
  primeira_gravacao: string | null
  ultima_gravacao: string | null
}

export interface Meta {
  gerado_em: string
  dados_sinteticos: boolean
  ano_inicial: number
  tribunais: Tribunal[]
  qualidade: Qualidade[]
  coletas: Coleta[]
  movimentos_baixa: { codigo: number; descricao: string }[]
}

export type Recorte =
  | 'tribunal'
  | 'tribunal+grau'
  | 'tribunal+classe'
  | 'tribunal+ano'
  | 'tribunal+grau+classe'
  | 'tribunal+grau+ano'

export interface Duracao {
  recorte: Recorte
  tribunal: Sigla
  grau: string | null
  classe_codigo: number | null
  classe_nome: string | null
  ano_ajuizamento: number | null
  n_processos: number
  n_baixados: number
  taxa_baixa: number | null
  mediana_dias_baixa: number | null
  p25_dias_baixa: number | null
  p75_dias_baixa: number | null
  media_dias_baixa: number | null
  n_pendentes_com_idade: number
  mediana_idade_pendentes: number | null
}

export interface Entrada {
  tribunal: Sigla
  ano: number
  grau: string
  n_processos: number
}

export interface ContagemAno {
  tribunal: Sigla
  ano: number
  codigo: number
  nome: string | null
  n_processos: number
}

export interface Orgao {
  tribunal: Sigla
  codigo: number
  nome: string | null
  municipio_ibge: number | null
  n_processos: number
  n_baixados: number
  n_pendentes: number
  taxa_baixa: number | null
  mediana_dias_baixa: number | null
  mediana_idade_pendentes: number | null
  primeiro_ano: number | null
  ultimo_ano: number | null
}

export interface FormatoSistema {
  tribunal: Sigla
  ano: number
  formato: string | null
  sistema: string | null
  n_processos: number
}

export interface Dados {
  meta: Meta
  duracao: Duracao[]
  entradas: Entrada[]
  classesAno: ContagemAno[]
  assuntosAno: ContagemAno[]
  orgaos: Orgao[]
  formatoSistema: FormatoSistema[]
}

/** Filtros globais do painel. `grau` e `classe` nulos significam "todos". */
export interface Filtros {
  tribunais: Sigla[]
  grau: string | null
  classe: number | null
  anoDe: number
  anoAte: number
}
