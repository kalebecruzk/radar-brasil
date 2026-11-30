"""Conector do Portal da Transparência (CGU) — OPCIONAL.

A API exige a chave ``chave-api-dados`` (gratuita; obtenha em
https://portaldatransparencia.gov.br/api-de-dados). Configure via
``RADAR_TRANSPARENCIA_API_KEY`` (local) ou como secret no CI.

Sem a chave, o conector lê a amostra versionada em ``data/samples/`` e o
dataset é marcado como ``transparencia_despesas`` com ``amostra=True`` —
o pipeline completo continua funcionando end-to-end.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from radar_brasil.connectors.base import Extraction, IngestContext
from radar_brasil.connectors.bcb import SourceFormatError
from radar_brasil.connectors.http import HttpClient

logger = logging.getLogger(__name__)

BASE_URL = "https://api.portaltransparencia.gov.br"
SAMPLE_FILE = "transparencia_despesas.csv"


def _parse_items(items: list[dict[str, Any]]) -> pd.DataFrame:
    linhas = []
    for item in items:
        try:
            linhas.append(
                {
                    "documento": str(item["codigoDocumento"]),
                    "data_emissao": datetime.strptime(item["dataEmissao"], "%d/%m/%Y"),  # noqa: DTZ007
                    "orgao": str(item["nomeOrgaoSuperior"]),
                    "favorecido": str(item["favorecido"]["nome"]),
                    "valor": float(str(item["valor"]).replace(".", "").replace(",", "."))
                    if isinstance(item["valor"], str)
                    else float(item["valor"]),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise SourceFormatError(f"Transparência: formato inesperado: {item!r}") from exc
    return pd.DataFrame(linhas)


def _fetch_api(http: HttpClient, dias: int = 30) -> pd.DataFrame:
    """Documentos de despesa emitidos nos últimos ``dias`` (paginado)."""
    hoje = datetime.now().date()  # noqa: DTZ005 - parâmetro de API em calendário
    inicio = hoje - timedelta(days=dias)
    linhas = []
    pagina = 1
    max_paginas = 10  # limite de segurança; cada página tem centenas de itens
    while pagina <= max_paginas:
        payload = http.get_json(
            "/api-de-dados/despesas/documentos",
            params={
                "dataEmissao": inicio.strftime("%d/%m/%Y"),
                "pagina": pagina,
            },
        )
        if not isinstance(payload, list):
            raise SourceFormatError(f"Transparência: resposta não é lista: {payload!r}")
        if not payload:
            break
        linhas.append(_parse_items(payload))
        pagina += 1
    if not linhas:
        raise SourceFormatError("Transparência: nenhum documento no período")
    return pd.concat(linhas, ignore_index=True)


def _fetch_amostra(samples_dir: Path) -> pd.DataFrame:
    path = samples_dir / SAMPLE_FILE
    if not path.exists():
        raise SourceFormatError(f"Amostra ausente: {path}")
    frame = pd.read_csv(path, parse_dates=["data_emissao"], dayfirst=True)
    logger.info("Transparência: usando amostra local (%d linhas)", len(frame))
    return frame


def fetch(ctx: IngestContext) -> list[Extraction]:
    settings = ctx.settings
    if settings.transparencia_api_key:
        http = ctx.client(BASE_URL, headers={"chave-api-dados": settings.transparencia_api_key})
        frame = _fetch_api(http)
    else:
        logger.info("Transparência: RADAR_TRANSPARENCIA_API_KEY ausente -> amostra")
        frame = _fetch_amostra(settings.samples_dir)

    referencia = frame["data_emissao"].max().date()
    return [Extraction("transparencia_despesas", frame, {"transparencia_despesas": referencia})]
