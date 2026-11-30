"""Contrato comum dos conectores: o que uma extração devolve ao orquestrador."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

import pandas as pd

from radar_brasil.connectors.http import HttpClient, HttpConfig
from radar_brasil.settings import Settings


@dataclass
class Extraction:
    """Um dataset extraído: nome, conteúdo e referências para watermark/frescor."""

    dataset: str
    frame: pd.DataFrame
    referencias: dict[str, date] = field(default_factory=dict)


class Fonte(Protocol):
    """Interface das fontes: recebe o contexto e devolve extrações."""

    def fetch(self, ctx: IngestContext) -> list[Extraction]: ...


class IngestContext:
    """Contexto compartilhado: settings, watermarks e pool de HttpClients."""

    def __init__(self, settings: Settings, watermarks: dict[str, date]) -> None:
        self.settings = settings
        self.watermarks = watermarks
        self._clients: dict[str, HttpClient] = {}

    def client(
        self, base_url: str, headers: dict[str, str] | None = None, *, cache: bool = True
    ) -> HttpClient:
        chave = f"{base_url}|{sorted((headers or {}).items())}|{cache}"
        if chave not in self._clients:
            config = HttpConfig(
                timeout=self.settings.http_timeout_seconds,
                max_retries=self.settings.http_max_retries,
                cache_dir=self.settings.http_cache_dir if cache else None,
                cache_ttl_seconds=self.settings.cache_ttl_seconds,
            )
            self._clients[chave] = HttpClient(base_url, config=config, headers=headers)
        return self._clients[chave]

    def close(self) -> None:
        for client in self._clients.values():
            client.close()
        self._clients.clear()
