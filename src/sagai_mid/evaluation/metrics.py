"""Pure metric-computation functions (no I/O, no async).

All functions are deterministic and trivially testable.
"""

from __future__ import annotations

import math
import statistics
from typing import Any

from deepdiff import DeepDiff

from sagai_mid.evaluation.models import (
    BenchmarkMode,
    ScenarioSummary,
    SingleRunResult,
)
from sagai_mid.llm.schemas import TokenUsage
from sagai_mid.resolution import ResolutionStrategy
from sagai_mid.safeguards import SafeguardMethod

# Per-model pricing (USD per 1M tokens): {model_prefix: (input, output)}
# Longer prefixes are checked first so "gpt-5-nano" matches before "gpt-5".
_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o": (2.50, 10.00),
    "gpt-5-nano": (0.05, 0.40),
    "gpt-5.2": (1.75, 14.00),
    "gpt-5": (1.25, 10.00),
    "grok-4-1-fast-reasoning": (0.20, 0.50),
    "grok-4-1-fast-non-reasoning": (0.20, 0.50),
}
_DEFAULT_PRICING: tuple[float, float] = (2.50, 10.00)


# ---------------------------------------------------------------------------
# Exact match
# ---------------------------------------------------------------------------


def compute_exact_match(actual: dict, expected: dict) -> bool:  # type: ignore[type-arg]
    """Deep equality with float tolerance and int/float equivalence."""
    diff = DeepDiff(
        actual,
        expected,
        significant_digits=1,
        ignore_order=True,
        ignore_numeric_type_changes=True,
    )
    return len(diff) == 0


# ---------------------------------------------------------------------------
# Field F1
# ---------------------------------------------------------------------------


def _extract_leaf_paths(d: Any, prefix: str = "") -> set[str]:
    """Extract dot-separated leaf-key paths from a nested dict."""
    paths: set[str] = set()
    if isinstance(d, dict):
        for key, value in d.items():
            full_path = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                paths.update(_extract_leaf_paths(value, full_path))
            else:
                paths.add(full_path)
    return paths


def compute_field_f1(
    actual: dict,
    expected: dict,  # type: ignore[type-arg]
) -> tuple[float, float, float]:
    """Compute (precision, recall, F1) based on leaf-key overlap."""
    actual_keys = _extract_leaf_paths(actual)
    expected_keys = _extract_leaf_paths(expected)

    if not actual_keys and not expected_keys:
        return (0.0, 0.0, 0.0)

    true_pos = actual_keys & expected_keys
    precision = len(true_pos) / len(actual_keys) if actual_keys else 0.0
    recall = len(true_pos) / len(expected_keys) if expected_keys else 0.0

    if precision + recall == 0:
        return (0.0, 0.0, 0.0)

    f1 = 2 * precision * recall / (precision + recall)
    return (precision, recall, f1)


# ---------------------------------------------------------------------------
# Value accuracy
# ---------------------------------------------------------------------------


def _extract_leaf_values(d: Any, prefix: str = "") -> dict[str, Any]:
    """Extract dot-separated leaf-key → value mapping."""
    values: dict[str, Any] = {}
    if isinstance(d, dict):
        for key, value in d.items():
            full_path = f"{prefix}.{key}" if prefix else key
            if isinstance(value, dict):
                values.update(_extract_leaf_values(value, full_path))
            else:
                values[full_path] = value
    return values


def _values_match(a: Any, b: Any, tolerance: float) -> bool:
    """Check if two values match, with float tolerance for numeric types.

    Booleans compare by identity (bool is a subclass of int in Python).
    Integers compare exactly (prevents epoch timestamp tolerance masking).
    Floats use relative tolerance.
    """
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int):
            return a == b  # epochs, counts, IDs: exact
        if b == 0:
            return abs(a - b) <= tolerance
        return abs(a - b) / max(abs(b), 1e-9) <= tolerance
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        try:
            return sorted(a) == sorted(b)
        except TypeError:
            return a == b
    return a == b


def compute_value_accuracy(
    actual: dict,
    expected: dict,
    tolerance: float = 0.01,  # type: ignore[type-arg]
) -> float:
    """Fraction of shared leaf fields where values match within tolerance."""
    actual_vals = _extract_leaf_values(actual)
    expected_vals = _extract_leaf_values(expected)

    shared_keys = set(actual_vals) & set(expected_vals)
    if not shared_keys:
        return 0.0

    matches = sum(
        1 for k in shared_keys if _values_match(actual_vals[k], expected_vals[k], tolerance)
    )
    return matches / len(shared_keys)


# ---------------------------------------------------------------------------
# Detection metrics
# ---------------------------------------------------------------------------


def _normalize_path(path: str) -> str:
    """Strip leading '$.' or '$' prefix from JSON paths for comparison."""
    if path.startswith("$."):
        return path[2:]
    if path.startswith("$"):
        return path[1:]
    return path


def compute_detection_metrics(
    detected: list[dict],
    expected: list[dict],  # type: ignore[type-arg]
) -> tuple[float, float]:
    """Compare (source_path, target_path) pairs. Returns (precision, recall)."""
    detected_pairs = {
        (_normalize_path(d["source_path"]), _normalize_path(d["target_path"])) for d in detected
    }
    expected_pairs = {
        (_normalize_path(e["source_path"]), _normalize_path(e["target_path"])) for e in expected
    }

    if not detected_pairs and not expected_pairs:
        return (1.0, 1.0)  # nothing to detect, nothing detected

    true_pos = detected_pairs & expected_pairs
    precision = len(true_pos) / len(detected_pairs) if detected_pairs else 0.0
    recall = len(true_pos) / len(expected_pairs) if expected_pairs else 0.0
    return (precision, recall)


