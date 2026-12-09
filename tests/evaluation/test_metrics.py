"""Offline unit tests for evaluation metric functions."""

from __future__ import annotations

from sagai_mid.evaluation.metrics import (
    aggregate_scenario,
    compute_detection_metrics,
    compute_exact_match,
    compute_field_f1,
    compute_value_accuracy,
    estimate_cost,
)
from sagai_mid.evaluation.models import (
    BenchmarkMode,
    CorrectnessMetrics,
    PerformanceMetrics,
    SingleRunResult,
)
from sagai_mid.llm.schemas import TokenUsage
from sagai_mid.resolution import ResolutionStrategy
from sagai_mid.safeguards import SafeguardMethod

# ---------------------------------------------------------------------------
# compute_exact_match
# ---------------------------------------------------------------------------


def test_exact_match_identical() -> None:
    d = {"a": 1, "b": "hello", "c": [1, 2, 3]}
    assert compute_exact_match(d, d) is True


def test_exact_match_float_tolerance() -> None:
    actual = {"temp_f": 65.3}
    expected = {"temp_f": 65.30}
    assert compute_exact_match(actual, expected) is True


def test_exact_match_int_float_equal() -> None:
    actual = {"humidity": 72}
    expected = {"humidity": 72.0}
    assert compute_exact_match(actual, expected) is True


def test_exact_match_structural_diff() -> None:
    actual = {"a": 1}
    expected = {"a": 1, "b": 2}
    assert compute_exact_match(actual, expected) is False


def test_exact_match_value_diff() -> None:
    actual = {"a": 1}
    expected = {"a": 2}
    assert compute_exact_match(actual, expected) is False


def test_exact_match_nested() -> None:
    actual = {"location": {"name": "Amsterdam"}, "measurements": {"temp_f": 65.3}}
    expected = {"location": {"name": "Amsterdam"}, "measurements": {"temp_f": 65.3}}
    assert compute_exact_match(actual, expected) is True


# ---------------------------------------------------------------------------
# compute_field_f1
# ---------------------------------------------------------------------------


def test_field_f1_perfect() -> None:
    d = {"a": 1, "b": 2}
    p, r, f1 = compute_field_f1(d, d)
    assert p == 1.0
    assert r == 1.0
    assert f1 == 1.0


def test_field_f1_partial() -> None:
    actual = {"a": 1, "b": 2, "c": 3}
    expected = {"a": 1, "b": 2, "d": 4}
    p, r, f1 = compute_field_f1(actual, expected)
    # shared: {a, b}, actual has {a, b, c}, expected has {a, b, d}
    assert p == 2 / 3
    assert r == 2 / 3
    assert abs(f1 - 2 / 3) < 1e-9


def test_field_f1_empty() -> None:
    p, r, f1 = compute_field_f1({}, {})
    assert (p, r, f1) == (0.0, 0.0, 0.0)


def test_field_f1_nested() -> None:
    actual = {"location": {"name": "Amsterdam"}, "temp": 65.3}
    expected = {"location": {"name": "Amsterdam"}, "temp": 65.3}
    p, r, f1 = compute_field_f1(actual, expected)
    # Leaf paths: {"location.name", "temp"}
    assert p == 1.0
    assert r == 1.0
    assert f1 == 1.0


# ---------------------------------------------------------------------------
# compute_value_accuracy
# ---------------------------------------------------------------------------


def test_value_accuracy_perfect() -> None:
    d = {"a": 1, "b": "hello"}
    assert compute_value_accuracy(d, d) == 1.0


def test_value_accuracy_partial() -> None:
    actual = {"a": 1, "b": 2}
    expected = {"a": 1, "b": 999}
    assert compute_value_accuracy(actual, expected) == 0.5


def test_value_accuracy_float_tolerance() -> None:
    actual = {"temp": 65.3}
    expected = {"temp": 65.31}
    # Relative diff: |65.3 - 65.31| / 65.31 = ~0.00015 < 0.05
    assert compute_value_accuracy(actual, expected) == 1.0


