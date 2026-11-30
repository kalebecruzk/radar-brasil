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
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from radar_brasil.connectors.base import Extraction, IngestContext
from radar_brasil.connectors.bcb import SourceFormatError
from radar_brasil.connectors.http import HttpClient

logger = logging.getLogger(__name__)

BASE_URL = "https://api.portaldatransparencia.gov.br"
SAMPLE_FILE = "transparencia_despesas.csv"

# Escopo da coleta via API. O endpoint ``/despesas/documentos`` exige uma
# única data de emissão, a fase e ao menos mais um filtro (UG ou gestão):
# coletamos os pagamentos (fase 3) da gestão 00001 (Tesouro Nacional, que
# reúne a administração direta federal), dia a dia, na janela ``DIAS_COLETA``.
FASE_PAGAMENTO = 3
GESTAO_TESOURO = "00001"
DIAS_COLETA = 30
MAX_PAGINAS_POR_DIA = 10  # limite de segurança contra o rate limit da API


def _parse_valor(valor: str | float) -> float:
    if isinstance(valor, str):
        texto = valor.strip()
        if "," in texto:  # formato pt-BR: 1.234,56
            texto = texto.replace(".", "").replace(",", ".")
        return float(texto)
    return float(valor)


def _parse_data(texto: str) -> datetime:
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato)  # noqa: DTZ007
        except ValueError:
            continue
    raise ValueError(f"data inválida: {texto!r}")


def _parse_items(items: list[dict[str, Any]]) -> pd.DataFrame:
    """Mapeia ``DespesasPorDocumentoDTO`` (OpenAPI oficial) para o schema raw.

    O favorecido não é armazenado: pode ser pessoa física (ver SECURITY.md).
    """
    linhas = []
    for item in items:
        try:
            linhas.append(
                {
                    "documento": str(item["documento"]),
                    "data_emissao": _parse_data(str(item["data"])),
                    "orgao": str(item["orgaoSuperior"]),
                    "valor": _parse_valor(item["valor"]),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise SourceFormatError(f"Transparência: formato inesperado: {item!r}") from exc
    return pd.DataFrame(linhas)


def _fetch_dia(http: HttpClient, dia: date) -> list[pd.DataFrame]:
    paginas: list[pd.DataFrame] = []
    for pagina in range(1, MAX_PAGINAS_POR_DIA + 1):
        payload = http.get_json(
            "/api-de-dados/despesas/documentos",
            params={
                "dataEmissao": dia.strftime("%d/%m/%Y"),
                "fase": FASE_PAGAMENTO,
                "gestao": GESTAO_TESOURO,
                "pagina": pagina,
            },
        )
        if not isinstance(payload, list):
            raise SourceFormatError(f"Transparência: resposta não é lista: {payload!r}")
        if not payload:
            return paginas
        paginas.append(_parse_items(payload))
    logger.warning(
        "Transparência: %s atingiu o limite de %d páginas; coleta do dia truncada",
        dia,
        MAX_PAGINAS_POR_DIA,
    )
    return paginas


def _fetch_api(http: HttpClient, dias: int = DIAS_COLETA, hoje: date | None = None) -> pd.DataFrame:
    """Pagamentos emitidos nos últimos ``dias`` (uma consulta paginada por dia)."""
    hoje = hoje or datetime.now().date()  # noqa: DTZ005 - parâmetro de API em calendário
    linhas = []
    for delta in range(dias, -1, -1):
        linhas.extend(_fetch_dia(http, hoje - timedelta(days=delta)))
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
        # sem cache em disco: a resposta bruta traz o favorecido (dado pessoal)
        http = ctx.client(
            BASE_URL, headers={"chave-api-dados": settings.transparencia_api_key}, cache=False
        )
        frame = _fetch_api(http)
    else:
        logger.info("Transparência: RADAR_TRANSPARENCIA_API_KEY ausente -> amostra")
        frame = _fetch_amostra(settings.samples_dir)

    referencia = frame["data_emissao"].max().date()
    return [Extraction("transparencia_despesas", frame, {"transparencia_despesas": referencia})]
