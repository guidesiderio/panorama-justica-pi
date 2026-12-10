"""Linha de comando do pipeline: ``uv run panorama <comando>``."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date
from pathlib import Path

from panorama_justica.cliente import ClienteDatajud, ErroDatajud, verificar_chave
from panorama_justica.coleta import coletar, montar_consulta
from panorama_justica.config import DIR_DADOS, TRIBUNAIS, Caminhos, obter_chave
from panorama_justica.perfil import perfil_markdown, perfilar

log = logging.getLogger("panorama")


def _data(texto: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"data inválida (use AAAA-MM-DD): {texto}") from exc


def _tribunais(texto: str) -> list[str]:
    siglas = [t.strip().lower() for t in texto.split(",") if t.strip()]
    if not siglas:
        raise argparse.ArgumentTypeError("informe ao menos um tribunal")
    return siglas


def cmd_amostra(args: argparse.Namespace, caminhos: Caminhos) -> int:
    """Primeiro passo: busca N processos e salva o JSON bruto da resposta."""
    with ClienteDatajud(obter_chave(), intervalo_minimo=args.intervalo) as cliente:
        resposta = cliente.buscar(args.tribunal, montar_consulta(tamanho=args.n, contar_total=True))
    caminhos.amostras.mkdir(parents=True, exist_ok=True)
    saida = caminhos.amostras / f"{args.tribunal}_{args.n}.json"
    saida.write_text(json.dumps(resposta, ensure_ascii=False, indent=2), encoding="utf-8")
    hits = resposta.get("hits", {}).get("hits", [])
    total = resposta.get("hits", {}).get("total", {})
    print(f"{len(hits)} documentos salvos em {saida} (total no índice: {total})")
    return 0


def cmd_perfil(args: argparse.Namespace, _: Caminhos) -> int:
    """Imprime em Markdown o perfil dos campos de uma amostra salva."""
    resposta = json.loads(Path(args.arquivo).read_text(encoding="utf-8"))
    documentos = [h["_source"] for h in resposta.get("hits", {}).get("hits", [])]
    print(perfil_markdown(perfilar(documentos), len(documentos)))
    return 0


def cmd_coletar(args: argparse.Namespace, caminhos: Caminhos) -> int:
    """Coleta paginada com checkpoint, um tribunal por vez."""
    codigo = 0
    with ClienteDatajud(obter_chave(), intervalo_minimo=args.intervalo) as cliente:
        for tribunal in args.tribunais:
            try:
                resultado = coletar(
                    cliente,
                    tribunal,
                    destino_bronze=caminhos.bronze,
                    dir_checkpoints=caminhos.checkpoints,
                    inicio=args.de,
                    fim=args.ate,
                    tamanho_pagina=args.tamanho_pagina,
                    max_documentos=args.max,
                    novos=args.novos,
                    atualizacao=args.atualizacao,
                    indexados_desde=args.indexados_desde,
                    recomecar=args.recomecar,
                    semente=args.aleatoria,
                )
            except (ErroDatajud, ValueError) as exc:
                log.error("%s: coleta interrompida: %s", tribunal, exc)
                codigo = 1
                continue
            situacao = "concluída" if resultado.concluida else "parcial (rode de novo para seguir)"
            print(
                f"{tribunal}: {resultado.coletados} documentos acumulados, "
                f"{resultado.paginas} páginas nesta execução, coleta {situacao}; "
                f"total estimado no recorte: {resultado.total_estimado}"
            )
    return codigo


# Códigos de saída de `verificar-chave`, usados pelo workflow de atualização mensal.
SAIDA_CHAVE = {"ok": 0, "erro": 1, "recusada": 3}


def cmd_verificar_chave(args: argparse.Namespace, _: Caminhos) -> int:
    """Testa se a API aceita a chave (sai com 0 se sim, 3 se recusada, 1 em outra falha)."""
    with ClienteDatajud(obter_chave(), intervalo_minimo=0, max_tentativas=2) as cliente:
        situacao, detalhe = verificar_chave(cliente, args.tribunal)
    print(detalhe)
    return SAIDA_CHAVE[situacao]


def cmd_transformar(args: argparse.Namespace, caminhos: Caminhos) -> int:
    """Roda os SQL de bronze, silver e gold no DuckDB."""
    from panorama_justica.transformacao import transformar

    try:
        contagens = transformar(caminhos.bronze, caminhos.banco, data_referencia=args.referencia)
    except (FileNotFoundError, PermissionError) as exc:
        log.error("%s", exc)
        return 1
    for tabela, linhas in contagens.items():
        print(f"{tabela}: {linhas} linhas")
    return 0


def cmd_exemplo(args: argparse.Namespace, caminhos: Caminhos) -> int:
    """Gera documentos sintéticos na bronze (para testar o pipeline sem a API)."""
    from panorama_justica.sintetico import gravar_exemplo

    referencia = args.referencia or date.today()
    total = gravar_exemplo(
        caminhos.bronze,
        tribunais=args.tribunais,
        quantidade=args.n,
        referencia=referencia,
        semente=args.semente,
    )
    print(f"{total} documentos sintéticos gravados em {caminhos.bronze}")
    return 0


def cmd_exportar(args: argparse.Namespace, caminhos: Caminhos) -> int:
    """Exporta a gold em JSON para o painel."""
    from panorama_justica.exportacao import DIR_EXPORTACAO, Cortes, exportar

    destino = args.destino or DIR_EXPORTACAO
    try:
        tamanhos = exportar(caminhos.banco, destino, Cortes(ano_inicial=args.ano_inicial))
    except FileNotFoundError as exc:
        log.error("%s", exc)
        return 1
    for nome, tamanho in tamanhos.items():
        print(f"{destino / nome}: {tamanho / 1024:.1f} KiB")
    return 0


def cmd_relatorio(args: argparse.Namespace, caminhos: Caminhos) -> int:
    """Gera o Markdown com os números da análise exploratória."""
    from panorama_justica.relatorio import ParametrosRelatorio, gerar_relatorio

    parametros = ParametrosRelatorio(ano_inicial=args.ano_inicial)
    try:
        texto = gerar_relatorio(caminhos.banco, parametros)
    except FileNotFoundError as exc:
        log.error("%s", exc)
        return 1
    if args.saida:
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(texto, encoding="utf-8")
        print(f"relatório gravado em {args.saida}")
    else:
        print(texto, end="")
    return 0


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="panorama", description="Pipeline do Panorama da Justiça do Piauí (DataJud/CNJ)"
    )
    parser.add_argument("--dados", type=Path, default=DIR_DADOS, help="diretório de dados")
    parser.add_argument("-v", "--verboso", action="store_true", help="log detalhado")
    sub = parser.add_subparsers(dest="comando", required=True)

    amostra = sub.add_parser("amostra", help="busca N processos e salva o JSON bruto")
    amostra.add_argument("--tribunal", default="tjpi", choices=sorted(TRIBUNAIS))
    amostra.add_argument("--n", type=int, default=100)
    amostra.add_argument("--intervalo", type=float, default=1.0)
    amostra.set_defaults(func=cmd_amostra)

    perfil = sub.add_parser("perfil", help="perfil dos campos de uma amostra salva")
    perfil.add_argument("arquivo", type=Path)
    perfil.set_defaults(func=cmd_perfil)

    col = sub.add_parser("coletar", help="coleta paginada para a camada bronze")
    col.add_argument("--tribunais", type=_tribunais, default=sorted(TRIBUNAIS))
    col.add_argument("--de", type=_data, help="ajuizamento a partir de (AAAA-MM-DD)")
    col.add_argument("--ate", type=_data, help="ajuizamento até (AAAA-MM-DD)")
    col.add_argument("--max", type=int, help="máximo de documentos por tribunal")
    col.add_argument(
        "--novos",
        type=int,
        help="máximo de documentos nesta execução (inclui cópias repetidas da reabertura)",
    )
    col.add_argument(
        "--atualizacao",
        action="store_true",
        help="coleta de atualização: só o que foi indexado recentemente, reaberta a cada execução",
    )
    col.add_argument(
        "--indexados-desde",
        type=_data,
        help="início da primeira atualização (padrão: 31 dias atrás), AAAA-MM-DD",
    )
    col.add_argument(
        "--aleatoria",
        type=int,
        metavar="SEMENTE",
        help="amostra aleatória reprodutível: ordena por random_score com esta semente "
        "(use com --max) em vez de @timestamp",
    )
    col.add_argument("--tamanho-pagina", type=int, default=1_000)
    col.add_argument("--intervalo", type=float, default=1.0, help="segundos entre requisições")
    col.add_argument("--recomecar", action="store_true", help="ignora o checkpoint")
    col.set_defaults(func=cmd_coletar)

    chave = sub.add_parser(
        "verificar-chave", help="testa se a API aceita a chave (código de saída)"
    )
    chave.add_argument("--tribunal", default="tjpi", choices=sorted(TRIBUNAIS))
    chave.set_defaults(func=cmd_verificar_chave)

    trans = sub.add_parser("transformar", help="gera silver e gold no DuckDB")
    trans.add_argument(
        "--referencia", type=_data, help="teto para datas válidas (padrão: hoje), AAAA-MM-DD"
    )
    trans.set_defaults(func=cmd_transformar)

    exemplo = sub.add_parser(
        "exemplo", help="gera dados sintéticos na bronze (use com --dados data/exemplo)"
    )
    exemplo.add_argument("--tribunais", type=_tribunais, default=sorted(TRIBUNAIS))
    exemplo.add_argument("--n", type=int, default=20_000, help="documentos por tribunal")
    exemplo.add_argument("--semente", type=int, default=42)
    exemplo.add_argument("--referencia", type=_data, help="data de referência (padrão: hoje)")
    exemplo.set_defaults(func=cmd_exemplo)

    exp = sub.add_parser("exportar", help="exporta a gold em JSON para o painel")
    exp.add_argument("--destino", type=Path, help="pasta de saída (padrão: web/public/dados)")
    exp.add_argument("--ano-inicial", type=int, default=2015)
    exp.set_defaults(func=cmd_exportar)

    rel = sub.add_parser("relatorio", help="números da análise exploratória em Markdown")
    rel.add_argument("--saida", type=Path, help="arquivo .md (padrão: imprime na tela)")
    rel.add_argument("--ano-inicial", type=int, default=2015)
    rel.set_defaults(func=cmd_relatorio)
    return parser


def main(argv: list[str] | None = None) -> int:
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8")  # console do Windows usa cp1252
    args = criar_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verboso else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    return args.func(args, Caminhos(args.dados))


if __name__ == "__main__":
    raise SystemExit(main())
