"""Testes do orquestrador de ingestão: idempotência, validação e frescor."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from radar_brasil import ingest
from radar_brasil.connectors.base import Extraction
from radar_brasil.raw_store import StaleSourceError, check_freshness, fim_do_mes, read_raw
from radar_brasil.settings import get_settings


def _extracao(dataset: str, linhas: int, ano_base: int = 2020) -> Extraction:
    frame = pd.DataFrame(
        {
            "cod_ibge": [3304557] * linhas,
            "municipio": ["Rio de Janeiro (RJ)"] * linhas,
            "ano": [ano_base + i for i in range(linhas)],
            "populacao": list(range(1000, 1000 + linhas)),
        }
    )
    return Extraction(dataset, frame, {dataset: date(ano_base + linhas - 1, 6, 30)})


@pytest.fixture
def raw_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("RADAR_RAW_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_ingest_idempotente(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    chamadas = {"n": 0}

    def fake_fetch(ctx) -> list[Extraction]:
        chamadas["n"] += 1
        return [_extracao("ibge_populacao", 5, ano_base=2021)]

    monkeypatch.setitem(ingest.FONTES, "fake", fake_fetch)
    ingest.run_ingest("fake")
    ingest.run_ingest("fake")  # segunda vez não duplica
    lido = read_raw("ibge_populacao", raw_dir)
    assert lido is not None and len(lido) == 5
    assert chamadas["n"] == 2


def test_ingest_merge_incremental(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    estado = {"primeira": True}

    def fake_fetch(ctx) -> list[Extraction]:
        if estado["primeira"]:
            estado["primeira"] = False
            return [_extracao("ibge_populacao", 5, ano_base=2021)]
        return [_extracao("ibge_populacao", 2, ano_base=2025)]  # +1 ano novo (2026)

    monkeypatch.setitem(ingest.FONTES, "fake2", fake_fetch)
    ingest.run_ingest("fake2")
    ingest.run_ingest("fake2")
    lido = read_raw("ibge_populacao", raw_dir)
    assert lido is not None and len(lido) == 6
    assert lido["ano"].tolist() == [2021, 2022, 2023, 2024, 2025, 2026]


def test_schema_invalido_falha_claro(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_fetch(ctx) -> list[Extraction]:
        frame = pd.DataFrame({"coluna_errada": [1]})  # schema não corresponde
        return [Extraction("ibge_populacao", frame, {})]

    monkeypatch.setitem(ingest.FONTES, "quebrada", fake_fetch)
    with pytest.raises(RuntimeError, match=r"mudado de formato|não corresponde"):
        ingest.run_ingest("quebrada")


def test_fonte_desatualizada_falha(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_fetch(ctx) -> list[Extraction]:
        ext = _extracao("ibge_populacao", 3, ano_base=2010)  # referência velha
        ext.referencias["ibge_populacao"] = date(2012, 1, 1)
        return [ext]

    monkeypatch.setitem(ingest.FONTES, "velha", fake_fetch)
    with pytest.raises(StaleSourceError):
        ingest.run_ingest("velha")


def test_fonte_desconhecida(raw_dir: Path) -> None:
    with pytest.raises(SystemExit, match="Fonte desconhecida"):
        ingest.run_ingest("inexistente")


def test_extracao_vazia_nao_grava(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_fetch(ctx) -> list[Extraction]:
        frame = pd.DataFrame(columns=["cod_ibge", "municipio", "ano", "populacao"])
        return [Extraction("ibge_populacao", frame, {"ibge_populacao": date(2026, 11, 30)})]

    monkeypatch.setitem(ingest.FONTES, "vazia", fake_fetch)
    ingest.run_ingest("vazia")
    assert read_raw("ibge_populacao", raw_dir) is None


def test_ipca_frescor_conta_do_fim_do_mes(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Outubro (datado 01/10) segue válido na 1ª semana de dezembro."""
    vistos: list[date] = []

    def fake_fetch(ctx) -> list[Extraction]:
        frame = pd.DataFrame(columns=["serie", "data", "valor", "extraido_em"])
        return [Extraction("bcb_sgs", frame, {"bcb_sgs.ipca_mensal": date(2026, 10, 1)})]

    def fake_check(dataset: str, referencia: date, lag: int) -> None:
        vistos.append(referencia)
        check_freshness(dataset, referencia, lag, hoje=date(2026, 12, 6))

    monkeypatch.setitem(ingest.FONTES, "ipca", fake_fetch)
    monkeypatch.setattr(ingest, "check_freshness", fake_check)
    ingest.run_ingest("ipca")
    assert vistos == [date(2026, 10, 31)]


def test_fim_do_mes() -> None:
    assert fim_do_mes(date(2026, 2, 1)) == date(2026, 2, 28)
    assert fim_do_mes(date(2026, 12, 1)) == date(2026, 12, 31)


def test_transparencia_substitui_amostra(raw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ao trocar a amostra pela API, os documentos fictícios não permanecem."""
    lotes = iter([["DOC-2024-001", "DOC-2024-002"], ["REAL-1"]])

    def fake_fetch(ctx) -> list[Extraction]:
        docs = next(lotes)
        frame = pd.DataFrame(
            {
                "documento": docs,
                "data_emissao": pd.to_datetime(["2026-11-01"] * len(docs)),
                "orgao": ["Ministério da Saúde"] * len(docs),
                "valor": [10.0] * len(docs),
            }
        )
        return [Extraction("transparencia_despesas", frame, {})]

    monkeypatch.setitem(ingest.FONTES, "transp", fake_fetch)
    ingest.run_ingest("transp")
    ingest.run_ingest("transp")
    lido = read_raw("transparencia_despesas", raw_dir)
    assert lido is not None and lido["documento"].tolist() == ["REAL-1"]
