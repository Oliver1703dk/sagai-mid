"""Benchmark runner — orchestrates scenario execution with timing + token tracking."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import TypeVar

from pydantic import BaseModel

from sagai_mid.config import Settings
from sagai_mid.detection import detect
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
from sagai_mid.llm.client import LLMClient
from sagai_mid.llm.schemas import LLMResult, TokenUsage
from sagai_mid.resolution import ResolutionStrategy, resolve
from sagai_mid.resolution.cache import MappingCache
from sagai_mid.safeguards import SafeguardMethod, safeguard

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Golden fixture directory
GOLDEN_DIR = Path(__file__).resolve().parent.parent.parent.parent / "tests" / "golden"


# ---------------------------------------------------------------------------
# TrackedLLMClient — intercepts parse() to accumulate per-stage token usage
# ---------------------------------------------------------------------------


def _merge_usage(a: TokenUsage, b: TokenUsage) -> TokenUsage:
    """Sum two TokenUsage instances."""
    return TokenUsage(
        prompt_tokens=a.prompt_tokens + b.prompt_tokens,
        completion_tokens=a.completion_tokens + b.completion_tokens,
        total_tokens=a.total_tokens + b.total_tokens,
    )


class TrackedLLMClient:
    """Wraps LLMClient to accumulate per-stage token usage.

    Duck-types as LLMClient (only ``parse()`` and ``close()`` are called
    by the pipeline).
    """

    def __init__(self, inner: LLMClient) -> None:
        self._inner = inner
        self._stage_usage: dict[str, TokenUsage] = {}
        self._current_stage = "unknown"

    def set_stage(self, name: str) -> None:
        """Set the current pipeline stage name for token attribution."""
        self._current_stage = name
        self._stage_usage.setdefault(name, TokenUsage())

    async def parse(
        self,
        model_class: type[T],
        system_prompt_file: str,
        user_content: str,
        *,
        temperature: float | None = None,
        max_retries: int = 2,
    ) -> LLMResult:
        """Delegate to inner client and record token usage for current stage."""
        result = await self._inner.parse(
            model_class,
            system_prompt_file,
            user_content,
            temperature=temperature,
            max_retries=max_retries,
        )
        self._stage_usage[self._current_stage] = _merge_usage(
            self._stage_usage[self._current_stage], result.usage
        )
        return result

    async def close(self) -> None:
        """Close the underlying client."""
        await self._inner.close()

    def get_stage_usage(self, stage: str) -> TokenUsage:
        """Return accumulated usage for a given stage."""
        return self._stage_usage.get(stage, TokenUsage())

    def get_total_usage(self) -> TokenUsage:
        """Return total accumulated usage across all stages."""
        total = TokenUsage()
        for usage in self._stage_usage.values():
            total = _merge_usage(total, usage)
        return total

    def reset(self) -> None:
        """Clear all accumulated usage."""
        self._stage_usage.clear()
        self._current_stage = "unknown"


# ---------------------------------------------------------------------------
# Golden fixture loading
# ---------------------------------------------------------------------------


def _load_golden(name: str) -> dict:  # type: ignore[type-arg]
    """Load a golden fixture by stem name."""
    path = GOLDEN_DIR / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _list_scenario_ids() -> list[str]:
    """List all available golden scenario IDs."""
    return sorted(f.stem for f in GOLDEN_DIR.glob("scenario_*.json"))


# ---------------------------------------------------------------------------
# BenchmarkRunner
# ---------------------------------------------------------------------------


class BenchmarkRunner:
    """Orchestrates benchmark execution across scenarios, strategies, and modes."""

    def __init__(self, config: BenchmarkConfig) -> None:
        self._config = config
        base = Settings()  # type: ignore[call-arg]  # loads real key from .env
        self._settings = Settings(
            openai_api_key=base.openai_api_key,  # type: ignore[arg-type]
            openai_model=config.openai_model,
            openai_base_url=config.openai_base_url,
            grok_api_key=base.grok_api_key,  # type: ignore[arg-type]
            llm_temperature=config.temperature,
            llm_request_timeout=config.timeout,
            reasoning_effort=config.reasoning_effort,
        )

    @property
    def scenario_ids(self) -> list[str]:
        """Return the list of scenario IDs to run."""
        if self._config.scenario_ids:
            return self._config.scenario_ids
        return _list_scenario_ids()

    async def run(self) -> BenchmarkReport:
        """Main entry point. Execute all configured benchmarks."""
        started_at = datetime.now(tz=UTC)
        summaries = []

        # Compute total number of scenario/strategy/mode combinations
        total_combos = (
            len(self.scenario_ids) * len(self._config.strategies) * len(self._config.modes)
        )
        total_runs = total_combos * self._config.num_runs
        print(
            f"Provider: {self._config.provider}, Model: {self._config.openai_model}",
            flush=True,
        )
        print(
            f"Running {total_combos} combinations "
            f"({len(self.scenario_ids)} scenarios x "
            f"{len(self._config.strategies)} strategies x "
            f"{len(self._config.modes)} modes), "
            f"{self._config.num_runs} runs each = {total_runs} total runs",
            flush=True,
        )
        print("=" * 72, flush=True)

        combo_idx = 0
        for scenario_id in self.scenario_ids:
            scenario = _load_golden(scenario_id)
            for strategy in self._config.strategies:
                for mode in self._config.modes:
                    combo_idx += 1
                    print(flush=True)
                    print(
                        f"[{combo_idx}/{total_combos}] "
                        f"{scenario_id} | {strategy.value} | {mode.value}",
                        flush=True,
                    )
                    print("-" * 72, flush=True)

                    runs = await self._run_scenario(scenario, strategy, mode, scenario_id)
                    summary = aggregate_scenario(runs, scenario_id)
                    summaries.append(summary)
                    self._save_partial(summaries, started_at)

                    # Brief combo summary
                    successful = [r for r in runs if r.error is None]
                    pass_rate = len(successful) / len(runs) if runs else 0.0
                    mean_lat = (
                        sum(r.performance.total_latency_ms for r in successful) / len(successful)
                        if successful
                        else 0.0
                    )
                    print(
                        f"  => {len(successful)}/{len(runs)} passed "
                        f"({pass_rate:.0%}), mean latency {mean_lat:.0f}ms",
                        flush=True,
                    )

        finished_at = datetime.now(tz=UTC)

        # Compute totals
        total_tokens = 0
        total_cost = 0.0
        for s in summaries:
            for r in s.runs:
                if r.error is None:
                    total_tokens += r.performance.total_tokens.total_tokens
                    total_cost += estimate_cost(
                        r.performance.total_tokens, self._config.openai_model
                    )

        return BenchmarkReport(
            config=self._config,
            started_at=started_at,
            finished_at=finished_at,
            model=self._config.openai_model,
            provider=self._config.provider,
            scenario_summaries=summaries,
            total_tokens_consumed=total_tokens,
            total_cost_usd=total_cost,
        )

    def _save_partial(self, summaries: list[ScenarioSummary], started_at: datetime) -> None:
        """Save intermediate results after each combo completes."""
        total_tokens = 0
        total_cost = 0.0
        for s in summaries:
            for r in s.runs:
                if r.error is None:
                    total_tokens += r.performance.total_tokens.total_tokens
                    total_cost += estimate_cost(
                        r.performance.total_tokens, self._config.openai_model
                    )
        partial = BenchmarkReport(
            config=self._config,
            started_at=started_at,
            finished_at=datetime.now(tz=UTC),
            model=self._config.openai_model,
            provider=self._config.provider,
            scenario_summaries=summaries,
            total_tokens_consumed=total_tokens,
            total_cost_usd=total_cost,
        )
        partial_path = Path(self._config.output_dir) / "benchmark_partial.json"
        partial_path.parent.mkdir(parents=True, exist_ok=True)
        partial_path.write_text(partial.model_dump_json(indent=2), encoding="utf-8")

    async def _run_scenario(
        self,
        scenario: dict,  # type: ignore[type-arg]
        strategy: ResolutionStrategy,
        mode: BenchmarkMode,
        scenario_id: str,
    ) -> list[SingleRunResult]:
        """Run a single scenario N times and return all results."""
        runs: list[SingleRunResult] = []
        cache = MappingCache(settings=self._settings)
        num_runs = self._config.num_runs

        for run_idx in range(num_runs):
            print(f"  Run {run_idx + 1}/{num_runs}...", end="", flush=True)

            if not self._config.cache_between_runs:
                cache = MappingCache(settings=self._settings)

            llm_client = LLMClient(self._settings)
            tracked = TrackedLLMClient(llm_client)
            try:
                result = await self._execute_single_run(
                    scenario, strategy, mode, run_idx, cache, tracked, scenario_id
                )
                runs.append(result)
            finally:
                await tracked.close()

            # Print run outcome
            if result.error is not None:
                print(f" \u2717 Error: {result.error}", flush=True)
            else:
                latency = result.performance.total_latency_ms
                tokens = result.performance.total_tokens.total_tokens
                exact = result.correctness.exact_match
                f1 = result.correctness.field_f1
                print(
                    f" \u2713 exact={exact} F1={f1:.2f} latency={latency:.0f}ms tokens={tokens}",
                    flush=True,
                )

            if run_idx < num_runs - 1:
                await asyncio.sleep(self._config.delay_between_runs)

        return runs

    async def _execute_single_run(
        self,
        scenario: dict,  # type: ignore[type-arg]
        strategy: ResolutionStrategy,
        mode: BenchmarkMode,
        run_index: int,
        cache: MappingCache,
        tracked: TrackedLLMClient,
        scenario_id: str,
    ) -> SingleRunResult:
        """Execute one scenario run with timing and token tracking."""
        source_schema = scenario["source_schema"]
        target_schema = scenario["target_schema"]
        source_data = scenario["source_data"]
        expected_output = scenario["expected_output"]
        expected_mismatches = scenario.get("expected_mismatches", [])

        try:
            # --- Detection ---
            tracked.set_stage("detect")
            t0 = perf_counter()
            mismatch_report = await detect(
                source_schema,
                target_schema,
                f"{scenario_id}_source",
                f"{scenario_id}_target",
                tracked,  # type: ignore[arg-type]
            )
            detect_ms = (perf_counter() - t0) * 1000
            detect_tokens = tracked.get_stage_usage("detect")

            # --- Resolution ---
            tracked.set_stage("resolve")
            t0 = perf_counter()
            resolution_result = await resolve(
                source_schema,
                target_schema,
                source_data,
                mismatch_report,
                strategy,
                tracked,  # type: ignore[arg-type]
                cache,
            )
            resolve_ms = (perf_counter() - t0) * 1000
            resolve_tokens = tracked.get_stage_usage("resolve")

            transformed_data = resolution_result.transformed_data
            safeguard_method: SafeguardMethod | None = None
            safeguard_ms = 0.0
            safeguard_tokens = TokenUsage()

            # --- Safeguards (optional) ---
            if mode == BenchmarkMode.WITH_SAFEGUARDS:
                tracked.set_stage("safeguard")
                t0 = perf_counter()
                sg_result = await safeguard(
                    transformed_data,
                    source_data,
                    source_schema,
                    target_schema,
                    mismatch_report,
                    tracked,  # type: ignore[arg-type]
                    self._settings,
                    schema_mapping=resolution_result.schema_mapping,
                )
                safeguard_ms = (perf_counter() - t0) * 1000
                safeguard_tokens = tracked.get_stage_usage("safeguard")
                transformed_data = sg_result.data
                safeguard_method = sg_result.method

            # --- Compute correctness ---
            exact = compute_exact_match(transformed_data, expected_output)
            precision, recall, f1 = compute_field_f1(transformed_data, expected_output)
            value_acc = compute_value_accuracy(
                transformed_data, expected_output, tolerance=self._config.value_tolerance
            )

            detected_list = [
                {"source_path": m.source_path, "target_path": m.target_path}
                for m in mismatch_report.mismatches
            ]
            det_precision, det_recall = compute_detection_metrics(
                detected_list, expected_mismatches
            )

            total_tok = _merge_usage(_merge_usage(detect_tokens, resolve_tokens), safeguard_tokens)

            return SingleRunResult(
                scenario_id=scenario_id,
                run_index=run_index,
                strategy=strategy,
                mode=mode,
                correctness=CorrectnessMetrics(
                    exact_match=exact,
                    field_precision=precision,
                    field_recall=recall,
                    field_f1=f1,
                    value_accuracy=value_acc,
                    detection_precision=det_precision,
                    detection_recall=det_recall,
                ),
                performance=PerformanceMetrics(
                    detect_latency_ms=detect_ms,
                    resolve_latency_ms=resolve_ms,
                    safeguard_latency_ms=safeguard_ms,
                    total_latency_ms=detect_ms + resolve_ms + safeguard_ms,
                    detect_tokens=detect_tokens,
                    resolve_tokens=resolve_tokens,
                    safeguard_tokens=safeguard_tokens,
                    total_tokens=total_tok,
                    cache_hit=resolution_result.cache_hit,
                ),
                safeguard_method=safeguard_method,
                transformed_data=transformed_data,
                detected_mismatches=detected_list,
            )

        except Exception as exc:
            logger.warning("Run %d of %s failed: %s", run_index, scenario_id, exc)
            return SingleRunResult(
                scenario_id=scenario_id,
                run_index=run_index,
                strategy=strategy,
                mode=mode,
                error=str(exc),
            )
