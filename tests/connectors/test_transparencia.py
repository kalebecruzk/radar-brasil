"""Testes do conector da Transparência: caminho da API e da amostra. Sem rede."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pandas as pd
import pytest

from radar_brasil.connectors import transparencia
from radar_brasil.connectors.base import IngestContext
from radar_brasil.connectors.bcb import SourceFormatError
from radar_brasil.connectors.http import HttpClient
from radar_brasil.connectors.transparencia import (
    _fetch_amostra,
    _fetch_api,
    _parse_items,
    fetch,
)
from radar_brasil.settings import Settings


def _dto(documento: str = "D1", data: str = "01/11/2026", valor: str = "1.234,56") -> dict:
    """Item no formato ``DespesasPorDocumentoDTO`` do OpenAPI oficial."""
    return {
        "data": data,
        "documento": documento,
        "documentoResumido": documento[-6:],
        "fase": "Pagamento",
        "especie": "Original",
        "codigoFavorecido": "00000000000191",
        "nomeFavorecido": "Fornecedor",
        "favorecido": "00000000000191 - Fornecedor",
        "valor": valor,
        "codigoOrgaoSuperior": "36000",
        "orgaoSuperior": "Ministério da Saúde",
        "codigoOrgao": "36901",
        "orgao": "Fundo Nacional de Saúde",
    }


def test_parse_items_api() -> None:
    frame = _parse_items([_dto(documento="X1", data="15/01/2024")])
    assert frame.loc[0, "valor"] == pytest.approx(1234.56)
    assert frame.loc[0, "documento"] == "X1"
    assert frame.loc[0, "orgao"] == "Ministério da Saúde"
    assert "favorecido" not in frame.columns
    assert frame.loc[0, "data_emissao"] == pd.Timestamp(2024, 1, 15)


def test_parse_items_valor_ponto_decimal() -> None:
    frame = _parse_items([_dto(valor="1234.56"), _dto(documento="D2", valor=10)])
    assert frame["valor"].tolist() == pytest.approx([1234.56, 10.0])


def test_parse_items_formato_errado() -> None:
    with pytest.raises(SourceFormatError):
        _parse_items([{"codigoDocumento": "X"}])


def test_fetch_api_filtros_e_paginacao_por_dia() -> None:
    chamadas: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["chave-api-dados"] == "k"
        params = dict(request.url.params)
        chamadas.append(params)
        if params["pagina"] == "1":
            dia = params["dataEmissao"]
            return httpx.Response(200, json=[_dto(documento=f"D-{dia}", data=dia)])
        return httpx.Response(200, json=[])

    client = HttpClient(
        "https://api.teste",
        headers={"chave-api-dados": "k"},
        transport=httpx.MockTransport(handler),
    )
    frame = _fetch_api(client, dias=2, hoje=date(2026, 11, 30))
    client.close()

    assert {c["fase"] for c in chamadas} == {"3"}
    assert {c["gestao"] for c in chamadas} == {"00001"}
    dias = sorted({c["dataEmissao"] for c in chamadas})
    assert dias == ["28/11/2026", "29/11/2026", "30/11/2026"]
    assert len(chamadas) == 6  # 2 páginas por dia (a 2ª vazia encerra o dia)
    assert len(frame) == 3


def test_fetch_api_sem_documentos() -> None:
    client = HttpClient(
        "https://api.teste", transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[]))
    )
    with pytest.raises(SourceFormatError, match="nenhum documento"):
        _fetch_api(client, dias=0, hoje=date(2026, 11, 30))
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


def test_fetch_api_nao_grava_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A resposta bruta tem o favorecido: não pode ir para o cache HTTP em disco."""
    settings = Settings(http_cache_dir=tmp_path / "cache", transparencia_api_key="x")
    clientes: list[HttpClient] = []

    def fake_fetch_api(http: HttpClient) -> pd.DataFrame:
        clientes.append(http)
        return pd.DataFrame({"data_emissao": pd.to_datetime(["2026-11-01"])})

    monkeypatch.setattr(transparencia, "_fetch_api", fake_fetch_api)
    ctx = IngestContext(settings, {})
    fetch(ctx)
    ctx.close()
    assert clientes[0]._config.cache_dir is None
