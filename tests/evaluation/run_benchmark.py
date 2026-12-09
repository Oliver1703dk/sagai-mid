#!/usr/bin/env python3
"""Standalone CLI script to run benchmarks against the real OpenAI API.

Usage::

    python tests/evaluation/run_benchmark.py                              # defaults
    python tests/evaluation/run_benchmark.py --runs 1 --strategy DIRECT   # quick test
    python tests/evaluation/run_benchmark.py --scenario scenario_01_weather_version
    python tests/evaluation/run_benchmark.py --no-safeguards
    python tests/evaluation/run_benchmark.py --cache
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path

# Ensure the project root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))

from sagai_mid.evaluation.models import BenchmarkConfig, BenchmarkMode  # noqa: E402
from sagai_mid.evaluation.runner import BenchmarkRunner  # noqa: E402
from sagai_mid.resolution import ResolutionStrategy  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run SAGAI-MID evaluation benchmarks against the real OpenAI API."
    )
    parser.add_argument(
        "--runs", type=int, default=3, help="Number of runs per scenario (default: 3)"
    )
    parser.add_argument(
        "--strategy",
        choices=["DIRECT", "CODEGEN"],
        nargs="+",
        default=None,
        help="Strategy(ies) to benchmark (default: both)",
    )
    parser.add_argument(
        "--scenario",
        nargs="+",
        default=None,
        help="Specific scenario ID(s) to run (default: all 10)",
    )
    parser.add_argument(
        "--no-safeguards",
        action="store_true",
        help="Only run WITHOUT_SAFEGUARDS mode",
    )
    parser.add_argument(
        "--cache",
        action="store_true",
        help="Share cache between runs within a scenario",
    )
    parser.add_argument(
        "--model",
        default="gpt-4o",
        help="OpenAI model to use (default: gpt-4o)",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="OpenAI-compatible API base URL (e.g., https://api.x.ai/v1 for xAI Grok)",
    )
    parser.add_argument(
        "--provider",
        default=None,
        help="Provider label for reports (auto-detected from --base-url if omitted)",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0,
        help="LLM temperature (default: 0.0)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Request timeout in seconds (default: 30.0, auto-increased to 120s for reasoning models)",
    )
    parser.add_argument(
        "--reasoning-effort",
        default="low",
        choices=["none", "low", "medium", "high"],
        help="Reasoning effort for GPT-5 models (default: low)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay between runs in seconds (default: 1.0)",
    )
    parser.add_argument(
        "--output-dir",
        default="results",
        help="Directory to save results (default: results)",
    )
    return parser.parse_args()


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)
    args = parse_args()

    strategies = (
        [ResolutionStrategy(s) for s in args.strategy]
        if args.strategy
        else [ResolutionStrategy.DIRECT, ResolutionStrategy.CODEGEN]
    )

    modes = (
        [BenchmarkMode.WITHOUT_SAFEGUARDS]
        if args.no_safeguards
        else [BenchmarkMode.WITH_SAFEGUARDS, BenchmarkMode.WITHOUT_SAFEGUARDS]
    )

    provider = args.provider
    if provider is None:
        provider = "xai" if args.base_url and "x.ai" in args.base_url else "openai"

    config = BenchmarkConfig(
        num_runs=args.runs,
        strategies=strategies,
        modes=modes,
        scenario_ids=args.scenario,
        openai_model=args.model,
        openai_base_url=args.base_url,
        provider=provider,
        temperature=args.temperature,
        reasoning_effort=args.reasoning_effort,
        timeout=args.timeout,
        cache_between_runs=args.cache,
        output_dir=args.output_dir,
        delay_between_runs=args.delay,
    )

    runner = BenchmarkRunner(config)
    print(f"Starting benchmark: {len(runner.scenario_ids)} scenarios, {args.runs} runs each")
    print(f"Provider: {provider}, Model: {args.model}")
    if args.base_url:
        print(f"Base URL: {args.base_url}")
    print(f"Strategies: {[s.value for s in strategies]}")
    print(f"Modes: {[m.value for m in modes]}")
    print()

    report = asyncio.run(runner.run())

    # Save results
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(tz=UTC).strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"benchmark_{timestamp}.json"
    output_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")

    # Clean up partial file
    partial_path = output_dir / "benchmark_partial.json"
    if partial_path.exists():
        partial_path.unlink()

    # Auto-generate markdown report
    from sagai_mid.evaluation.report import ReportGenerator  # noqa: E402

    gen = ReportGenerator(report)
    gen.save(args.output_dir)

    print("\nBenchmark complete!")
    print(f"  Total tokens: {report.total_tokens_consumed:,}")
    print(f"  Total cost:   ${report.total_cost_usd:.4f}")
    print(f"  Results saved: {output_path}")
    print(f"  Report saved:  {output_dir / 'benchmark_report.md'}")


if __name__ == "__main__":
    main()
