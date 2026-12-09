"""Golden fixture loader and parametrized fixture for evaluation scenarios."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

GOLDEN_DIR = Path(__file__).resolve().parent
SCENARIO_FILES = sorted(GOLDEN_DIR.glob("scenario_*.json"))
SCENARIO_IDS = [f.stem for f in SCENARIO_FILES]


def load_golden(name: str) -> dict:
    """Load a golden fixture by stem name (e.g. 'scenario_01_weather_version')."""
    path = GOLDEN_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(params=SCENARIO_IDS)
def golden_scenario(request: pytest.FixtureRequest) -> dict:
    """Parametrized fixture yielding each golden scenario dict."""
    return load_golden(request.param)