# ---------------------------------------------------------------------------
# compute_detection_metrics
# ---------------------------------------------------------------------------


def test_detection_metrics_perfect() -> None:
    items = [
        {"source_path": "city", "target_path": "location.name"},
        {"source_path": "temp_c", "target_path": "temp_f"},
    ]
    p, r = compute_detection_metrics(items, items)
    assert p == 1.0
    assert r == 1.0


# ---------------------------------------------------------------------------
# estimate_cost
# ---------------------------------------------------------------------------


def test_cost_estimation() -> None:
    usage = TokenUsage(prompt_tokens=1_000_000, completion_tokens=1_000_000, total_tokens=2_000_000)
    cost = estimate_cost(usage)
    # $2.50/M input + $10.00/M output = $12.50
    assert abs(cost - 12.50) < 0.01


def test_cost_estimation_grok() -> None:
    usage = TokenUsage(prompt_tokens=1_000_000, completion_tokens=1_000_000, total_tokens=2_000_000)
    # grok-4-1-fast-reasoning: $0.20/M input + $0.50/M output = $0.70
    assert abs(estimate_cost(usage, model="grok-4-1-fast-reasoning") - 0.70) < 0.01
    # grok-4-1-fast-non-reasoning: same pricing
    assert abs(estimate_cost(usage, model="grok-4-1-fast-non-reasoning") - 0.70) < 0.01


def test_cost_estimation_unknown_model() -> None:
    usage = TokenUsage(prompt_tokens=1_000_000, completion_tokens=1_000_000, total_tokens=2_000_000)
    cost = estimate_cost(usage, model="some-unknown-model")
    # Falls back to default pricing: $2.50/M input + $10.00/M output = $12.50
    assert abs(cost - 12.50) < 0.01


# ---------------------------------------------------------------------------
# aggregate_scenario
# ---------------------------------------------------------------------------


def _make_run(
    *,
    run_index: int = 0,
    exact_match: bool = True,
    f1: float = 1.0,
    value_accuracy: float = 1.0,
    latency: float = 100.0,
    detect_latency: float = 0.0,
    resolve_latency: float = 0.0,
    safeguard_latency: float = 0.0,
    tokens: int = 150,
    cache_hit: bool = False,
    safeguard_method: SafeguardMethod | None = None,
    error: str | None = None,
) -> SingleRunResult:
    return SingleRunResult(
        scenario_id="test_scenario",
        run_index=run_index,
        strategy=ResolutionStrategy.DIRECT,
        mode=BenchmarkMode.WITH_SAFEGUARDS,
        correctness=CorrectnessMetrics(
            exact_match=exact_match,
            field_f1=f1,
            value_accuracy=value_accuracy,
        ),
        performance=PerformanceMetrics(
            detect_latency_ms=detect_latency,
            resolve_latency_ms=resolve_latency,
            safeguard_latency_ms=safeguard_latency,
            total_latency_ms=latency,
            total_tokens=TokenUsage(total_tokens=tokens),
            cache_hit=cache_hit,
        ),
        safeguard_method=safeguard_method,
        error=error,
    )


def test_aggregate_pass_at_1() -> None:
    runs = [
        _make_run(run_index=0, exact_match=True),
        _make_run(run_index=1, exact_match=True),
        _make_run(run_index=2, exact_match=False),
    ]
    summary = aggregate_scenario(runs, "test_scenario")
    assert abs(summary.pass_at_1 - 2 / 3) < 1e-9


def test_aggregate_mean_f1() -> None:
    runs = [
        _make_run(run_index=0, f1=0.8),
        _make_run(run_index=1, f1=1.0),
    ]
    summary = aggregate_scenario(runs, "test_scenario")
    assert abs(summary.mean_f1 - 0.9) < 1e-9


def test_aggregate_with_errors() -> None:
    runs = [
        _make_run(run_index=0, exact_match=True),
        _make_run(run_index=1, error="LLM failed"),
    ]
    summary = aggregate_scenario(runs, "test_scenario")
    # pass_at_1 = 1 passing / 2 total runs
    assert abs(summary.pass_at_1 - 0.5) < 1e-9
    # mean_f1 only from valid runs (1 valid)
    assert summary.mean_f1 == 1.0


