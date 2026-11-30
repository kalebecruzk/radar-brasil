"""Exportação dos resultados de qualidade de dados para o dashboard.

Lê o ``run_results.json`` gerado pelo ``dbt build``/``dbt test`` e os
watermarks de ingestão e grava um JSON consolidado que a página
"Qualidade dos dados" consome.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from radar_brasil.raw_store import load_watermarks

RUN_RESULTS = Path("dbt/target/run_results.json")
QUALIDADE_JSON = Path("dashboard/src/data/qualidade.json")


def _carregar_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    resultado: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return resultado


def _resumir_testes(run_results: dict[str, Any]) -> dict[str, Any]:
    testes = []
    for r in run_results.get("results", []):
        if not r.get("unique_id", "").startswith("test."):
            continue
        testes.append(
            {
                "nome": r["unique_id"].removeprefix("test.radar_brasil."),
                "status": r.get("status", "unknown"),
                "falhas": r.get("failures", 0),
                "tempo_s": round(r.get("execution_time", 0.0), 3),
            }
        )
    passaram = sum(1 for t in testes if t["status"] == "pass")
    return {
        "total": len(testes),
        "passaram": passaram,
        "falharam": len(testes) - passaram,
        "testes": testes,
    }


def _resumir_frescor() -> list[dict[str, Any]]:
    return [
        {"dataset": nome, "ultima_referencia": ref.isoformat()}
        for nome, ref in load_watermarks().items()
    ]


def export_quality_results() -> Path:
    """Gera ``qualidade.json`` consolidando testes dbt e frescor da ingestão."""
    run_results = _carregar_json(RUN_RESULTS)

    if not run_results:
        msg = "run_results.json não encontrado — rode `dbt build` antes."
        raise SystemExit(msg)

    saida = {
        "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "dbt": _resumir_testes(run_results),
        "frescor": _resumir_frescor(),
    }
    QUALIDADE_JSON.parent.mkdir(parents=True, exist_ok=True)
    QUALIDADE_JSON.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    dbt = _resumir_testes(run_results)
    print(f"qualidade: {dbt['passaram']}/{dbt['total']} testes ok -> {QUALIDADE_JSON}")
    return QUALIDADE_JSON
