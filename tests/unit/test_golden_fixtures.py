"""Validate golden fixture structure, schemas, and data consistency."""

from __future__ import annotations

import jsonschema
import pytest

from sagai_mid.llm.schemas import MismatchType
from sagai_mid.safeguards.validator import validate_data
from tests.golden.conftest import SCENARIO_IDS, load_golden

# Required top-level keys in every golden fixture
REQUIRED_KEYS = {
    "scenario_id",
    "name",
    "description",
    "mismatch_types",
    "source_schema",
    "target_schema",
    "source_data",
    "expected_output",
    "expected_mismatches",
}

# Valid MismatchType values
VALID_MISMATCH_TYPES = {m.value for m in MismatchType}


# ---------------------------------------------------------------------------
# Non-parametrized: verify exactly 10 scenarios exist
# ---------------------------------------------------------------------------


def test_all_ten_scenarios_present() -> None:
    assert len(SCENARIO_IDS) == 10, (
        f"Expected 10 scenarios, found {len(SCENARIO_IDS)}: {SCENARIO_IDS}"
    )


# ---------------------------------------------------------------------------
# Parametrized over all scenarios
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("scenario_id", SCENARIO_IDS)
def test_fixture_has_required_keys(scenario_id: str) -> None:
    scenario = load_golden(scenario_id)
    missing = REQUIRED_KEYS - set(scenario.keys())
    assert not missing, f"Missing keys in {scenario_id}: {missing}"


@pytest.mark.parametrize("scenario_id", SCENARIO_IDS)
def test_source_data_validates_against_source_schema(scenario_id: str) -> None:
    scenario = load_golden(scenario_id)
    jsonschema.validate(scenario["source_data"], scenario["source_schema"])


@pytest.mark.parametrize("scenario_id", SCENARIO_IDS)
def test_expected_output_validates_against_target_schema(scenario_id: str) -> None:
    scenario = load_golden(scenario_id)
    result = validate_data(scenario["expected_output"], scenario["target_schema"])
    assert result.valid, (
        f"expected_output fails target_schema in {scenario_id}: "
        f"{[e.message for e in result.errors]}"
    )
