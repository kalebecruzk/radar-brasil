import argparse
import json
import os
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from . import sources
from .sources import InvalidData, Observation, SourceError

SOURCE_NAMES = ("ibge", "bcb", "portal")
SCHEMA_VERSION = 1


def write_json(path, data):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
            file.write("\n")
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def validate_rows(rows):
    sources.require(rows, "A API não retornou observações.")
    sources.require(len({row.key for row in rows}) == len(rows), "Há observações duplicadas.")
    return sorted(rows, key=lambda row: row.key)


def read_baseline(path):
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, {}
    try:
        data = json.loads(raw)
        if (
            data["schema_version"] != SCHEMA_VERSION
            or not isinstance(data["run_id"], str)
            or set(data["sources"]) != set(SOURCE_NAMES)
        ):
            raise ValueError
        baseline = {
            name: validate_rows([Observation(**entry) for entry in data["sources"][name]])
            for name in SOURCE_NAMES
        }
        for rows in baseline.values():
            for row in rows:
                if not all(isinstance(field, str) and field for field in asdict(row).values()):
                    raise ValueError
                if sources.decimal_text(row.value) != row.value:
                    raise ValueError
        return data["run_id"], baseline
    except (KeyError, TypeError, ValueError, InvalidData):
        raise ValueError("A base anterior é inválida; não será sobrescrita.") from None


def suspicious(before, after):
    old, new = Decimal(before.value), Decimal(after.value)
    delta = abs(new - old)
    if after.unit == "BRL":
        return delta >= 1_000_000 and delta * 4 >= abs(old)
    return delta >= 1


def compare(previous, current):
    old = {row.key: row for row in previous}
    new = {row.key: row for row in current}
    added = sorted(new.keys() - old.keys())
    removed = sorted(old.keys() - new.keys())
    overlap = old.keys() & new.keys()
    changed = sorted(key for key in overlap if old[key] != new[key])

    anomalies = []
    for key in changed:
        before, after = old[key], new[key]
        if before.unit != after.unit or suspicious(before, after):
            anomalies.append({
                "kind": "revision",
                "previous": asdict(before),
                "current": asdict(after),
            })

    # A janela corrente pode descartar as observações mais antigas, mas não lacunas internas.
    earliest = min(row.period for row in current)
    anomalies.extend(
        {"kind": "missing", "previous": asdict(old[key])}
        for key in removed if old[key].period >= earliest
    )

    latest = {}
    for row in previous:
        series = row.indicator, row.entity
        if series not in latest or latest[series].period < row.period:
            latest[series] = new.get(row.key, row)
    for key in added:
        after = new[key]
        series = after.indicator, after.entity
        before = latest.get(series)
        if before and after.period > before.period:
            if after.unit != "BRL" and suspicious(before, after):
                anomalies.append({
                    "kind": "new_period",
                    "previous": asdict(before),
                    "current": asdict(after),
                })
            latest[series] = after

    return {
        "added": len(added),
        "removed": len(removed),
        "changed": len(changed),
        "unchanged": len(overlap) - len(changed),
        "anomalies": anomalies,
    }


def collect(collect_rows, previous):
    result = {"rows": 0, "validation": "not_run", "comparison": None}
    try:
        rows = validate_rows(collect_rows())
    except InvalidData as error:
        result.update(status="invalid", validation="failed", error=str(error))
    except (KeyError, IndexError, TypeError, ValueError):
        result.update(status="invalid", validation="failed", error="Estrutura ou período fora do contrato.")
    except SourceError as error:
        result.update(status="failed", error=str(error))
    else:
        result.update(status="ok", rows=len(rows), validation="passed", comparison=compare(previous, rows))
        return rows, result
    return None, result


def run_pipeline(output_dir, *, key, publish=False, now=None):
    now = now if now is not None else datetime.now(timezone.utc)
    latest_path = output_dir / "latest.json"
    baseline_id, baseline = read_baseline(latest_path)
    run_id = f"{now:%Y%m%dT%H%M%SZ}-{uuid4().hex[:12]}"
    report = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "started_at": now.isoformat(),
        "baseline_run": baseline_id,
        "published": False,
        "sources": {},
    }
    snapshot = {"schema_version": SCHEMA_VERSION, "run_id": run_id, "sources": {}}
    collectors = {
        "ibge": lambda: sources.collect_ibge(now.date()),
        "bcb": lambda: sources.collect_bcb(now.date()),
        "portal": lambda: sources.collect_portal(now.year, key),
    }
    for name, collect_rows in collectors.items():
        if name == "portal" and not key:
            report["sources"][name] = {
                "status": "skipped",
                "rows": 0,
                "validation": "not_run",
                "comparison": None,
                "error": f"Variável {sources.PORTAL_KEY} ausente.",
            }
            continue
        rows, result = collect(collect_rows, baseline.get(name, []))
        report["sources"][name] = result
        if rows is not None:
            snapshot["sources"][name] = [asdict(row) for row in rows]

    if any(result["status"] != "ok" for result in report["sources"].values()):
        status, exit_code = "incomplete", 1
    elif any(result["comparison"]["anomalies"] for result in report["sources"].values()):
        status, exit_code = "review_required", 2
    else:
        status, exit_code = "passed", 0
    report["status"] = status
    run_dir = output_dir / "runs" / run_id
    run_dir.mkdir(parents=True)
    write_json(run_dir / "candidate.json", snapshot)
    write_json(run_dir / "report.json", report)
    if publish and exit_code == 0:
        write_json(latest_path, snapshot)
        report["published"] = True
        write_json(run_dir / "report.json", report)
    return report, exit_code


def main(argv=None):
    parser = argparse.ArgumentParser(description="Coleta, valida e compara dados públicos.")
    parser.add_argument("--output-dir", type=Path, default=Path("data"), help="Diretório dos dados (padrão: data).")
    parser.add_argument("--publish", action="store_true", help="Atualiza latest.json se as três fontes passarem.")
    args = parser.parse_args(argv)
    try:
        report, exit_code = run_pipeline(
            args.output_dir, key=os.environ.get(sources.PORTAL_KEY, "").strip(), publish=args.publish,
        )
    except (OSError, ValueError) as error:
        print(f"Pipeline: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
