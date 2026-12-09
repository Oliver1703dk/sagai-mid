"""Evaluation & benchmarking framework for SAGAI-MID.

Re-exports the main public types for convenient access::

    from sagai_mid.evaluation import BenchmarkRunner, BenchmarkConfig, ReportGenerator
"""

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
    BenchmarkConfig,
    BenchmarkMode,
    BenchmarkReport,
    CorrectnessMetrics,
    PerformanceMetrics,
    ScenarioSummary,
    SingleRunResult,
)
from sagai_mid.evaluation.report import ReportGenerator
from sagai_mid.evaluation.runner import BenchmarkRunner

__all__ = [
    "BenchmarkConfig",
    "BenchmarkMode",
    "BenchmarkReport",
    "BenchmarkRunner",
    "CorrectnessMetrics",
    "PerformanceMetrics",
    "ReportGenerator",
    "ScenarioSummary",
    "SingleRunResult",
    "aggregate_scenario",
    "compute_detection_metrics",
    "compute_exact_match",
    "compute_field_f1",
    "compute_value_accuracy",
    "estimate_cost",
]
