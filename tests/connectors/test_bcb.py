"""Testes do conector BCB/SGS sobre respostas gravadas da API. Sem rede."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from conftest import load_fixture
from radar_brasil.connectors.bcb import SourceFormatError, fetch_sgs
from radar_brasil.connectors.http import HttpClient, SourceUnavailableError


def _client(payload_por_serie: dict[str, object]) -> HttpClient:
    """Mock que devolve o payload gravado conforme o código da série na URL."""

    def handler(request: httpx.Request) -> httpx.Response:
        for codigo, payload in payload_por_serie.items():
            if f"sgs.{codigo}" in str(request.url):
                return httpx.Response(200, json=payload)
        return httpx.Response(404)

    return HttpClient("https://api.bcb.gov.br", transport=httpx.MockTransport(handler))


def test_parse_series_reais() -> None:
    client = _client(
        {
            "432": load_fixture("sgs_432_selic.json"),
            "433": load_fixture("sgs_433_ipca.json"),
            "1": load_fixture("sgs_1_usd.json"),
        }
    )
    frame, refs = fetch_sgs(client, {}, hoje=date(2026, 11, 30))

    assert set(frame["serie"]) == {"selic_meta", "ipca_mensal", "usd_brl"}
    assert len(frame) > 0
    assert frame["valor"].notna().all()
    assert refs["bcb_sgs.selic_meta"] > date(2026, 1, 1)
    assert refs["bcb_sgs.ipca_mensal"].day == 1  # IPCA é mensal
    client.close()


def test_incremental_respeita_watermark() -> None:
    chamadas: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        chamadas.append(str(request.url))
        return httpx.Response(200, json=load_fixture("sgs_432_selic.json"))

    client = HttpClient("https://api.bcb.gov.br", transport=httpx.MockTransport(handler))
    wms = {f"bcb_sgs.{s}": date(2026, 11, 29) for s in ("selic_meta", "ipca_mensal", "usd_brl")}
    _frame, refs = fetch_sgs(client, wms, hoje=date(2026, 11, 30))

    # dataInicial deve ser wm + 1 dia = 30/11/2026
    assert all("dataInicial=30%2F11%2F2026" in u or "dataInicial=30/11/2026" in u for u in chamadas)
    assert all(v >= date(2026, 10, 1) for v in refs.values())
    client.close()


def test_serie_ja_atualizada_nao_requisita() -> None:
    chamadas = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chamadas
        chamadas += 1
        return httpx.Response(200, json=[])

    client = HttpClient("https://api.bcb.gov.br", transport=httpx.MockTransport(handler))
    futuro = date(2027, 1, 1)
    wms = {f"bcb_sgs.{s}": futuro for s in ("selic_meta", "ipca_mensal", "usd_brl")}
    frame, _refs = fetch_sgs(client, wms, hoje=date(2026, 11, 30))
    assert chamadas == 0
    assert frame.empty
    client.close()


def test_payload_erro_sgs() -> None:
    client = _client({"432": {"erro": {"statusCode": 400}}, "433": [], "1": []})
    with pytest.raises(SourceFormatError, match="erro"):
        fetch_sgs(client, {}, hoje=date(2026, 11, 30))
    client.close()


def test_payload_vazio_sem_watermark_falha() -> None:
    client = _client({"432": [], "433": [], "1": []})
    with pytest.raises(SourceFormatError, match="vazio"):
        fetch_sgs(client, {}, hoje=date(2026, 11, 30))
    client.close()


def test_item_malformado_falha() -> None:
    client = _client({"432": [{"data": " formato-errado ", "valor": "abc"}], "433": [], "1": []})
    with pytest.raises(SourceFormatError):
        fetch_sgs(client, {}, hoje=date(2026, 11, 30))
    client.close()


def test_rejeicao_html_waf_bcb_levanta_source_unavailable() -> None:
    """Regressão: API SGS devolvendo HTML de rejeição com HTTP 200."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="<html><head><title>Requisição inválida!</title></head></html>",
            headers={"content-type": "text/html; charset=utf-8"},
        )

    client = HttpClient("https://api.bcb.gov.br", transport=httpx.MockTransport(handler))
    with pytest.raises(SourceUnavailableError, match="não-JSON"):
        fetch_sgs(client, {}, hoje=date(2026, 11, 30))
    client.close()
