"""Exporta os marts do DuckDB para CSVs consumidos pelo dashboard.

Contrato warehouse -> visualização (ADR 0001): o dashboard nunca acessa
o DuckDB; ele lê os arquivos em ``dashboard/src/data/``.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

from radar_brasil.settings import get_settings

EXPORT_DIR = Path("dashboard/src/data")

MARTS = (
    "mart_economia_mensal",
    "mart_desigualdade_uf",
    "mart_municipios_desigualdade",
    "mart_gastos_uf",
    "mart_gastos_funcao_uf",
    "mart_transparencia_orgao",
)


def export_marts() -> Path:
    """Grava cada mart como ``<nome>.csv`` no diretório de dados do dashboard."""
    s = get_settings()
    if not s.duckdb_path.exists():
        msg = f"{s.duckdb_path} não encontrado — rode `dbt build` antes."
        raise SystemExit(msg)

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(s.duckdb_path), read_only=True)
    for mart in MARTS:
        destino = EXPORT_DIR / f"{mart}.csv"
        # nomes vêm da tupla fixa MARTS — não há entrada externa
        query = f"select * from main.{mart} order by 1, 2"  # noqa: S608
        con.execute(f"COPY ({query}) TO '{destino}' (HEADER, DELIMITER ',')")
        row = con.execute(f"select count(*) from main.{mart}").fetchone()  # noqa: S608
        n = row[0] if row else 0
        print(f"exportado: {mart} ({n} linhas) -> {destino}")
    con.close()
    return EXPORT_DIR