def test_aggregate_empty_runs() -> None:
    """Empty runs list should not crash (Fix 1)."""
    summary = aggregate_scenario([], "empty_scenario")
    assert summary.scenario_id == "empty_scenario"
    assert summary.pass_at_1 == 0.0
    assert summary.mean_f1 == 0.0
    assert summary.runs == []


def test_aggregate_safeguard_rates() -> None:
    """Safeguard rates use sg_runs denominator, not total runs (Fix 2)."""
    runs = [
        _make_run(run_index=0, safeguard_method=SafeguardMethod.ENSEMBLE),
        _make_run(run_index=1, safeguard_method=SafeguardMethod.FALLBACK),
        _make_run(run_index=2, safeguard_method=None),  # no safeguard (WITHOUT_SAFEGUARDS mode)
        _make_run(run_index=3, error="LLM failed"),  # errored run
    ]
    summary = aggregate_scenario(runs, "test_scenario")
    # sg_runs = 2 (ENSEMBLE + FALLBACK), valid_runs = 3
    assert abs(summary.ensemble_trigger_rate - 0.5) < 1e-9  # 1/2
    assert abs(summary.fallback_trigger_rate - 0.5) < 1e-9  # 1/2


def test_aggregate_cache_hit_rate() -> None:
    """Cache hit rate uses valid_runs denominator, not total runs (Fix 2)."""
    runs = [
        _make_run(run_index=0, cache_hit=True),
        _make_run(run_index=1, cache_hit=False),
        _make_run(run_index=2, error="LLM failed"),  # errored, excluded
    ]
    summary = aggregate_scenario(runs, "test_scenario")
    # valid_runs = 2, cache_hits = 1
    assert abs(summary.cache_hit_rate - 0.5) < 1e-9


# ---------------------------------------------------------------------------
# value_accuracy — integer/float/bool edge cases (Fix 3)
# ---------------------------------------------------------------------------


def test_value_accuracy_int_exact() -> None:
    """Epoch timestamps (large ints) must match exactly — no tolerance."""
    actual = {"recorded_at": 1782225000}
    expected = {"recorded_at": 1787000000}  # ~61 days off
    # Old 5% tolerance would pass this: diff/expected ≈ 0.27% < 5%
    # New exact int comparison correctly rejects it
    assert compute_value_accuracy(actual, expected) == 0.0


def test_value_accuracy_int_match() -> None:
    """Identical integers should match."""
    actual = {"recorded_at": 1782225000, "count": 42}
    expected = {"recorded_at": 1782225000, "count": 42}
    assert compute_value_accuracy(actual, expected) == 1.0


def test_value_accuracy_mixed_int_float() -> None:
    """int 72 vs float 72.0 should match (falls through to float comparison)."""
    actual = {"humidity": 72}
    expected = {"humidity": 72.0}
    assert compute_value_accuracy(actual, expected) == 1.0


def test_value_accuracy_bool_guarded() -> None:
    """Bools compare as bools, not as ints — True != False even though 1 != 0."""
    actual = {"flag": True, "active": False}
    expected = {"flag": False, "active": True}
    # Both mismatch: True != False, False != True
    assert compute_value_accuracy(actual, expected) == 0.0


# ---------------------------------------------------------------------------
# Bug 1: significant_digits rounding
# ---------------------------------------------------------------------------


def test_exact_match_significant_digits_rounding() -> None:
    """72.44 vs 72.4 should match with significant_digits=1 (Bug 1)."""
    actual = {"humidity": 72.44}
    expected = {"humidity": 72.4}
    assert compute_exact_match(actual, expected) is True


def test_exact_match_significant_digits_still_strict() -> None:
    """65.3 vs 65.4 should still fail — rounding to 1 decimal: 65.3 != 65.4."""
    actual = {"temp_f": 65.3}
    expected = {"temp_f": 65.4}
    assert compute_exact_match(actual, expected) is False


