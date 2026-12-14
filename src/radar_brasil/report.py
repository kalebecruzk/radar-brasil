"""Snapshot e comparação entre execuções semanais do pipeline.

Consolida contagens de linhas (raw e marts), frescor, indicadores-chave e
testes dbt em um JSON compacto e compara duas execuções para sinalizar
linhas novas, quedas de volume e variações atípicas.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb

from radar_brasil.export import MARTS
from radar_brasil.quality import RUN_RESULTS
from radar_brasil.raw_store import load_watermarks
from radar_brasil.settings import get_settings

LIMIAR_VARIACAO_SUSPEITA_PCT = 20.0
LIMIAR_VARIACAO_SUSPEITA_PP = 2.0
INDICADORES_EM_PP: frozenset[str] = frozenset({"ipca_mensal"})


def _contar_raw(raw_dir: Path) -> dict[str, int]:
    if not raw_dir.exists():
        return {}
    contagens: dict[str, int] = {}
    for path in sorted(raw_dir.glob("*.parquet")):
        row = duckdb.execute("select count(*) from read_parquet(?)", [str(path)]).fetchone()
        contagens[path.stem] = int(row[0]) if row else 0
    return contagens


def _resumir_dbt(run_results_path: Path) -> dict[str, int]:
    if not run_results_path.exists():
        return {"total": 0, "passaram": 0, "falharam": 0}
    dados: dict[str, Any] = json.loads(run_results_path.read_text(encoding="utf-8"))
    testes = [
        r
        for r in dados.get("results", [])
        if r.get("unique_id", "").startswith(("test.", "unit_test."))
    ]
    passaram = sum(1 for t in testes if t.get("status") == "pass")
    return {"total": len(testes), "passaram": passaram, "falharam": len(testes) - passaram}


def _tabelas_existentes(con: duckdb.DuckDBPyConnection) -> set[str]:
    rows = con.execute(
        "select table_name from information_schema.tables where table_schema = 'main'"
    ).fetchall()
    return {str(row[0]) for row in rows}


def _extrair_indicadores(con: duckdb.DuckDBPyConnection, existentes: set[str]) -> dict[str, float]:
    indicadores: dict[str, float] = {}

    if "mart_economia_mensal" in existentes:
        eco_rows = con.execute(
            """
            select indicador, valor_fim_mes
            from (
                select indicador, valor_fim_mes,
                       row_number() over (partition by indicador order by mes desc) as rn
                from main.mart_economia_mensal
            )
            where rn = 1
            order by indicador
            """
        ).fetchall()
        for nome, valor in eco_rows:
            if valor is not None:
                indicadores[str(nome)] = round(float(valor), 4)

    if "mart_desigualdade_uf" in existentes:
        row = con.execute(
            "select sum(populacao), sum(pib_mil_reais) from main.mart_desigualdade_uf"
        ).fetchone()
        if row and row[0] is not None:
            indicadores["populacao_total"] = float(row[0])
        if row and row[1] is not None:
            indicadores["pib_total_mil_reais"] = round(float(row[1]), 2)

    if "mart_gastos_uf" in existentes:
        row = con.execute(
            """
            select count(distinct uf),
                   sum(case when conta like 'TOTAL%' then valor_empenhado else 0 end)
            from main.mart_gastos_uf
            """
        ).fetchone()
        if row and row[0] is not None:
            indicadores["gastos_ufs"] = float(row[0])
        if row and row[1] is not None:
            indicadores["gastos_total_empenhado"] = round(float(row[1]), 2)

    if "mart_transparencia_orgao" in existentes:
        row = con.execute("select sum(valor_total) from main.mart_transparencia_orgao").fetchone()
        if row and row[0] is not None:
            indicadores["transparencia_valor_total"] = round(float(row[0]), 2)

    return indicadores


def _extrair_marts_e_indicadores(
    duckdb_path: Path,
) -> tuple[dict[str, int], dict[str, float]]:
    if not duckdb_path.exists():
        return {}, {}

    con = duckdb.connect(str(duckdb_path), read_only=True)
    try:
        existentes = _tabelas_existentes(con)
        marts: dict[str, int] = {}
        for mart in MARTS:
            if mart not in existentes:
                continue
            row = con.execute(f"select count(*) from main.{mart}").fetchone()  # noqa: S608
            marts[mart] = int(row[0]) if row else 0
        indicadores = _extrair_indicadores(con, existentes)
    finally:
        con.close()

    return marts, indicadores


def build_snapshot(
    *,
    raw_dir: Path | None = None,
    duckdb_path: Path | None = None,
    run_results_path: Path | None = None,
) -> dict[str, Any]:
    """Constrói um snapshot estruturado da execução atual do pipeline."""
    s = get_settings()
    rdir = raw_dir or s.raw_dir
    db_path = duckdb_path or s.duckdb_path
    rr_path = run_results_path or RUN_RESULTS

    marts, indicadores = _extrair_marts_e_indicadores(db_path)
    watermarks = {k: v.isoformat() for k, v in sorted(load_watermarks(rdir).items())}
    return {
        "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "raw": _contar_raw(rdir),
        "frescor": watermarks,
        "marts": marts,
        "indicadores": indicadores,
        "dbt": _resumir_dbt(rr_path),
    }


def _diff_contagens(
    anterior: dict[str, int], atual: dict[str, int], prefixo: str
) -> tuple[dict[str, dict[str, int]], list[str]]:
    deltas: dict[str, dict[str, int]] = {}
    alertas: list[str] = []
    for nome in sorted(set(anterior) | set(atual)):
        ant = int(anterior.get(nome, 0))
        atu = int(atual.get(nome, 0))
        delta = atu - ant
        deltas[nome] = {"anterior": ant, "atual": atu, "delta": delta}
        if delta < 0:
            alertas.append(f"{prefixo}.{nome}: queda de {ant} para {atu} linhas ({delta})")
    return deltas, alertas


def compare_snapshots(
    anterior: dict[str, Any],
    atual: dict[str, Any],
    *,
    limiar_variacao_pct: float = LIMIAR_VARIACAO_SUSPEITA_PCT,
    limiar_variacao_pp: float = LIMIAR_VARIACAO_SUSPEITA_PP,
) -> dict[str, Any]:
    """Compara dois snapshots e retorna deltas e alertas de variações suspeitas."""
    raw_deltas, alertas_raw = _diff_contagens(anterior.get("raw", {}), atual.get("raw", {}), "raw")
    mart_deltas, alertas_marts = _diff_contagens(
        anterior.get("marts", {}), atual.get("marts", {}), "mart"
    )
    alertas = [*alertas_raw, *alertas_marts]

    ind_ant: dict[str, float] = anterior.get("indicadores", {})
    ind_atu: dict[str, float] = atual.get("indicadores", {})
    frescor_ant: dict[str, str] = anterior.get("frescor", {})
    frescor_atu: dict[str, str] = atual.get("frescor", {})
    mudou_bimestre_siconfi = (
        frescor_ant.get("siconfi_despesa_funcao") is not None
        and frescor_atu.get("siconfi_despesa_funcao") is not None
        and frescor_ant.get("siconfi_despesa_funcao") != frescor_atu.get("siconfi_despesa_funcao")
    )
    indicadores_delta: dict[str, dict[str, float | None]] = {}
    for nome in sorted(set(ind_ant) | set(ind_atu)):
        v_ant = ind_ant.get(nome)
        v_atu = ind_atu.get(nome)
        pct: float | None = None
        if v_ant is not None and v_atu is not None:
            if v_ant != 0:
                pct = round((v_atu - v_ant) / abs(v_ant) * 100.0, 2)
            if nome in INDICADORES_EM_PP:
                delta_pp = round(v_atu - v_ant, 4)
                if abs(delta_pp) > limiar_variacao_pp:
                    alertas.append(
                        f"indicador.{nome}: variação atípica de {delta_pp:+.2f} p.p. "
                        f"({v_ant} -> {v_atu})"
                    )
            elif pct is not None:
                ignorar_alerta = nome == "gastos_total_empenhado" and mudou_bimestre_siconfi
                if abs(pct) > limiar_variacao_pct and not ignorar_alerta:
                    alertas.append(
                        f"indicador.{nome}: variação atípica de {pct:+.2f}% ({v_ant} -> {v_atu})"
                    )
        indicadores_delta[nome] = {"anterior": v_ant, "atual": v_atu, "variacao_pct": pct}

    dbt_atu = atual.get("dbt", {})
    falharam = int(dbt_atu.get("falharam", 0))
    if falharam > 0:
        alertas.append(f"dbt: {falharam} teste(s) falharam")

    return {
        "raw_deltas": raw_deltas,
        "mart_deltas": mart_deltas,
        "indicadores_delta": indicadores_delta,
        "alertas": alertas,
    }
