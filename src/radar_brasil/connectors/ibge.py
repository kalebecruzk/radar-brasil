"""Conector do IBGE — API de Localidades e SIDRA (Agregados).

Fontes:
- Localidades: ``servicodados.ibge.gov.br/api/v1/localidades/municipios``
  (hierarquia completa: município → UF → região).
- SIDRA tabela 6579, variável 9324: população residente estimada por município.
- SIDRA tabela 5938, variável 37: PIB a preços correntes por município (mil R$).

Formato SIDRA (``formato=json``): o primeiro item é o cabeçalho; nos demais,
``D1C`` = código do município, ``D3C`` = ano, ``V`` = valor (pode vir
``"-"``/``".."`` quando indisponível).
"""

from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any

import pandas as pd

from radar_brasil.connectors.base import Extraction, IngestContext
from radar_brasil.connectors.bcb import SourceFormatError
from radar_brasil.connectors.http import HttpClient

logger = logging.getLogger(__name__)

LOCALIDADES_URL = "https://servicodados.ibge.gov.br"
SIDRA_URL = "https://apisidra.ibge.gov.br"

TABELA_POPULACAO = 6579
VARIAVEL_POPULACAO = 9324
TABELA_PIB = 5938
VARIAVEL_PIB = 37  # PIB a preços correntes, em mil reais


_MIN_ITENS_SIDRA = 2  # cabeçalho + pelo menos um registro

_NUMERICO = re.compile(r"^-?\d+(\.\d+)?$")


def _valor_numerico(valor: object) -> float | None:
    """Converte o campo V do SIDRA; indisponíveis ("-", "..", "...", "X") -> None."""
    if valor is None:
        return None
    texto = str(valor).replace(",", ".").strip()
    return float(texto) if _NUMERICO.match(texto) else None


def _validar_payload_sidra(payload: object, tabela: int) -> list[dict[str, Any]]:
    if not isinstance(payload, list) or len(payload) < _MIN_ITENS_SIDRA:
        raise SourceFormatError(f"SIDRA tabela {tabela}: payload vazio ou formato inesperado")
    corpo = [item for item in payload if str(item.get("D1C", "")).isdigit()]
    if not corpo:
        raise SourceFormatError(f"SIDRA tabela {tabela}: nenhum registro de município")
    return corpo


def fetch_municipios(http: HttpClient) -> pd.DataFrame:
    """Todos os municípios com UF e região (uma única requisição)."""
    payload = http.get_json("/api/v1/localidades/municipios")
    if not isinstance(payload, list) or not payload:
        raise SourceFormatError("IBGE localidades: payload de municípios inesperado")
    linhas = []
    for item in payload:
        try:
            # Divisão geográfica 2017: região imediata/intermediária;
            # alguns municípios ainda trazem micro/mesorregião. Tenta as duas.
            imediata = item.get("regiao-imediata") or {}
            uf = (imediata.get("regiao-intermediaria") or {}).get("UF")
            if uf is None:
                micro = item.get("microrregiao") or {}
                uf = (micro.get("mesorregiao") or {}).get("UF")
            if uf is None:
                raise KeyError("UF")
            linhas.append(
                {
                    "cod_ibge": int(item["id"]),
                    "nome": str(item["nome"]),
                    "uf_sigla": str(uf["sigla"]),
                    "uf_nome": str(uf["nome"]),
                    "regiao": str(uf["regiao"]["nome"]),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise SourceFormatError(f"IBGE localidades: formato mudou: {item!r}") from exc
    return pd.DataFrame(linhas)


def _fetch_sidra(
    http: HttpClient, tabela: int, variavel: int, periodos: str
) -> list[dict[str, Any]]:
    payload = http.get_json(
        f"/values/t/{tabela}/n6/all/v/{variavel}/p/{periodos}",
        params={"formato": "json"},
    )
    return _validar_payload_sidra(payload, tabela)


def fetch_populacao(http: HttpClient, *, periodos: str = "last 10") -> pd.DataFrame:
    """População residente estimada por município (SIDRA 6579/9324).

    O SIDRA limita células por requisição: ``n6/all`` só aceita ~10 períodos.
    """
    corpo = _fetch_sidra(http, TABELA_POPULACAO, VARIAVEL_POPULACAO, periodos)
    linhas = []
    for item in corpo:
        v = _valor_numerico(item.get("V"))
        if v is None:
            continue  # SIDRA usa "-", "..", "...", "X" para indisponível
        linhas.append(
            {
                "cod_ibge": int(item["D1C"]),
                "municipio": str(item["D1N"]),
                "ano": int(item["D3C"]),
                "populacao": int(v),
            }
        )
    return pd.DataFrame(linhas)


def fetch_pib(http: HttpClient, *, periodos: str = "last 10") -> pd.DataFrame:
    """PIB municipal a preços correntes, em mil reais (SIDRA 5938/37)."""
    corpo = _fetch_sidra(http, TABELA_PIB, VARIAVEL_PIB, periodos)
    linhas = []
    for item in corpo:
        v = _valor_numerico(item.get("V"))
        if v is None:
            continue
        linhas.append(
            {
                "cod_ibge": int(item["D1C"]),
                "municipio": str(item["D1N"]),
                "ano": int(item["D3C"]),
                "pib_mil_reais": v,
            }
        )
    return pd.DataFrame(linhas)


def fetch(ctx: IngestContext) -> list[Extraction]:
    """Ponto de entrada do orquestrador: 3 datasets do IBGE."""
    http_localidades = ctx.client(LOCALIDADES_URL)
    http_sidra = ctx.client(SIDRA_URL)
    municipios = fetch_municipios(http_localidades)
    populacao = fetch_populacao(http_sidra)
    pib = fetch_pib(http_sidra)

    ano_pop = int(populacao["ano"].max())
    ano_pib = int(pib["ano"].max())
    return [
        Extraction("ibge_municipios", municipios, {"ibge_municipios": date.today()}),  # noqa: DTZ011
        # estimativas de população têm data de referência em 1º de julho
        Extraction("ibge_populacao", populacao, {"ibge_populacao": date(ano_pop, 7, 1)}),
        Extraction("ibge_pib", pib, {"ibge_pib": date(ano_pib, 12, 31)}),
    ]
