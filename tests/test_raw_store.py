"""Testes da camada raw: merge idempotente, escrita atômica, watermark, frescor."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from radar_brasil.raw_store import (
    StaleSourceError,
    check_freshness,
    load_watermarks,
    merge_delta,
    raw_path,
    read_raw,
    save_watermarks,
    write_raw,
)


def _frame(n: int, base: int = 0, valor_base: int = 100) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "cod_ibge": [3304557] * n,
            "ano": [2020 + base + i for i in range(n)],
            "populacao": list(range(valor_base, valor_base + n)),
        }
    )


def test_merge_dedupe_por_chave() -> None:
    atual = _frame(3)
    novo = _frame(3, base=1, valor_base=200)  # sobrepõe 2021/2022 e adiciona 2023
    merged = merge_delta(atual, novo, ("cod_ibge", "ano"))
    assert len(merged) == 4
    assert merged["ano"].tolist() == [2020, 2021, 2022, 2023]
    # keep="last": valores do delta vencem nos anos sobrepostos
    assert merged.loc[merged["ano"] == 2021, "populacao"].iloc[0] == 200


def test_write_leitura_roundtrip(tmp_path: Path) -> None:
    path = write_raw("teste", _frame(2), tmp_path)
    assert path == raw_path("teste", tmp_path)
    lido = read_raw("teste", tmp_path)
    assert lido is not None and len(lido) == 2


def test_read_raw_inexistente(tmp_path: Path) -> None:
    assert read_raw("nada", tmp_path) is None


def test_watermarks_roundtrip(tmp_path: Path) -> None:
    wm = {"bcb_sgs.selic_meta": date(2026, 11, 30)}
    save_watermarks(wm, tmp_path)
    assert load_watermarks(tmp_path) == wm


def test_watermarks_vazio(tmp_path: Path) -> None:
    assert load_watermarks(tmp_path) == {}


def test_freshness_ok_e_falha() -> None:
    hoje = date(2026, 11, 30)
    check_freshness("x", hoje - timedelta(days=10), 15, hoje)  # não levanta
    with pytest.raises(StaleSourceError, match="desatualizada"):
        check_freshness("x", hoje - timedelta(days=20), 15, hoje)
