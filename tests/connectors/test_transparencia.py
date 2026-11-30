"""Testes do conector da Transparência: caminho da API e da amostra. Sem rede."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest

from radar_brasil.connectors.bcb import SourceFormatError
from radar_brasil.connectors.http import HttpClient
from radar_brasil.connectors.transparencia import (
    _fetch_amostra,
    _fetch_api,
    _parse_items,
    fetch,
)
from radar_brasil.settings import Settings


def test_parse_items_api() -> None:
    items = [
        {
            "codigoDocumento": "X1",
            "dataEmissao": "15/01/2024",
            "nomeOrgaoSuperior": "Ministério da Saúde",
            "favorecido": {"nome": "FNS"},
            "valor": "1.234,56",
        }
    ]
    frame = _parse_items(items)
    assert frame.loc[0, "valor"] == pytest.approx(1234.56)
    assert frame.loc[0, "documento"] == "X1"


def test_parse_items_formato_errado() -> None:
    with pytest.raises(SourceFormatError):
        _parse_items([{"codigoDocumento": "X"}])


def test_fetch_api_paginacao() -> None:
    paginas = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal paginas
        paginas += 1
        assert request.headers["chave-api-dados"] == "k"
        if paginas == 1:
            return httpx.Response(
                200,
                json=[
                    {
                        "codigoDocumento": "D1",
                        "dataEmissao": "01/11/2026",
                        "nomeOrgaoSuperior": "Órgão",
                        "favorecido": {"nome": "F"},
                        "valor": 10.0,
                    }
                ],
            )
        return httpx.Response(200, json=[])

    client = HttpClient(
        "https://api.teste",
        headers={"chave-api-dados": "k"},
        transport=httpx.MockTransport(handler),
    )
    frame = _fetch_api(client)
    assert len(frame) == 1
    assert paginas == 2  # parou ao receber página vazia
    client.close()


def test_fetch_amostra(tmp_path: Path) -> None:
    samples = tmp_path / "samples"
    samples.mkdir()
    origem = Path("data/samples/transparencia_despesas.csv")
    (samples / "transparencia_despesas.csv").write_text(
        origem.read_text(encoding="utf-8"), encoding="utf-8"
    )
    frame = _fetch_amostra(samples)
    assert len(frame) == 24
    assert set(frame["orgao"].unique()) == {
        "Ministério da Saúde",
        "Ministério da Educação",
        "Ministério da Defesa",
    }


def test_fetch_amostra_ausente(tmp_path: Path) -> None:
    with pytest.raises(SourceFormatError, match="amostra"):
        _fetch_amostra(tmp_path)


def test_fetch_sem_chave_usa_amostra() -> None:
    ctx = MagicMock()
    ctx.settings = Settings()
    ctx.settings.transparencia_api_key = None
    extracoes = fetch(ctx)
    assert extracoes[0].dataset == "transparencia_despesas"
    assert len(extracoes[0].frame) == 24