# ---------------------------------------------------------------------------
# Cost estimation
# ---------------------------------------------------------------------------


def _lookup_pricing(model: str) -> tuple[float, float]:
    """Find pricing by longest matching prefix (e.g. 'gpt-4o-2024-08-06' → 'gpt-4o')."""
    for prefix in sorted(_PRICING, key=len, reverse=True):
        if model.startswith(prefix):
            return _PRICING[prefix]
    return _DEFAULT_PRICING


def estimate_cost(usage: TokenUsage, model: str = "gpt-4o") -> float:
    """Estimate USD cost based on per-model pricing."""
    input_per_m, output_per_m = _lookup_pricing(model)
    input_cost = (usage.prompt_tokens / 1_000_000) * input_per_m
    output_cost = (usage.completion_tokens / 1_000_000) * output_per_m
    return input_cost + output_cost


# ---------------------------------------------------------------------------
# Scenario aggregation
# ---------------------------------------------------------------------------


def aggregate_scenario(runs: list[SingleRunResult], scenario_id: str) -> ScenarioSummary:
    """Compute aggregated metrics from individual run results."""
    if not runs:
        return ScenarioSummary(
            scenario_id=scenario_id,
            strategy=ResolutionStrategy.DIRECT,
            mode=BenchmarkMode.WITH_SAFEGUARDS,
            runs=runs,
        )

    # Filter out errored runs for metric computation
    valid_runs = [r for r in runs if r.error is None]

    strategy = runs[0].strategy
    mode = runs[0].mode

    # pass@1: fraction of valid runs with exact_match
    pass_at_1 = sum(1 for r in valid_runs if r.correctness.exact_match) / len(runs) if runs else 0.0

    # F1 statistics
    f1_values = [r.correctness.field_f1 for r in valid_runs]
    mean_f1 = statistics.mean(f1_values) if f1_values else 0.0
    std_f1 = statistics.stdev(f1_values) if len(f1_values) >= 2 else 0.0

    # Value accuracy
    va_values = [r.correctness.value_accuracy for r in valid_runs]
    mean_va = statistics.mean(va_values) if va_values else 0.0

    # Latency statistics
    latencies = [r.performance.total_latency_ms for r in valid_runs]
    mean_lat = statistics.mean(latencies) if latencies else 0.0
    std_lat = statistics.stdev(latencies) if len(latencies) >= 2 else 0.0
    sorted_lat = sorted(latencies) if latencies else [0.0]
    p50 = _percentile(sorted_lat, 50)
    p95 = _percentile(sorted_lat, 95)

    # Per-stage latency means
    mean_detect_lat = (
        statistics.mean([r.performance.detect_latency_ms for r in valid_runs])
        if valid_runs
        else 0.0
    )
    mean_resolve_lat = (
        statistics.mean([r.performance.resolve_latency_ms for r in valid_runs])
        if valid_runs
        else 0.0
    )
    mean_safeguard_lat = (
        statistics.mean([r.performance.safeguard_latency_ms for r in valid_runs])
        if valid_runs
        else 0.0
    )

    # Token usage
    token_totals = [r.performance.total_tokens.total_tokens for r in valid_runs]
    mean_tokens = statistics.mean(token_totals) if token_totals else 0.0

    # Safeguard method rates (denominator = runs where safeguards were active)
    sg_runs = [r for r in valid_runs if r.safeguard_method is not None]
    fallback_rate = (
        sum(1 for r in sg_runs if r.safeguard_method == SafeguardMethod.FALLBACK) / len(sg_runs)
        if sg_runs
        else 0.0
    )
    ensemble_rate = (
        sum(1 for r in sg_runs if r.safeguard_method == SafeguardMethod.ENSEMBLE) / len(sg_runs)
        if sg_runs
        else 0.0
    )

    # Detection precision/recall
    det_prec = [r.correctness.detection_precision for r in valid_runs]
    det_rec = [r.correctness.detection_recall for r in valid_runs]
    mean_det_prec = statistics.mean(det_prec) if det_prec else 0.0
    mean_det_rec = statistics.mean(det_rec) if det_rec else 0.0

    # Cache hit rate (denominator = valid runs only)
    cache_hits = sum(1 for r in valid_runs if r.performance.cache_hit)
    cache_hit_rate = cache_hits / len(valid_runs) if valid_runs else 0.0

    return ScenarioSummary(
        scenario_id=scenario_id,
        strategy=strategy,
        mode=mode,
        pass_at_1=pass_at_1,
        mean_f1=mean_f1,
        std_f1=std_f1,
        mean_value_accuracy=mean_va,
        mean_latency_ms=mean_lat,
        std_latency_ms=std_lat,
        p50_latency_ms=p50,
        p95_latency_ms=p95,
        mean_detect_latency_ms=mean_detect_lat,
        mean_resolve_latency_ms=mean_resolve_lat,
        mean_safeguard_latency_ms=mean_safeguard_lat,
        mean_total_tokens=mean_tokens,
        fallback_trigger_rate=fallback_rate,
        ensemble_trigger_rate=ensemble_rate,
        mean_detection_precision=mean_det_prec,
        mean_detection_recall=mean_det_rec,
        cache_hit_rate=cache_hit_rate,
        runs=runs,
    )


def _percentile(sorted_values: list[float], pct: float) -> float:
    """Compute a percentile from pre-sorted values."""
    if not sorted_values:
        return 0.0
    k = (pct / 100) * (len(sorted_values) - 1)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_values[int(k)]
    return sorted_values[f] * (c - k) + sorted_values[c] * (k - f)
