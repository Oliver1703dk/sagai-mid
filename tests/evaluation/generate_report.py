#!/usr/bin/env python3
"""Standalone CLI script to produce a markdown report from benchmark JSON.

Usage::

    python tests/evaluation/generate_report.py results/benchmark_20260210.json
    python tests/evaluation/generate_report.py results/benchmark_20260210.json --output-dir results
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure the project root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))

from sagai_mid.evaluation.models import BenchmarkReport  # noqa: E402
from sagai_mid.evaluation.report import ReportGenerator  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a markdown report from a SAGAI-MID benchmark JSON file."
    )
    parser.add_argument("input_file", help="Path to the benchmark JSON file")
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directory to save the report (default: same as input file)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    input_path = Path(args.input_file)
    if not input_path.exists():
        print(f"Error: File not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    report = BenchmarkReport.model_validate_json(input_path.read_text(encoding="utf-8"))
    gen = ReportGenerator(report)

    output_dir = args.output_dir or str(input_path.parent)
    gen.save(output_dir)

    output_path = Path(output_dir) / "benchmark_report.md"
    print(f"Report generated: {output_path}")
    print()
    print(gen.generate_markdown())


if __name__ == "__main__":
    main()
