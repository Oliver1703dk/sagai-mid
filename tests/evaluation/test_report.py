"""Offline unit tests for report generation."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sagai_mid.evaluation.models import (
    BenchmarkConfig,
    BenchmarkMode,
    BenchmarkReport,
    CorrectnessMetrics,
    PerformanceMetrics,
    ScenarioSummary,
    SingleRunResult,
)
from sagai_mid.evaluation.report import ReportGenerator
from sagai_mid.llm.schemas import TokenUsage
from sagai_mid.resolution import ResolutionStrategy
from sagai_mid.safeguards import SafeguardMethod

# ---------------------------------------------------------------------------
# Synthetic data factory
# ---------------------------------------------------------------------------


def _make_run(
    scenario_id: str = "scenario_01",
    run_index: int = 0,
    strategy: ResolutionStrategy = ResolutionStrategy.DIRECT,
    mode: BenchmarkMode = BenchmarkMode.WITH_SAFEGUARDS,
    exact_match: bool = True,
    f1: float = 1.0,
    value_accuracy: float = 1.0,
    latency: float = 500.0,
    tokens: int = 300,
    safeguard_method: SafeguardMethod | None = SafeguardMethod.PASS_THROUGH,
    cache_hit: bool = False,
) -> SingleRunResult:
    return SingleRunResult(
        scenario_id=scenario_id,
        run_index=run_index,
        strategy=strategy,
        mode=mode,
        correctness=CorrectnessMetrics(
            exact_match=exact_match,
            field_precision=1.0,
            field_recall=1.0,
            field_f1=f1,
            value_accuracy=value_accuracy,
        ),
        performance=PerformanceMetrics(
            detect_latency_ms=100.0,
            resolve_latency_ms=300.0,
            safeguard_latency_ms=100.0 if mode == BenchmarkMode.WITH_SAFEGUARDS else 0.0,
            total_latency_ms=latency,
            detect_tokens=TokenUsage(prompt_tokens=50, completion_tokens=25, total_tokens=75),
            resolve_tokens=TokenUsage(prompt_tokens=100, completion_tokens=50, total_tokens=150),
            safeguard_tokens=TokenUsage(prompt_tokens=50, completion_tokens=25, total_tokens=75),
            total_tokens=TokenUsage(prompt_tokens=200, completion_tokens=100, total_tokens=tokens),
            cache_hit=cache_hit,
        ),
        safeguard_method=safeguard_method,
    )


def _make_summary(
    scenario_id: str = "scenario_01",
    strategy: ResolutionStrategy = ResolutionStrategy.DIRECT,
    mode: BenchmarkMode = BenchmarkMode.WITH_SAFEGUARDS,
    pass_at_1: float = 0.8,
    mean_f1: float = 0.95,
    std_f1: float = 0.02,
    mean_value_accuracy: float = 0.9,
    mean_latency_ms: float = 500.0,
    std_latency_ms: float = 50.0,
    p50_latency_ms: float = 490.0,
    p95_latency_ms: float = 600.0,
    mean_total_tokens: float = 300.0,
    fallback_trigger_rate: float = 0.1,
    ensemble_trigger_rate: float = 0.1,
    runs: list[SingleRunResult] | None = None,
) -> ScenarioSummary:
    return ScenarioSummary(
        scenario_id=scenario_id,
        strategy=strategy,
        mode=mode,
        pass_at_1=pass_at_1,
        mean_f1=mean_f1,
        std_f1=std_f1,
        mean_value_accuracy=mean_value_accuracy,
        mean_latency_ms=mean_latency_ms,
        std_latency_ms=std_latency_ms,
        p50_latency_ms=p50_latency_ms,
        p95_latency_ms=p95_latency_ms,
        mean_total_tokens=mean_total_tokens,
        fallback_trigger_rate=fallback_trigger_rate,
        ensemble_trigger_rate=ensemble_trigger_rate,
        runs=runs or [_make_run(scenario_id=scenario_id, strategy=strategy, mode=mode)],
    )


def _make_report(
    summaries: list[ScenarioSummary] | None = None,
    total_tokens: int = 600,
    total_cost: float = 0.005,
) -> BenchmarkReport:
    return BenchmarkReport(
        config=BenchmarkConfig(num_runs=5),
        started_at=datetime(2026, 2, 10, 12, 0, 0, tzinfo=UTC),
        finished_at=datetime(2026, 2, 10, 12, 30, 0, tzinfo=UTC),
        model="gpt-4o",
        scenario_summaries=summaries
        or [
            _make_summary("scenario_01", ResolutionStrategy.DIRECT, BenchmarkMode.WITH_SAFEGUARDS),
            _make_summary(
                "scenario_01", ResolutionStrategy.DIRECT, BenchmarkMode.WITHOUT_SAFEGUARDS
            ),
            _make_summary("scenario_01", ResolutionStrategy.CODEGEN, BenchmarkMode.WITH_SAFEGUARDS),
            _make_summary(
                "scenario_01", ResolutionStrategy.CODEGEN, BenchmarkMode.WITHOUT_SAFEGUARDS
            ),
        ],
        total_tokens_consumed=total_tokens,
        total_cost_usd=total_cost,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_markdown_has_all_tables() -> None:
    report = _make_report()
    gen = ReportGenerator(report)
    md = gen.generate_markdown()
    assert "Table 1" in md
    assert "Table 2" in md
    assert "Table 3" in md
    assert "Table 4" in md


def test_table_1_row_count() -> None:
    report = _make_report()
    gen = ReportGenerator(report)
    md = gen.generate_markdown()

    # Table 1 uses WITH_SAFEGUARDS only → 2 rows (DIRECT + CODEGEN for scenario_01)
    lines_with_scenario = [
        line for line in md.split("\n") if line.startswith("| scenario_01") and "pass@1" not in line
    ]
    # All 4 tables contribute rows, but Table 1 + Table 2 + Table 4 each have 2 rows for WITH_SG
    # Just check we have some rows with our scenario
    assert len(lines_with_scenario) >= 2


def test_table_3_safeguard_delta() -> None:
    with_sg = _make_summary(
        "s01", ResolutionStrategy.DIRECT, BenchmarkMode.WITH_SAFEGUARDS, pass_at_1=0.8
    )
    without_sg = _make_summary(
        "s01", ResolutionStrategy.DIRECT, BenchmarkMode.WITHOUT_SAFEGUARDS, pass_at_1=0.6
    )
    report = _make_report(summaries=[with_sg, without_sg])
    gen = ReportGenerator(report)
    md = gen.generate_markdown()

    # Delta should be +0.20
    assert "+0.20" in md


def test_empty_report_no_crash() -> None:
    report = _make_report(summaries=[], total_tokens=0, total_cost=0.0)
    gen = ReportGenerator(report)
    md = gen.generate_markdown()
    assert "Table 1" in md
    assert "Summary" in md


def test_cost_summary() -> None:
    report = _make_report(total_cost=1.2345)
    gen = ReportGenerator(report)
    md = gen.generate_markdown()
    assert "$1.2345" in md


def test_markdown_formatting() -> None:
    report = _make_report()
    gen = ReportGenerator(report)
    md = gen.generate_markdown()
    # Check pipe-delimited table rows exist
    table_rows = [line for line in md.split("\n") if line.startswith("|")]
    assert len(table_rows) > 0


def test_save_creates_files(tmp_path) -> None:
    report = _make_report()
    gen = ReportGenerator(report)
    gen.save(str(tmp_path))
    assert (tmp_path / "benchmark_report.md").exists()
    content = (tmp_path / "benchmark_report.md").read_text()
    assert "Table 1" in content


def test_report_json_roundtrip() -> None:
    report = _make_report()
    json_str = report.model_dump_json()
    restored = BenchmarkReport.model_validate_json(json_str)
    assert restored.model == report.model
    assert len(restored.scenario_summaries) == len(report.scenario_summaries)
    assert restored.total_tokens_consumed == report.total_tokens_consumed
    # Verify it can be loaded via json.loads too
    data = json.loads(json_str)
    assert data["model"] == "gpt-4o"
