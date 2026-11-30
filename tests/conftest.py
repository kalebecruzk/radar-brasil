"""Fixtures compartilhadas: leitura das respostas gravadas das APIs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(nome: str) -> Any:
    """Carrega uma resposta real gravada em tests/fixtures/."""
    return json.loads((FIXTURES / nome).read_text(encoding="utf-8"))
