"""Testes do conector IBGE (localidades + SIDRA) sobre fixtures reais. Sem rede."""

from __future__ import annotations

import httpx
import pytest

from conftest import load_fixture
from radar_brasil.connectors.bcb import SourceFormatError
from radar_brasil.connectors.http import HttpClient
from radar_brasil.connectors.ibge import (
    fetch_municipios,
    fetch_pib,
    fetch_populacao,
)


def _client(payload: object) -> HttpClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    return HttpClient("https://api.teste", transport=httpx.MockTransport(handler))


def test_municipios_parse() -> None:
    client = _client(load_fixture("ibge_municipios_rj.json"))
    frame = fetch_municipios(client)
    assert len(frame) == 92  # RJ tem 92 municípios
    assert set(frame["uf_sigla"]) == {"RJ"}
    assert set(frame["regiao"]) == {"Sudeste"}
    assert frame["cod_ibge"].between(3300000, 3399999).all()
    client.close()


def test_municipios_formato_mudou() -> None:
    client = _client([{"id": "x", "nome": 1}])  # sem hierarquia UF
    with pytest.raises(SourceFormatError):
        fetch_municipios(client)
    client.close()


def test_populacao_parse_e_cabecalho() -> None:
    client = _client(load_fixture("sidra_6579_pop.json"))
    frame = fetch_populacao(client)
    # fixture: 2 municípios, 3 anos cada; a primeira linha do payload é cabeçalho
    assert len(frame) == 6
    assert set(frame.columns) == {"cod_ibge", "municipio", "ano", "populacao"}
    assert frame["populacao"].gt(0).all()
    assert frame["ano"].max() >= 2023
    client.close()


def test_pib_parse() -> None:
    client = _client(load_fixture("sidra_5938_pib.json"))
    frame = fetch_pib(client)
    assert len(frame) == 6
    assert set(frame.columns) == {"cod_ibge", "municipio", "ano", "pib_mil_reais"}
    assert frame["pib_mil_reais"].gt(0).all()
    client.close()


def test_sidra_payload_vazio_falha() -> None:
    client = _client([])
    with pytest.raises(SourceFormatError):
        fetch_populacao(client)
    client.close()


def test_sidra_so_cabecalho_falha() -> None:
    cabecalho = load_fixture("sidra_6579_pop.json")[:1]
    client = _client(cabecalho)
    with pytest.raises(SourceFormatError):
        fetch_populacao(client)
    client.close()


def test_valor_indisponivel_ignorado() -> None:
    payload = load_fixture("sidra_6579_pop.json")
    payload[1]["V"] = "-"  # primeiro registro de dados indisponível
    client = _client(payload)
    frame = fetch_populacao(client)
    assert len(frame) == 5
    client.close()
