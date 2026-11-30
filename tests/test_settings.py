"""Testes das configurações."""

from pathlib import Path

import pytest

from radar_brasil.settings import Settings


def test_defaults() -> None:
    s = Settings()
    assert s.raw_dir == Path("data/raw")
    assert s.duckdb_path == Path("data/radar_brasil.duckdb")
    assert s.http_timeout_seconds > 0
    assert s.transparencia_api_key is None


def test_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RADAR_HTTP_TIMEOUT_SECONDS", "7")
    monkeypatch.setenv("RADAR_TRANSPARENCIA_API_KEY", "chave-teste")
    s = Settings()
    assert s.http_timeout_seconds == 7.0
    assert s.transparencia_api_key == "chave-teste"
