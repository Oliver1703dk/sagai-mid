"""Offline unit tests for the benchmark runner with mocked LLM."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

from sagai_mid.config import Settings
from sagai_mid.evaluation.models import BenchmarkConfig, BenchmarkMode
from sagai_mid.evaluation.runner import (
    BenchmarkRunner,
    TrackedLLMClient,
    _list_scenario_ids,
    _load_golden,
)
from sagai_mid.llm.client import LLMClient
from sagai_mid.llm.schemas import (
    AdapterCode,
    FieldMapping,
    LLMResult,
    Mismatch,
    MismatchReport,
    MismatchSeverity,
    MismatchType,
    SchemaMapping,
    TokenUsage,
    TransformedData,
    TransformType,
)
from sagai_mid.resolution import ResolutionStrategy

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

_SCENARIO_01 = "scenario_01_weather_version"


def _settings() -> Settings:
    return Settings(
        openai_api_key="sk-test-fake",  # type: ignore[arg-type]
        cache_enabled=True,
        ensemble_runs=1,
    )


def _mock_llm_client(transformed_data: dict | None = None) -> MagicMock:
    """Create a mock LLMClient that returns scenario-appropriate results."""
    client = MagicMock(spec=LLMClient)
    client.close = AsyncMock()

    td = transformed_data or {
        "location": {"name": "Amsterdam"},
        "measurements": {"temp_f": 65.3, "humidity": 72.0, "wind_mph": 9.51},
        "recorded_at": 1782225000,
    }

    async def _parse(model_class, system_prompt_file, user_content, **kwargs):
        usage = TokenUsage(prompt_tokens=100, completion_tokens=50, total_tokens=150)

        if model_class is MismatchReport:
            return LLMResult(
                parsed=MismatchReport(
                    source_schema_name="src",
                    target_schema_name="tgt",
                    mismatches=[
                        Mismatch(
                            source_path="city",
                            target_path="location.name",
                            mismatch_type=MismatchType.NESTING_MISMATCH,
                            severity=MismatchSeverity.MEDIUM,
                            description="Flat to nested",
                        ),
                    ],
                    summary="1 mismatch",
                    compatible=False,
                ),
                usage=usage,
                model="gpt-4o",
            )

        if model_class is SchemaMapping:
            return LLMResult(
                parsed=SchemaMapping(
                    source_schema_name="src",
                    target_schema_name="tgt",
                    field_mappings=[
                        FieldMapping(
                            source_field="city",
                            target_field="location.name",
                            transform_type=TransformType.NEST,
                            confidence=0.95,
                        ),
                        FieldMapping(
                            source_field="temperature_celsius",
                            target_field="measurements.temp_f",
                            transform_type=TransformType.UNIT_CONVERT,
                            transform_expression="C * 9/5 + 32",
                            confidence=0.99,
                        ),
                    ],
                ),
                usage=usage,
                model="gpt-4o",
            )

        if model_class is TransformedData:
            return LLMResult(
                parsed=TransformedData(data=json.dumps(td), notes="Transformed"),
                usage=usage,
                model="gpt-4o",
            )

        if model_class is AdapterCode:
            return LLMResult(
                parsed=AdapterCode(
                    function_name="transform",
                    function_code=(
                        "def transform(data: dict) -> dict:\n"
                        "    return {\n"
                        "        'location': {'name': data.get('city', '')},\n"
                        "        'measurements': {\n"
                        "            'temp_f': round(data.get('temperature_celsius', 0)"
                        " * 9/5 + 32, 1),\n"
                        "            'humidity': float(data.get('humidity_percent', 0)),\n"
                        "            'wind_mph': round(data.get('wind_speed_kmh', 0)"
                        " * 0.621371, 2),\n"
                        "        },\n"
                        "        'recorded_at': 1782225000,\n"
                        "    }\n"
                    ),
                    description="Transform weather v1 to v2",
                    test_input=json.dumps({"city": "Amsterdam"}),
                    expected_output=json.dumps(td),
                ),
                usage=usage,
                model="gpt-4o",
            )

        raise ValueError(f"Unexpected model_class: {model_class}")

    client.parse = AsyncMock(side_effect=_parse)
    return client


# ---------------------------------------------------------------------------
# TrackedLLMClient tests
# ---------------------------------------------------------------------------


async def test_tracked_client_accumulates_usage() -> None:
    mock_inner = _mock_llm_client()
    tracked = TrackedLLMClient(mock_inner)

    tracked.set_stage("detect")
    await tracked.parse(MismatchReport, "detect_mismatch.txt", "test")

    usage = tracked.get_stage_usage("detect")
    assert usage.total_tokens == 150
    assert usage.prompt_tokens == 100
    assert usage.completion_tokens == 50


async def test_tracked_client_total_across_stages() -> None:
    mock_inner = _mock_llm_client()
    tracked = TrackedLLMClient(mock_inner)

    tracked.set_stage("detect")
    await tracked.parse(MismatchReport, "detect_mismatch.txt", "test")
    tracked.set_stage("resolve")
    await tracked.parse(SchemaMapping, "generate_mapping.txt", "test")

    total = tracked.get_total_usage()
    assert total.total_tokens == 300  # 150 + 150


async def test_tracked_client_reset() -> None:
    mock_inner = _mock_llm_client()
    tracked = TrackedLLMClient(mock_inner)

    tracked.set_stage("detect")
    await tracked.parse(MismatchReport, "detect_mismatch.txt", "test")
    tracked.reset()

    assert tracked.get_total_usage().total_tokens == 0


# ---------------------------------------------------------------------------
# Scenario loading
# ---------------------------------------------------------------------------


def test_runner_loads_all_scenarios() -> None:
    ids = _list_scenario_ids()
    assert len(ids) == 10


def test_runner_loads_specific_scenario() -> None:
    config = BenchmarkConfig(scenario_ids=[_SCENARIO_01])
    runner = BenchmarkRunner(config)
    assert runner.scenario_ids == [_SCENARIO_01]


def test_golden_fixture_structure() -> None:
    data = _load_golden(_SCENARIO_01)
    assert "source_schema" in data
    assert "target_schema" in data
    assert "source_data" in data
    assert "expected_output" in data
    assert "expected_mismatches" in data


# ---------------------------------------------------------------------------
# Single run execution (mocked pipeline)
# ---------------------------------------------------------------------------


async def test_single_run_collects_latency() -> None:
    """A mocked run should still record non-zero latency."""
    mock_client = _mock_llm_client()
    config = BenchmarkConfig(
        num_runs=1,
        strategies=[ResolutionStrategy.DIRECT],
        modes=[BenchmarkMode.WITHOUT_SAFEGUARDS],
        scenario_ids=[_SCENARIO_01],
        delay_between_runs=0.0,
    )
    runner = BenchmarkRunner(config)
    # Patch LLMClient constructor to return our mock
    with patch("sagai_mid.evaluation.runner.LLMClient", return_value=mock_client):
        report = await runner.run()

    assert len(report.scenario_summaries) == 1
    run = report.scenario_summaries[0].runs[0]
    assert run.performance.total_latency_ms > 0
    assert run.error is None


async def test_single_run_collects_tokens() -> None:
    mock_client = _mock_llm_client()
    config = BenchmarkConfig(
        num_runs=1,
        strategies=[ResolutionStrategy.DIRECT],
        modes=[BenchmarkMode.WITHOUT_SAFEGUARDS],
        scenario_ids=[_SCENARIO_01],
        delay_between_runs=0.0,
    )
    runner = BenchmarkRunner(config)
    with patch("sagai_mid.evaluation.runner.LLMClient", return_value=mock_client):
        report = await runner.run()

    run = report.scenario_summaries[0].runs[0]
    assert run.performance.total_tokens.total_tokens > 0


async def test_single_run_correct_output() -> None:
    """Mock returning expected output should give exact_match=True."""
    scenario = _load_golden(_SCENARIO_01)
    mock_client = _mock_llm_client(transformed_data=scenario["expected_output"])
    config = BenchmarkConfig(
        num_runs=1,
        strategies=[ResolutionStrategy.DIRECT],
        modes=[BenchmarkMode.WITHOUT_SAFEGUARDS],
        scenario_ids=[_SCENARIO_01],
        delay_between_runs=0.0,
    )
    runner = BenchmarkRunner(config)
    with patch("sagai_mid.evaluation.runner.LLMClient", return_value=mock_client):
        report = await runner.run()

    run = report.scenario_summaries[0].runs[0]
    assert run.correctness.exact_match is True
    assert run.correctness.field_f1 == 1.0


async def test_single_run_error_handling() -> None:
    """LLM exception should populate error field, not crash."""
    mock_client = MagicMock(spec=LLMClient)
    mock_client.close = AsyncMock()
    mock_client.parse = AsyncMock(side_effect=RuntimeError("LLM down"))

    config = BenchmarkConfig(
        num_runs=1,
        strategies=[ResolutionStrategy.DIRECT],
        modes=[BenchmarkMode.WITHOUT_SAFEGUARDS],
        scenario_ids=[_SCENARIO_01],
        delay_between_runs=0.0,
    )
    runner = BenchmarkRunner(config)
    with patch("sagai_mid.evaluation.runner.LLMClient", return_value=mock_client):
        report = await runner.run()

    run = report.scenario_summaries[0].runs[0]
    assert run.error is not None
    assert "LLM down" in run.error


async def test_without_safeguards_skips() -> None:
    """WITHOUT_SAFEGUARDS mode should have safeguard_latency_ms == 0."""
    mock_client = _mock_llm_client()
    config = BenchmarkConfig(
        num_runs=1,
        strategies=[ResolutionStrategy.DIRECT],
        modes=[BenchmarkMode.WITHOUT_SAFEGUARDS],
        scenario_ids=[_SCENARIO_01],
        delay_between_runs=0.0,
    )
    runner = BenchmarkRunner(config)
    with patch("sagai_mid.evaluation.runner.LLMClient", return_value=mock_client):
        report = await runner.run()

    run = report.scenario_summaries[0].runs[0]
    assert run.performance.safeguard_latency_ms == 0.0
    assert run.safeguard_method is None


async def test_benchmark_report_structure() -> None:
    """Full run() returns a valid BenchmarkReport with expected structure."""
    mock_client = _mock_llm_client()
    config = BenchmarkConfig(
        num_runs=1,
        strategies=[ResolutionStrategy.DIRECT],
        modes=[BenchmarkMode.WITHOUT_SAFEGUARDS],
        scenario_ids=[_SCENARIO_01],
        delay_between_runs=0.0,
    )
    runner = BenchmarkRunner(config)
    with patch("sagai_mid.evaluation.runner.LLMClient", return_value=mock_client):
        report = await runner.run()

    assert report.config == config
    assert report.started_at <= report.finished_at
    assert report.model == "gpt-4o"
    assert len(report.scenario_summaries) == 1
    assert report.total_tokens_consumed > 0
    assert report.total_cost_usd > 0.0


async def test_cache_between_runs() -> None:
    """When cache_between_runs=True, second run should hit cache."""
    mock_client = _mock_llm_client()
    config = BenchmarkConfig(
        num_runs=2,
        strategies=[ResolutionStrategy.DIRECT],
        modes=[BenchmarkMode.WITHOUT_SAFEGUARDS],
        scenario_ids=[_SCENARIO_01],
        cache_between_runs=True,
        delay_between_runs=0.0,
    )
    runner = BenchmarkRunner(config)
    with patch("sagai_mid.evaluation.runner.LLMClient", return_value=mock_client):
        report = await runner.run()

    runs = report.scenario_summaries[0].runs
    assert len(runs) == 2
    # First run: cache miss; Second run: cache hit (mapping cached)
    assert runs[0].performance.cache_hit is False
    assert runs[1].performance.cache_hit is True
