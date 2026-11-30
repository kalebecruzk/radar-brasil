"""Testes do conector SICONFI sobre fixture real do RREO Anexo 02. Sem rede."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from conftest import load_fixture
from radar_brasil.connectors.bcb import SourceFormatError
from radar_brasil.connectors.http import HttpClient
from radar_brasil.connectors.siconfi import (
    UF_IBGE,
    _extrair_items,
    fetch_despesa_por_funcao,
)


def _client(handler) -> HttpClient:
    return HttpClient("https://apidatalake.teste", transport=httpx.MockTransport(handler))


def test_extrair_items_formato() -> None:
    payload = load_fixture("siconfi_rreo_33.json")
    items = _extrair_items(payload)
    assert len(items) == len(payload["items"])
    assert {"cod_ibge", "uf", "exercicio", "periodo", "conta", "valor"} <= set(items[0])


def test_extrair_items_formato_errado() -> None:
    with pytest.raises(SourceFormatError):
        _extrair_items(["não", "é", "dict"])
    with pytest.raises(SourceFormatError):
        _extrair_items({"items": "não-lista"})


def test_fetch_todas_ufs() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=load_fixture("siconfi_rreo_33.json"))

    client = _client(handler)
    frame, refs = fetch_despesa_por_funcao(client, exercicio=2024, periodo=6)

    n_itens = len(load_fixture("siconfi_rreo_33.json")["items"])
    assert len(frame) == n_itens * len(UF_IBGE)
    assert set(frame["uf"]) == {"RJ"}  # fixture só tem RJ; uf vem do payload
    assert refs["siconfi_despesa_funcao"] == date(2024, 12, 1)
    assert frame["valor"].notna().all()
    client.close()


def test_fallback_periodo_sem_dados() -> None:
    """Sem dados no bimestre 6, recua até achar (bimestre 5)."""
    chamados: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        periodo = request.url.params["nr_periodo"]
        chamados.append(periodo)
        if periodo == "6":
            return httpx.Response(200, json={"items": []})
        return httpx.Response(200, json=load_fixture("siconfi_rreo_33.json"))

    client = _client(handler)
    _frame, refs = fetch_despesa_por_funcao(client, exercicio=2024, periodo=6)
    assert refs["siconfi_despesa_funcao"] == date(2024, 10, 1)
    assert chamados[0] == "6" and chamados[1] == "5"
    client.close()
