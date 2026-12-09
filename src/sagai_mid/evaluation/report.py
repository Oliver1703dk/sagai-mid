"""Report generator — produces markdown tables from benchmark results."""

from __future__ import annotations

import statistics
from pathlib import Path

from sagai_mid.evaluation.metrics import estimate_cost
from sagai_mid.evaluation.models import BenchmarkMode, BenchmarkReport, ScenarioSummary


class ReportGenerator:
    """Reads a BenchmarkReport and produces markdown tables for the paper's Section V."""

    def __init__(self, report: BenchmarkReport) -> None:
        self._report = report

    def generate_markdown(self) -> str:
        """Produce the full markdown report with four tables plus a summary."""
        sections = [
            "# SAGAI-MID Benchmark Report",
            "",
            f"**Provider**: {self._report.provider}",
            f"**Model**: {self._report.model}",
            f"**Runs per scenario**: {self._report.config.num_runs}",
            f"**Started**: {self._report.started_at.isoformat()}",
            f"**Finished**: {self._report.finished_at.isoformat()}",
            "",
            self._table_1_correctness(),
            self._table_2_performance(),
            self._table_3_safeguard_impact(),
            self._table_4_reliability(),
            self._summary_section(),
        ]
        return "\n".join(sections)

    def save(self, output_dir: str) -> None:
        """Write benchmark_report.md to output_dir."""
        path = Path(output_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / "benchmark_report.md").write_text(self.generate_markdown(), encoding="utf-8")

    # ------------------------------------------------------------------
    # Table builders
    # ------------------------------------------------------------------

    def _get_summaries(self, mode: BenchmarkMode) -> list[ScenarioSummary]:
        """Filter summaries by mode."""
        return [s for s in self._report.scenario_summaries if s.mode == mode]

    def _table_1_correctness(self) -> str:
        """Table 1: Per-Scenario Correctness (DIRECT vs CODEGEN)."""
        lines = [
            "## Table 1: Per-Scenario Correctness",
            "",
            "| Scenario | Strategy | pass@1 | Mean F1 | Value Acc. | Det. Prec. | Det. Recall |",
            "|----------|----------|--------|---------|------------|------------|-------------|",
        ]
        summaries = self._get_summaries(BenchmarkMode.WITH_SAFEGUARDS)
        for s in summaries:
            lines.append(
                f"| {s.scenario_id} | {s.strategy} | {s.pass_at_1:.2f} "
                f"| {s.mean_f1:.3f} | {s.mean_value_accuracy:.3f} "
                f"| {s.mean_detection_precision:.3f} | {s.mean_detection_recall:.3f} |"
            )
        # Aggregate mean rows per strategy
        lines.extend(self._aggregate_rows(summaries, self._correctness_row))
        lines.append("")
        return "\n".join(lines)

    def _table_2_performance(self) -> str:
        """Table 2: Performance Metrics."""
        lines = [
            "## Table 2: Performance Metrics",
            "",
            "| Scenario | Strategy | Mean Latency (ms) | P95 Latency (ms) "
            "| Mean Tokens | Est. Cost ($) |",
            "|----------|----------|--------------------|-------------------"
            "|-------------|---------------|",
        ]
        summaries = self._get_summaries(BenchmarkMode.WITH_SAFEGUARDS)
        for s in summaries:
            avg_cost = self._avg_cost(s)
            lines.append(
                f"| {s.scenario_id} | {s.strategy} | {s.mean_latency_ms:.0f} "
                f"| {s.p95_latency_ms:.0f} | {s.mean_total_tokens:.0f} "
                f"| {avg_cost:.4f} |"
            )
        # Aggregate mean rows per strategy
        lines.extend(self._aggregate_rows(summaries, self._performance_row))
        lines.append("")
        return "\n".join(lines)

    def _table_3_safeguard_impact(self) -> str:
        """Table 3: Safeguard Impact — compares WITH vs WITHOUT modes."""
        with_sg = {
            (s.scenario_id, s.strategy): s
            for s in self._get_summaries(BenchmarkMode.WITH_SAFEGUARDS)
        }
        without_sg = {
            (s.scenario_id, s.strategy): s
            for s in self._get_summaries(BenchmarkMode.WITHOUT_SAFEGUARDS)
        }

        lines = [
            "## Table 3: Safeguard Impact",
            "",
            "| Scenario | Strategy | pass@1 (no SG) | pass@1 (with SG) "
            "| Delta | Ensemble % | Fallback % |",
            "|----------|----------|----------------|-------------------"
            "|-------|------------|------------|",
        ]

        all_keys = sorted(with_sg.keys(), key=lambda k: (k[0], 0 if str(k[1]) == "DIRECT" else 1))
        for key in all_keys:
            ws = with_sg[key]
            wo = without_sg.get(key)
            pass_wo = wo.pass_at_1 if wo else 0.0
            pass_ws = ws.pass_at_1
            delta = pass_ws - pass_wo
            lines.append(
                f"| {key[0]} | {key[1]} | {pass_wo:.2f} | {pass_ws:.2f} "
                f"| {delta:+.2f} | {ws.ensemble_trigger_rate:.0%} "
                f"| {ws.fallback_trigger_rate:.0%} |"
            )
        lines.append("")
        return "\n".join(lines)

    def _table_4_reliability(self) -> str:
        """Table 4: Reliability (Consistency across runs)."""
        lines = [
            "## Table 4: Reliability",
            "",
            "| Scenario | Strategy | F1 Std Dev | Latency Std Dev (ms) | pass@1 |",
            "|----------|----------|------------|----------------------|--------|",
        ]
        for s in self._get_summaries(BenchmarkMode.WITH_SAFEGUARDS):
            lines.append(
                f"| {s.scenario_id} | {s.strategy} | {s.std_f1:.4f} "
                f"| {s.std_latency_ms:.0f} | {s.pass_at_1:.2f} |"
            )
        lines.append("")
        return "\n".join(lines)

    def _summary_section(self) -> str:
        """Overall summary section."""
        r = self._report
        lines = [
            "## Summary",
            "",
            f"- **Total tokens consumed**: {r.total_tokens_consumed:,}",
            f"- **Total estimated cost**: ${r.total_cost_usd:.4f}",
            f"- **Scenarios evaluated**: {len({s.scenario_id for s in r.scenario_summaries})}",
            f"- **Total scenario-strategy-mode combinations**: {len(r.scenario_summaries)}",
            "",
        ]
        return "\n".join(lines)

    def _avg_cost(self, s: ScenarioSummary) -> float:
        """Compute average cost per run from a ScenarioSummary."""
        valid = [r for r in s.runs if r.error is None]
        if not valid:
            return 0.0
        return sum(
            estimate_cost(r.performance.total_tokens, self._report.model) for r in valid
        ) / len(valid)

    # ------------------------------------------------------------------
    # Aggregate row helpers
    # ------------------------------------------------------------------

    def _aggregate_rows(
        self,
        summaries: list[ScenarioSummary],
        row_fn: object,
    ) -> list[str]:
        """Group summaries by strategy and append mean rows."""
        from collections import defaultdict

        by_strategy: dict[str, list[ScenarioSummary]] = defaultdict(list)
        for s in summaries:
            by_strategy[str(s.strategy)].append(s)

        lines: list[str] = []
        for strategy in ["DIRECT", "CODEGEN"]:
            group = by_strategy.get(strategy, [])
            if group:
                lines.append(row_fn(strategy, group))  # type: ignore[operator]
        return lines

    def _correctness_row(self, strategy: str, group: list[ScenarioSummary]) -> str:
        """Mean correctness row for one strategy."""
        return (
            f"| **Mean** | **{strategy}** "
            f"| **{statistics.mean(s.pass_at_1 for s in group):.2f}** "
            f"| **{statistics.mean(s.mean_f1 for s in group):.3f}** "
            f"| **{statistics.mean(s.mean_value_accuracy for s in group):.3f}** "
            f"| **{statistics.mean(s.mean_detection_precision for s in group):.3f}** "
            f"| **{statistics.mean(s.mean_detection_recall for s in group):.3f}** |"
        )

    def _performance_row(self, strategy: str, group: list[ScenarioSummary]) -> str:
        """Mean performance row for one strategy."""
        costs = [self._avg_cost(s) for s in group]
        return (
            f"| **Mean** | **{strategy}** "
            f"| **{statistics.mean(s.mean_latency_ms for s in group):.0f}** "
            f"| **{statistics.mean(s.p95_latency_ms for s in group):.0f}** "
            f"| **{statistics.mean(s.mean_total_tokens for s in group):.0f}** "
            f"| **{statistics.mean(costs):.4f}** |"
        )
