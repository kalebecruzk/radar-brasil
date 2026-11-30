"""Conector do Tesouro Nacional — API SICONFI (dados abertos, sem chave).

Fonte: ``apidatalake.tesouro.gov.br/ords/siconfi/tt/rreo``
Demonstrativo RREO, Anexo 02 — despesa por função/subfunção — por ente
(estados, esfera ``E``) e bimestre. Verificado em 2026-11-30.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

import pandas as pd

from radar_brasil.connectors.base import Extraction, IngestContext
from radar_brasil.connectors.bcb import SourceFormatError
from radar_brasil.connectors.http import HttpClient

logger = logging.getLogger(__name__)

BASE_URL = "https://apidatalake.tesouro.gov.br"

# código IBGE (2 dígitos) -> sigla UF; os estados são os entes de esfera "E"
UF_IBGE: dict[int, str] = {
    11: "RO",
    12: "AC",
    13: "AM",
    14: "RR",
    15: "PA",
    16: "AP",
    17: "TO",
    21: "MA",
    22: "PI",
    23: "CE",
    24: "RN",
    25: "PB",
    26: "PE",
    27: "AL",
    28: "SE",
    29: "BA",
    31: "MG",
    32: "ES",
    33: "RJ",
    35: "SP",
    41: "PR",
    42: "SC",
    43: "RS",
    50: "MS",
    51: "MT",
    52: "GO",
    53: "DF",
}

ANEXO_DESPESA_FUNCAO = "RREO-Anexo 02"
# bimestres a recuar procurando um período entregue por todas as UFs
MAX_RECUO_COMPLETO = 6


def _extrair_items(payload: object) -> list[dict[str, Any]]:
    if not isinstance(payload, dict) or "items" not in payload:
        raise SourceFormatError("SICONFI: resposta sem campo 'items'")
    items = payload["items"]
    if not isinstance(items, list):
        raise SourceFormatError("SICONFI: 'items' não é uma lista")
    return items


def _fetch_uf(http: HttpClient, uf_cod: int, exercicio: int, periodo: int) -> list[dict[str, Any]]:
    payload = http.get_json(
        "/ords/siconfi/tt/rreo",
        params={
            "an_exercicio": exercicio,
            "nr_periodo": periodo,
            "co_tipo_demonstrativo": "RREO",
            "no_anexo": ANEXO_DESPESA_FUNCAO,
            "co_esfera": "E",
            "id_ente": uf_cod,
            "limit": 5000,
        },
    )
    return _extrair_items(payload)


def _periodo_mais_recente(
    http: HttpClient, exercicio: int, periodo_inicial: int
) -> tuple[int, int]:
    """Acha o bimestre mais recente com dados (entes podem atrasar a entrega).

    Recua bimestre a bimestre no exercício pedido e, se nada for achado, no
    exercício anterior.
    """
    for ano, inicial in ((exercicio, periodo_inicial), (exercicio - 1, 6)):
        for periodo in range(inicial, 0, -1):
            if _fetch_uf(http, 35, ano, periodo):  # sonda com SP
                return ano, periodo
    return exercicio - 1, 6


def _anterior(exercicio: int, periodo: int) -> tuple[int, int]:
    return (exercicio, periodo - 1) if periodo > 1 else (exercicio - 1, 6)


def _fetch_periodo(
    http: HttpClient, exercicio: int, periodo: int
) -> tuple[list[dict[str, Any]], list[str]]:
    """Linhas de todas as UFs no período e a lista das UFs sem entrega."""
    linhas = []
    faltantes = []
    for uf_cod, uf_sigla in UF_IBGE.items():
        items = _fetch_uf(http, uf_cod, exercicio, periodo)
        if not items:
            faltantes.append(uf_sigla)
        for item in items:
            linhas.append(
                {
                    "cod_ibge": int(item["cod_ibge"]),
                    "uf": str(item["uf"]),
                    "instituicao": str(item["instituicao"]),
                    "exercicio": int(item["exercicio"]),
                    "periodo": int(item["periodo"]),
                    "anexo": str(item["anexo"]),
                    "rotulo": str(item["rotulo"]),
                    "cod_conta": str(item["cod_conta"]),
                    "conta": str(item["conta"]),
                    "coluna": str(item["coluna"]),
                    "valor": float(item["valor"]),
                }
            )
    if faltantes:
        logger.warning(
            "SICONFI: %d UF(s) sem dados em %d/%d: %s",
            len(faltantes),
            exercicio,
            periodo,
            ", ".join(faltantes),
        )
    return linhas, faltantes


def fetch_despesa_por_funcao(
    http: HttpClient,
    *,
    exercicio: int | None = None,
    periodo: int | None = None,
    hoje: date | None = None,
) -> tuple[pd.DataFrame, dict[str, date]]:
    hoje = hoje or datetime.now().date()  # noqa: DTZ005 - referência de calendário
    exercicio = exercicio if exercicio is not None else hoje.year
    if periodo is None:
        periodo = (hoje.month + 1) // 2 if exercicio == hoje.year else 6
    exercicio, periodo = _periodo_mais_recente(http, exercicio, periodo)
    logger.info("SICONFI: exercício %d, bimestre %d", exercicio, periodo)

    # Os entes entregam em datas diferentes: se o bimestre mais recente ainda
    # está incompleto, coleta também os anteriores até um entregue por todas
    # as UFs, que é o que os marts publicam (comparação nacional justa).
    linhas, faltantes = _fetch_periodo(http, exercicio, periodo)
    completo = (exercicio, periodo)
    for _ in range(MAX_RECUO_COMPLETO):
        if not faltantes:
            break
        completo = _anterior(*completo)
        anteriores, faltantes = _fetch_periodo(http, *completo)
        linhas.extend(anteriores)
    frame = pd.DataFrame(linhas)
    # o frescor mede a fonte (bimestre mais recente coletado), não o publicado
    referencias = {"siconfi_despesa_funcao": date(exercicio, periodo * 2, 1)}
    return frame, referencias


def fetch(ctx: IngestContext) -> list[Extraction]:
    frame, referencias = fetch_despesa_por_funcao(ctx.client(BASE_URL))
    return [Extraction("siconfi_despesa_funcao", frame, referencias)]
