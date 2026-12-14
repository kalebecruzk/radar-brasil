"""Testes do gerador de snapshot e comparador semanal (sem rede)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from typer.testing import CliRunner

from radar_brasil.cli import app
from radar_brasil.raw_store import save_watermarks, write_raw
from radar_brasil.report import build_snapshot, compare_snapshots


def _criar_duckdb_minimo(db_path: Path) -> None:
    con = duckdb.connect(str(db_path))
    con.execute(
        """
        create table main.mart_economia_mensal (
            indicador varchar,
            mes timestamp,
            valor_fim_mes double
        );
        insert into main.mart_economia_mensal values
            ('selic_meta', timestamp '2026-10-01', 13.75),
            ('selic_meta', timestamp '2026-11-01', 13.75),
            ('usd_brl', timestamp '2026-11-01', 5.55);

        create table main.mart_desigualdade_uf (
            uf varchar,
            populacao bigint,
            pib_mil_reais double
        );
        insert into main.mart_desigualdade_uf values ('SP', 46000000, 3400000000.0);

        create table main.mart_gastos_uf (
            uf varchar,
            conta varchar,
            valor_empenhado double
        );
        insert into main.mart_gastos_uf values ('SP', 'TOTAL (III) = (I + II)', 283000000000.0);

        create table main.mart_transparencia_orgao (
            orgao varchar,
            valor_total double
        );
        insert into main.mart_transparencia_orgao values ('Ministério da Saúde', 65000000.0);
        """
    )
    con.close()


def test_build_snapshot_consolida_raw_marts_e_dbt(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    write_raw("ibge_municipios", pd.DataFrame({"cod_ibge": ["3550308", "3304557"]}), raw_dir)
    save_watermarks({"ibge_municipios": date(2026, 11, 30)}, raw_dir)

    db_path = tmp_path / "radar.duckdb"
    _criar_duckdb_minimo(db_path)

    rr_path = tmp_path / "run_results.json"
    rr_path.write_text(
        json.dumps(
            {
                "results": [
                    {"unique_id": "test.radar_brasil.t1", "status": "pass"},
                    {"unique_id": "test.radar_brasil.t2", "status": "pass"},
                    {"unique_id": "unit_test.radar_brasil.u1", "status": "pass"},
                    {"unique_id": "model.radar_brasil.m1", "status": "success"},
                ]
            }
        ),
        encoding="utf-8",
    )

    snap = build_snapshot(raw_dir=raw_dir, duckdb_path=db_path, run_results_path=rr_path)
    assert snap["raw"] == {"ibge_municipios": 2}
    assert snap["frescor"] == {"ibge_municipios": "2026-11-30"}
    assert snap["marts"]["mart_economia_mensal"] == 3
    assert snap["indicadores"]["selic_meta"] == 13.75
    assert snap["indicadores"]["usd_brl"] == 5.55
    assert snap["indicadores"]["gastos_ufs"] == 1.0
    assert snap["dbt"] == {"total": 3, "passaram": 3, "falharam": 0}


def test_compare_snapshots_sem_alertas_em_variacao_normal() -> None:
    anterior = {
        "raw": {"bcb_sgs": 18600},
        "marts": {"mart_economia_mensal": 1108},
        "indicadores": {"selic_meta": 13.75, "usd_brl": 5.42},
        "dbt": {"total": 32, "passaram": 32, "falharam": 0},
    }
    atual = {
        "raw": {"bcb_sgs": 18656},
        "marts": {"mart_economia_mensal": 1110},
        "indicadores": {"selic_meta": 13.75, "usd_brl": 5.55},
        "dbt": {"total": 32, "passaram": 32, "falharam": 0},
    }

    diff = compare_snapshots(anterior, atual)
    assert diff["raw_deltas"]["bcb_sgs"]["delta"] == 56
    assert diff["mart_deltas"]["mart_economia_mensal"]["delta"] == 2
    assert diff["alertas"] == []


def test_compare_snapshots_sinaliza_queda_variacao_atipica_e_falha_dbt() -> None:
    anterior = {
        "raw": {"ibge_municipios": 5571},
        "marts": {"mart_gastos_uf": 81},
        "indicadores": {"usd_brl": 5.50},
        "dbt": {"total": 32, "passaram": 32, "falharam": 0},
    }
    atual = {
        "raw": {"ibge_municipios": 5000},
        "marts": {"mart_gastos_uf": 81},
        "indicadores": {"usd_brl": 8.00},
        "dbt": {"total": 32, "passaram": 30, "falharam": 2},
    }

    diff = compare_snapshots(anterior, atual)
    assert any("ibge_municipios" in a and "queda" in a for a in diff["alertas"])
    assert any("usd_brl" in a and "atípica" in a for a in diff["alertas"])
    assert any("dbt: 2" in a for a in diff["alertas"])


def test_cli_report_le_baseline_antes_de_sobrescrever_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regressão: --baseline e --out apontando para o mesmo arquivo."""
    arquivo = tmp_path / "ultima_execucao.json"
    arquivo.write_text(
        json.dumps(
            {
                "raw": {"ibge_municipios": 5571},
                "marts": {},
                "indicadores": {},
                "dbt": {"total": 0, "passaram": 0, "falharam": 0},
            }
        ),
        encoding="utf-8",
    )
    novo_snapshot = {
        "gerado_em": "2026-12-07T00:00:00+00:00",
        "raw": {"ibge_municipios": 5000},
        "frescor": {},
        "marts": {},
        "indicadores": {},
        "dbt": {"total": 0, "passaram": 0, "falharam": 0},
    }
    monkeypatch.setattr("radar_brasil.cli.build_snapshot", lambda: novo_snapshot)

    result = CliRunner().invoke(app, ["report", "--baseline", str(arquivo), "--out", str(arquivo)])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["comparacao"]["raw_deltas"]["ibge_municipios"]["delta"] == -571
    assert any("queda" in a for a in payload["comparacao"]["alertas"])
    assert json.loads(arquivo.read_text(encoding="utf-8"))["raw"]["ibge_municipios"] == 5000