# ---------------------------------------------------------------------------
# Bug 2: Array order in value_accuracy
# ---------------------------------------------------------------------------


def test_value_accuracy_reordered_list() -> None:
    """Reordered list elements should match (Bug 2)."""
    actual = {"tags": ["b", "a"]}
    expected = {"tags": ["a", "b"]}
    assert compute_value_accuracy(actual, expected) == 1.0


def test_value_accuracy_different_length_list() -> None:
    """Different-length lists should not match."""
    actual = {"tags": ["a", "b", "c"]}
    expected = {"tags": ["a", "b"]}
    assert compute_value_accuracy(actual, expected) == 0.0


# ---------------------------------------------------------------------------
# Bug 3: Detection path normalization
# ---------------------------------------------------------------------------


def test_detection_metrics_with_dollar_prefix() -> None:
    """$.city should match city after normalization (Bug 3)."""
    detected = [{"source_path": "$.city", "target_path": "$.location.name"}]
    expected = [{"source_path": "city", "target_path": "location.name"}]
    p, r = compute_detection_metrics(detected, expected)
    assert p == 1.0
    assert r == 1.0


def test_aggregate_detection_metrics() -> None:
    """Mean detection precision/recall computed correctly (Fix 2)."""
    runs = [
        SingleRunResult(
            scenario_id="test_scenario",
            run_index=0,
            strategy=ResolutionStrategy.DIRECT,
            mode=BenchmarkMode.WITH_SAFEGUARDS,
            correctness=CorrectnessMetrics(detection_precision=0.8, detection_recall=1.0),
        ),
        SingleRunResult(
            scenario_id="test_scenario",
            run_index=1,
            strategy=ResolutionStrategy.DIRECT,
            mode=BenchmarkMode.WITH_SAFEGUARDS,
            correctness=CorrectnessMetrics(detection_precision=0.6, detection_recall=0.8),
        ),
    ]
    summary = aggregate_scenario(runs, "test_scenario")
    assert abs(summary.mean_detection_precision - 0.7) < 1e-9
    assert abs(summary.mean_detection_recall - 0.9) < 1e-9


def test_aggregate_detection_metrics_empty() -> None:
    """Detection precision/recall default to 0.0 with no valid runs (Fix 2)."""
    runs = [
        SingleRunResult(
            scenario_id="test_scenario",
            run_index=0,
            strategy=ResolutionStrategy.DIRECT,
            mode=BenchmarkMode.WITH_SAFEGUARDS,
            error="LLM failed",
        ),
    ]
    summary = aggregate_scenario(runs, "test_scenario")
    assert summary.mean_detection_precision == 0.0
    assert summary.mean_detection_recall == 0.0


def test_aggregate_per_stage_latency() -> None:
    """Per-stage latency means are computed from valid runs only."""
    runs = [
        _make_run(run_index=0, detect_latency=50.0, resolve_latency=200.0, safeguard_latency=30.0),
        _make_run(run_index=1, detect_latency=70.0, resolve_latency=300.0, safeguard_latency=50.0),
        _make_run(run_index=2, error="LLM failed"),  # excluded from means
    ]
    summary = aggregate_scenario(runs, "test_scenario")
    assert abs(summary.mean_detect_latency_ms - 60.0) < 1e-9
    assert abs(summary.mean_resolve_latency_ms - 250.0) < 1e-9
    assert abs(summary.mean_safeguard_latency_ms - 40.0) < 1e-9


def test_detection_metrics_mixed_prefix() -> None:
    """Mixed prefixed/bare paths should match (Bug 3)."""
    detected = [
        {"source_path": "$.temp_c", "target_path": "temp_f"},
        {"source_path": "city", "target_path": "$.location.name"},
    ]
    expected = [
        {"source_path": "temp_c", "target_path": "$.temp_f"},
        {"source_path": "$.city", "target_path": "location.name"},
    ]
    p, r = compute_detection_metrics(detected, expected)
    assert p == 1.0
    assert r == 1.0
