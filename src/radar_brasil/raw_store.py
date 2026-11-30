"""Camada raw em Parquet: escrita atômica, dedupe por chave natural e watermarks.

Idempotência: re-rodar a ingestão nunca duplica linhas — o merge usa
``drop_duplicates(keep="last")`` sobre a chave natural do dataset.
Incremental: cada fonte publica "watermarks" (datas de referência máximas)
que a próxima execução usa para pedir só o que falta.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pandera.pandas as pa

from radar_brasil.settings import get_settings

logger = logging.getLogger(__name__)

WATERMARKS_FILE = ".watermarks.json"


class StaleSourceError(RuntimeError):
    """A fonte está mais desatualizada do que o permitido."""


def raw_path(dataset: str, raw_dir: Path | None = None) -> Path:
    base = raw_dir or get_settings().raw_dir
    return base / f"{dataset}.parquet"


def read_raw(dataset: str, raw_dir: Path | None = None) -> pd.DataFrame | None:
    path = raw_path(dataset, raw_dir)
    return pd.read_parquet(path) if path.exists() else None


def write_raw(dataset: str, frame: pd.DataFrame, raw_dir: Path | None = None) -> Path:
    """Escreve Parquet de forma atômica (tmp + rename) para não corromper leituras."""
    path = raw_path(dataset, raw_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    frame.to_parquet(tmp, index=False)
    tmp.replace(path)
    return path


def merge_delta(
    atual: pd.DataFrame | None, novo: pd.DataFrame, chave: tuple[str, ...]
) -> pd.DataFrame:
    """Mescla o delta na tabela atual deduplicando pela chave natural."""
    if atual is None or atual.empty:
        merged = novo.copy()
    else:
        merged = pd.concat([atual, novo], ignore_index=True)
    merged = merged.drop_duplicates(subset=list(chave), keep="last")
    return merged.sort_values(list(chave)).reset_index(drop=True)


def load_watermarks(raw_dir: Path | None = None) -> dict[str, date]:
    path = (raw_dir or get_settings().raw_dir) / WATERMARKS_FILE
    if not path.exists():
        return {}
    bruto: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
    return {k: date.fromisoformat(v) for k, v in bruto.items()}


def save_watermarks(watermarks: dict[str, date], raw_dir: Path | None = None) -> None:
    base = raw_dir or get_settings().raw_dir
    base.mkdir(parents=True, exist_ok=True)
    path = base / WATERMARKS_FILE
    serializado = {k: v.isoformat() for k, v in watermarks.items()}
    path.write_text(json.dumps(serializado, indent=2, ensure_ascii=False), encoding="utf-8")


def check_freshness(
    dataset: str, referencia: date, defasagem_maxima_dias: int, hoje: date | None = None
) -> None:
    """Falha de forma clara se a fonte estiver desatualizada demais."""
    hoje = hoje or datetime.now().date()  # noqa: DTZ005 - comparação em dias calendário
    atraso = (hoje - referencia).days
    if atraso > defasagem_maxima_dias:
        raise StaleSourceError(
            f"Fonte '{dataset}' desatualizada: referência mais recente é {referencia} "
            f"({atraso} dias atrás; limite: {defasagem_maxima_dias})."
        )


def fim_do_mes(referencia: date) -> date:
    """Último dia do mês de ``referencia`` (séries mensais datadas no dia 1)."""
    proximo = date(referencia.year + referencia.month // 12, referencia.month % 12 + 1, 1)
    return proximo - timedelta(days=1)


@dataclass(frozen=True)
class DatasetSpec:
    """Contrato de um dataset da camada raw."""

    dataset: str
    chave: tuple[str, ...]
    schema: pa.DataFrameSchema
    # int único, dict por sufixo de chave de watermark, ou None (sem checagem)
    defasagem_maxima_dias: int | dict[str, int] | None
    incremental: bool = False
    # sufixos de watermark de séries mensais: o frescor conta do fim do mês
    series_mensais: tuple[str, ...] = ()
    # snapshot: cada ingestão substitui o arquivo em vez de mesclar
    substituir: bool = False

    def referencia_frescor(self, chave: str, referencia: date) -> date:
        if any(serie in chave for serie in self.series_mensais):
            return fim_do_mes(referencia)
        return referencia
