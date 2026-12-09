"""Mock downstream services for evaluation scenarios."""

from __future__ import annotations

import json
from pathlib import Path

SCHEMAS_DIR = Path(__file__).resolve().parent / "schemas"


def load_schema(name: str) -> dict:
    """Load a JSON Schema file by name (without .json extension)."""
    path = SCHEMAS_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))