def test_compare_snapshots_ignora_alerta_gastos_ao_mudar_bimestre() -> None:
    anterior = {
        "raw": {},
        "frescor": {"siconfi_despesa_funcao": "2026-08-01"},
        "marts": {},
        "indicadores": {"gastos_total_empenhado": 1_000_000.0},
        "dbt": {"total": 34, "passaram": 34, "falharam": 0},
    }
    atual = {
        "raw": {},
        "frescor": {"siconfi_despesa_funcao": "2026-10-01"},
        "marts": {},
        "indicadores": {"gastos_total_empenhado": 1_350_000.0},
        "dbt": {"total": 34, "passaram": 34, "falharam": 0},
    }

    diff = compare_snapshots(anterior, atual)
    assert diff["indicadores_delta"]["gastos_total_empenhado"]["variacao_pct"] == 35.0
    assert diff["alertas"] == []


def test_compare_snapshots_ipca_variacao_normal_em_pp_nao_alerta() -> None:
    """Regressão: IPCA mensal próximo de zero gera alta % relativa mesmo em variação normal."""
    anterior = {
        "raw": {},
        "marts": {},
        "indicadores": {"ipca_mensal": 0.14},
        "dbt": {"total": 35, "passaram": 35, "falharam": 0},
    }
    atual = {
        "raw": {},
        "marts": {},
        "indicadores": {"ipca_mensal": 0.36},
        "dbt": {"total": 35, "passaram": 35, "falharam": 0},
    }

    diff = compare_snapshots(anterior, atual)
    assert diff["indicadores_delta"]["ipca_mensal"]["variacao_pct"] == 157.14
    assert diff["alertas"] == []


@pytest.mark.parametrize(("anterior_val", "atual_val"), [(0.14, 2.50), (0.0, 2.50), (0.50, -1.80)])
def test_compare_snapshots_ipca_variacao_atipica_em_pp_alerta(
    anterior_val: float, atual_val: float
) -> None:
    anterior = {
        "raw": {},
        "marts": {},
        "indicadores": {"ipca_mensal": anterior_val},
        "dbt": {"total": 35, "passaram": 35, "falharam": 0},
    }
    atual = {
        "raw": {},
        "marts": {},
        "indicadores": {"ipca_mensal": atual_val},
        "dbt": {"total": 35, "passaram": 35, "falharam": 0},
    }

    diff = compare_snapshots(anterior, atual)
    assert any("ipca_mensal" in a and "p.p." in a for a in diff["alertas"])
