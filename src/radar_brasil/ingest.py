"""Orquestração da ingestão de dados para a camada raw (Parquet)."""


def run_ingest(source: str | None = None, full_refresh: bool = False) -> None:
    """Executa a ingestão das fontes configuradas.

    Implementado no marco M1.
    """
    msg = f"Ingestão ainda não implementada (marco M1). source={source} full={full_refresh}"
    raise SystemExit(msg)
