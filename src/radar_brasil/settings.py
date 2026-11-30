"""Configuração central do pipeline.

Tudo pode ser sobrescrito por variáveis de ambiente com prefixo ``RADAR_``
ou por um arquivo ``.env`` na raiz do projeto.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações do pipeline com valores padrão seguros para desenvolvimento."""

    model_config = SettingsConfigDict(
        env_prefix="RADAR_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = Path("data")
    raw_dir: Path = Path("data/raw")
    samples_dir: Path = Path("data/samples")
    duckdb_path: Path = Path("data/radar_brasil.duckdb")
    http_cache_dir: Path = Path("data/.http_cache")
    http_timeout_seconds: float = 30.0
    http_max_retries: int = 3
    cache_ttl_seconds: int = 3600
    transparencia_api_key: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Retorna as configurações (singleton, cacheado por processo)."""
    return Settings()
