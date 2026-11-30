"""Cliente HTTP compartilhado: retry exponencial, timeout e cache em disco."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

USER_AGENT = "radar-brasil/0.1.0 (projeto open source; github.com/kalebecruzk/radar-brasil)"

HTTP_ERRO_SERVIDOR = 500

type JsonPayload = dict[str, Any] | list[Any]
"""Formato dos payloads JSON das fontes: sempre objeto ou array na raiz."""


class SourceUnavailableError(RuntimeError):
    """A fonte não respondeu corretamente após todas as tentativas."""


@dataclass(frozen=True)
class HttpConfig:
    """Parâmetros de resiliência e cache do cliente HTTP."""

    timeout: float = 30.0
    max_retries: int = 3
    cache_dir: Path | None = None
    cache_ttl_seconds: int = 3600


def _retryavel(exc: BaseException) -> bool:
    """Retenta erros de transporte e respostas 5xx; 4xx falha imediatamente."""
    if isinstance(exc, httpx.TransportError):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= HTTP_ERRO_SERVIDOR


class HttpClient:
    """Cliente HTTP para APIs públicas.

    - Retry exponencial em falhas de transporte e HTTP 5xx;
    - Timeout configurável por requisição;
    - Cache opcional em disco (chave = SHA-256 de método+URL+params).
    """

    def __init__(
        self,
        base_url: str,
        *,
        config: HttpConfig | None = None,
        headers: dict[str, str] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        merged = {"User-Agent": USER_AGENT, **(headers or {})}
        self._config = config or HttpConfig()
        self._client = httpx.Client(
            base_url=base_url,
            timeout=self._config.timeout,
            headers=merged,
            transport=transport,
            follow_redirects=True,
        )

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def _cache_path(self, url: str, params: dict[str, Any] | None) -> Path | None:
        if self._config.cache_dir is None:
            return None
        chave = json.dumps({"url": url, "params": params or {}}, sort_keys=True)
        digest = hashlib.sha256(chave.encode()).hexdigest()
        return self._config.cache_dir / f"{digest}.json"

    def _read_cache(self, path: Path) -> JsonPayload | None:
        try:
            if time.time() - path.stat().st_mtime > self._config.cache_ttl_seconds:
                return None
            cached: JsonPayload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return cached

    def _fetch(
        self, url: str, params: dict[str, Any] | None, empty_on_404: bool = False
    ) -> JsonPayload:
        response = self._client.get(url, params=params)
        if empty_on_404 and response.status_code == httpx.codes.NOT_FOUND:
            return []
        response.raise_for_status()
        try:
            return cast(JsonPayload, response.json())
        except ValueError as exc:
            content_type = response.headers.get("content-type", "")
            trecho = " ".join(response.text[:160].split())
            raise SourceUnavailableError(
                f"Resposta não-JSON de {url} (HTTP {response.status_code}, "
                f"content-type={content_type!r}): {trecho!r}"
            ) from exc

    def get_json(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        *,
        empty_on_404: bool = False,
    ) -> JsonPayload:
        """GET esperando JSON, com cache e retry. Falha limpa via SourceUnavailableError.

        ``empty_on_404`` trata HTTP 404 como "sem dados" (comportamento da SGS,
        que responde 404 quando a série não tem valores no período).
        """
        cache_path = self._cache_path(url, params)
        if cache_path is not None and cache_path.exists():
            cached = self._read_cache(cache_path)
            if cached is not None:
                logger.debug("cache hit: %s", url)
                return cached

        request = retry(
            retry=retry_if_exception(_retryavel),
            stop=stop_after_attempt(self._config.max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            reraise=True,
        )(self._fetch)

        try:
            payload: JsonPayload = request(url, params, empty_on_404)
        except (httpx.TransportError, httpx.HTTPStatusError) as exc:
            raise SourceUnavailableError(f"Falha ao consultar {url}: {exc}") from exc

        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return payload
