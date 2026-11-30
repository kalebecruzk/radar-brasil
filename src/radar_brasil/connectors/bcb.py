"""Conector do Banco Central — API SGS (Sistema Gerenciador de Séries Temporais).

Séries utilizadas (documentadas em https://dadosabertos.bcb.gov.br):
- 432: Taxa de juros — Meta Selic definida pelo Copom (% a.a., diária)
- 433: IPCA — variação mensal (% a.m.)
- 1:   Taxa de câmbio — Livre — Dólar americano, venda, fim de período (diária)

Notas da API: ``dados/ultimos/N`` aceita no máximo 20 valores; para histórico
completo usar ``dataInicial``/``dataFinal`` no formato ``dd/mm/aaaa``.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd

from radar_brasil.connectors.base import Extraction, IngestContext
from radar_brasil.connectors.http import HttpClient, JsonPayload

logger = logging.getLogger(__name__)

BASE_URL = "https://api.bcb.gov.br"

SGS_SERIES: dict[str, int] = {
    "selic_meta": 432,
    "ipca_mensal": 433,
    "usd_brl": 1,
}

INICIO_SERIE_HISTORICA = date(1994, 7, 1)  # início do Plano Real

# A SGS retorna 406 para janelas maiores que ~10 anos de dados diários.
ANOS_POR_JANELA = 4


class SourceFormatError(RuntimeError):
    """O payload da fonte veio em formato inesperado."""


def _janelas(inicio: date, fim: date, anos: int = ANOS_POR_JANELA) -> list[tuple[date, date]]:
    """Divide [inicio, fim] em janelas de ``anos`` anos (limite de período da SGS)."""
    janelas = []
    cursor = inicio
    while cursor <= fim:
        try:
            fim_janela = cursor.replace(year=cursor.year + anos) - timedelta(days=1)
        except ValueError:  # 29/02
            fim_janela = cursor.replace(year=cursor.year + anos, day=28) - timedelta(days=1)
        janelas.append((cursor, min(fim_janela, fim)))
        cursor = janelas[-1][1] + timedelta(days=1)
    return janelas


def _hoje() -> date:
    # datas da SGS são "wall time" de Brasília; naive é suficiente e consistente
    return datetime.now().date()  # noqa: DTZ005


def _parse_payload(payload: JsonPayload, serie: str) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        # A SGS responde {"erro": {...}} em vez de lista quando algo falha.
        raise SourceFormatError(f"SGS retornou erro para a série {serie}: {payload}")
    linhas: list[dict[str, Any]] = []
    for item in payload:
        try:
            linhas.append(
                {
                    "serie": serie,
                    "data": datetime.strptime(item["data"], "%d/%m/%Y"),  # noqa: DTZ007
                    "valor": float(item["valor"]),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise SourceFormatError(
                f"Formato inesperado na série {serie}: {item!r} ({exc})"
            ) from exc
    return linhas


def fetch_sgs(
    http: HttpClient,
    watermarks: dict[str, date] | None = None,
    *,
    hoje: date | None = None,
) -> tuple[pd.DataFrame, dict[str, date]]:
    """Coleta as séries do SGS de forma incremental.

    ``watermarks`` leva chaves ``bcb_sgs.<serie>``; quando presente, a coleta
    parte do dia seguinte à referência já persistida.
    """
    hoje = hoje or _hoje()
    watermarks = watermarks or {}
    linhas: list[dict[str, Any]] = []
    referencias: dict[str, date] = {}

    for serie, codigo in SGS_SERIES.items():
        wm = watermarks.get(f"bcb_sgs.{serie}")
        if wm is not None and wm >= hoje:
            logger.info("série %s já está atualizada (watermark %s)", serie, wm)
            referencias[f"bcb_sgs.{serie}"] = wm
            continue
        inicio = (wm + timedelta(days=1)) if wm else INICIO_SERIE_HISTORICA

        novas: list[dict[str, Any]] = []
        for di, df in _janelas(inicio, hoje):
            payload = http.get_json(
                f"/dados/serie/bcdata.sgs.{codigo}/dados",
                params={
                    "formato": "json",
                    "dataInicial": di.strftime("%d/%m/%Y"),
                    "dataFinal": df.strftime("%d/%m/%Y"),
                },
                empty_on_404=True,  # SGS responde 404 quando a janela não tem dados
            )
            novas.extend(_parse_payload(payload, serie))
        if not novas and wm is None:
            raise SourceFormatError(f"SGS retornou vazio para a série {serie}")
        linhas.extend(novas)
        datas = [ln["data"].date() for ln in novas]
        if datas:
            referencias[f"bcb_sgs.{serie}"] = max(datas)
        elif wm is not None:
            referencias[f"bcb_sgs.{serie}"] = wm
        logger.info("série %s: %d linhas novas (desde %s)", serie, len(novas), inicio)

    extraido_em = datetime.now()  # noqa: DTZ005 - coluna de auditoria em horário local
    frame = pd.DataFrame(linhas)
    if not frame.empty:
        frame["extraido_em"] = extraido_em
    else:
        frame = pd.DataFrame(columns=["serie", "data", "valor", "extraido_em"])
    return frame, referencias


def fetch(ctx: IngestContext) -> list[Extraction]:
    """Ponto de entrada usado pelo orquestrador de ingestão."""
    frame, referencias = fetch_sgs(ctx.client(BASE_URL), ctx.watermarks)
    return [Extraction("bcb_sgs", frame, referencias)]
