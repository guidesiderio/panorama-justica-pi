"""Roda os SQL versionados em ``sql/`` (bronze → silver → gold) no DuckDB."""

from __future__ import annotations

import logging
import os
import re
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb

from panorama_justica.config import DIR_SQL

log = logging.getLogger(__name__)

_MARCADOR = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


def _literal_texto(valor: str) -> str:
    return "'" + valor.replace("'", "''") + "'"


def renderizar_sql(sql: str, parametros: dict[str, str]) -> str:
    """Troca os marcadores ``{{nome}}`` pelos literais SQL já prontos em ``parametros``.

    Falha se o SQL usar um marcador sem valor, para não rodar SQL pela metade.
    """

    def trocar(achado: re.Match[str]) -> str:
        nome = achado.group(1)
        if nome not in parametros:
            raise KeyError(f"Marcador sem valor no SQL: {{{{{nome}}}}}")
        return parametros[nome]

    return _MARCADOR.sub(trocar, sql)


def arquivos_sql(diretorio: Path = DIR_SQL) -> list[Path]:
    """Arquivos ``NN_nome.sql`` em ordem de execução."""
    return sorted(p for p in diretorio.glob("*.sql") if re.match(r"^\d{2}_", p.name))


def tabelas_geradas(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Quantidade de linhas de cada tabela das camadas silver e gold."""
    nomes = con.execute(
        """
        SELECT table_schema || '.' || table_name
        FROM information_schema.tables
        WHERE table_schema IN ('silver', 'gold') AND table_type = 'BASE TABLE'
        ORDER BY table_schema DESC, table_name
        """
    ).fetchall()
    contagens = {}
    for (nome,) in nomes:
        linha = con.execute(f"SELECT count(*) FROM {nome}").fetchone()
        contagens[nome] = linha[0] if linha else 0
    return contagens


def transformar(
    bronze: Path,
    banco: Path,
    *,
    data_referencia: date | None = None,
    diretorio_sql: Path = DIR_SQL,
) -> dict[str, int]:
    """Recria silver e gold a partir dos Parquet da bronze.

    A carga é feita num arquivo temporário que só substitui ``banco`` no fim, então uma
    falha no meio não deixa o banco pela metade. ``data_referencia`` (padrão: hoje, UTC)
    é o teto para datas válidas; fixá-la torna o resultado reprodutível.
    """
    arquivos = sorted(bronze.resolve().rglob("*.parquet"))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum Parquet na bronze em {bronze}; rode a coleta antes")
    referencia = data_referencia or datetime.now(UTC).date()
    parametros = {
        "arquivos_bronze": "[" + ", ".join(_literal_texto(a.as_posix()) for a in arquivos) + "]",
        "data_referencia": f"DATE '{referencia.isoformat()}'",
    }
    banco.parent.mkdir(parents=True, exist_ok=True)
    temporario = banco.with_name(banco.name + ".tmp")
    for resto in (temporario, temporario.with_name(temporario.name + ".wal")):
        resto.unlink(missing_ok=True)

    with duckdb.connect(str(temporario)) as con:
        for arquivo in arquivos_sql(diretorio_sql):
            log.info("rodando %s", arquivo.name)
            sql = renderizar_sql(arquivo.read_text(encoding="utf-8"), parametros)
            con.execute(sql)
        contagens = tabelas_geradas(con)
        con.execute("CHECKPOINT")
    # Um .wal antigo do banco anterior não combina com o arquivo novo e impediria a abertura.
    banco.with_name(banco.name + ".wal").unlink(missing_ok=True)
    try:
        os.replace(temporario, banco)
    except PermissionError as exc:
        raise PermissionError(
            f"Não consegui substituir {banco}: o arquivo está aberto em outro programa "
            f"(notebook, CLI do DuckDB). Feche as conexões e rode de novo; a carga nova está "
            f"em {temporario}."
        ) from exc
    return contagens
