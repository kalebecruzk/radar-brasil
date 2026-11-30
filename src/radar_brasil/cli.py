"""Interface de linha de comando do Radar Brasil."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from radar_brasil import __version__
from radar_brasil.export import export_marts
from radar_brasil.ingest import run_ingest
from radar_brasil.quality import export_quality_results
from radar_brasil.report import build_snapshot, compare_snapshots
from radar_brasil.settings import get_settings

app = typer.Typer(
    name="radar",
    help="Radar Brasil — pipeline de dados públicos brasileiros.",
    no_args_is_help=True,
)


def _versao(value: bool) -> None:
    if value:
        typer.echo(f"radar-brasil {__version__}")
        raise typer.Exit


@app.callback()
def _main(
    version: bool = typer.Option(
        False, "--version", help="Mostra a versão e sai.", callback=_versao, is_eager=True
    ),
) -> None:
    """Pipeline automatizado de dados públicos brasileiros."""


@app.command()
def status() -> None:
    """Mostra a configuração efetiva do pipeline."""
    s = get_settings()
    typer.echo(f"radar-brasil {__version__}")
    typer.echo(f"  dados:           {s.data_dir}")
    typer.echo(f"  raw (parquet):   {s.raw_dir}")
    typer.echo(f"  duckdb:          {s.duckdb_path}")
    typer.echo(f"  timeout http:    {s.http_timeout_seconds}s")
    typer.echo(f"  retries:         {s.http_max_retries}")
    chave = "configurada" if s.transparencia_api_key else "ausente (usa amostras)"
    typer.echo(f"  chave transp.:   {chave}")


@app.command()
def ingest(
    source: str | None = typer.Option(
        None, "--source", "-s", help="Fonte: bcb, ibge, siconfi, transparencia"
    ),
    full_refresh: bool = typer.Option(
        False, "--full-refresh", help="Ignora watermark e recoleta tudo"
    ),
) -> None:
    """Coleta dados das fontes para a camada raw (Parquet)."""
    run_ingest(source=source, full_refresh=full_refresh)


@app.command(name="quality-export")
def quality_export() -> None:
    """Exporta o resultado dos testes de qualidade para o dashboard."""
    export_quality_results()


@app.command()
def export() -> None:
    """Exporta os marts do DuckDB para CSVs do dashboard."""
    export_marts()


@app.command()
def report(
    out: Path | None = typer.Option(
        None, "--out", "-o", help="Arquivo JSON para gravar o snapshot da execução"
    ),
    baseline: Path | None = typer.Option(
        None, "--baseline", "-b", help="Snapshot anterior para comparar deltas e alertas"
    ),
) -> None:
    """Gera o resumo da execução atual e opcionalmente compara com um baseline."""
    anterior: dict[str, object] | None = None
    if baseline is not None and baseline.exists():
        anterior = json.loads(baseline.read_text(encoding="utf-8"))

    snapshot = build_snapshot()
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")

    saida: dict[str, object] = {"snapshot": snapshot}
    if anterior is not None:
        saida["comparacao"] = compare_snapshots(anterior, snapshot)

    typer.echo(json.dumps(saida, ensure_ascii=False, indent=2))
