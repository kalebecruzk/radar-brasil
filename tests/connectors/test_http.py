"""Testes do cliente HTTP base: retry, timeout, cache e erros. Sem rede."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from radar_brasil.connectors.http import HttpClient, HttpConfig, SourceUnavailableError

Handler = Callable[[httpx.Request], httpx.Response]


def make_client(
    handler: Handler,
    *,
    cache_dir: Path | None = None,
    max_retries: int = 3,
    cache_ttl: int = 3600,
) -> HttpClient:
    config = HttpConfig(max_retries=max_retries, cache_dir=cache_dir, cache_ttl_seconds=cache_ttl)
    return HttpClient("https://api.teste", config=config, transport=httpx.MockTransport(handler))


def test_get_json_sucesso() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["User-Agent"].startswith("radar-brasil/")
        return httpx.Response(200, json=[{"valor": 1}])

    with make_client(handler) as client:
        assert client.get_json("/dados") == [{"valor": 1}]


def test_erro_404_sem_retentativa() -> None:
    chamadas = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chamadas
        chamadas += 1
        return httpx.Response(404, json={"erro": "não encontrado"})

    with make_client(handler) as client, pytest.raises(SourceUnavailableError):
        client.get_json("/inexistente")
    assert chamadas == 1


def test_erro_500_retenta_e_recupera() -> None:
    chamadas = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chamadas
        chamadas += 1
        if chamadas < 3:
            return httpx.Response(503)
        return httpx.Response(200, json={"ok": True})

    with make_client(handler, max_retries=3) as client:
        assert client.get_json("/flaky") == {"ok": True}
    assert chamadas == 3


def test_503_esgota_tentativas() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with make_client(handler, max_retries=2) as client, pytest.raises(SourceUnavailableError):
        client.get_json("/down")


def test_erro_transporte_retenta() -> None:
    chamadas = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chamadas
        chamadas += 1
        if chamadas == 1:
            raise httpx.ConnectError("falha de rede", request=request)
        return httpx.Response(200, json={})

    with make_client(handler) as client:
        assert client.get_json("/x") == {}
    assert chamadas == 2


def test_cache_grava_e_reusa(tmp_path: Path) -> None:
    chamadas = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chamadas
        chamadas += 1
        return httpx.Response(200, json={"n": chamadas})

    with make_client(handler, cache_dir=tmp_path) as client:
        assert client.get_json("/dados", params={"a": 1}) == {"n": 1}
        assert client.get_json("/dados", params={"a": 1}) == {"n": 1}
        assert client.get_json("/dados", params={"a": 2}) == {"n": 2}
    assert chamadas == 2


def test_cache_expira(tmp_path: Path) -> None:
    chamadas = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chamadas
        chamadas += 1
        return httpx.Response(200, json={"n": chamadas})

    with make_client(handler, cache_dir=tmp_path, cache_ttl=0) as client:
        assert client.get_json("/d") == {"n": 1}
        time.sleep(0.01)
        assert client.get_json("/d") == {"n": 2}
    assert chamadas == 2


def test_cache_corrompido_refaz_requisicao(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": 1})

    client = make_client(handler, cache_dir=tmp_path)
    tmp_path.mkdir(parents=True, exist_ok=True)
    corrompido = client._cache_path("/dados", None)
    assert corrompido is not None
    corrompido.write_text("não é json{", encoding="utf-8")
    assert client.get_json("/dados") == {"ok": 1}
    client.close()


def test_http_200_html_waf_falha_como_source_unavailable() -> None:
    """Regressão: WAF (ex.: BCB/F5) devolve HTTP 200 text/html em vez de JSON."""
    chamadas = 0
    html_waf = (
        '<?xml version="1.0" encoding="pt-br"?>'
        "<html><head><title>Requisição inválida!</title></head>"
        "<body>A sua requisição foi rejeitada.</body></html>"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chamadas
        chamadas += 1
        return httpx.Response(
            200,
            text=html_waf,
            headers={"content-type": "text/html; charset=utf-8"},
        )

    with (
        make_client(handler, max_retries=3) as client,
        pytest.raises(SourceUnavailableError, match="não-JSON") as exc_info,
    ):
        client.get_json("/dados/serie/bcdata.sgs.432/dados")

    assert "text/html" in str(exc_info.value)
    assert "Requisição inválida!" in str(exc_info.value)
    assert chamadas == 1
