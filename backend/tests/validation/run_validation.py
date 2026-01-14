#!/usr/bin/env python
# backend/tests/validation/run_validation.py
"""
Tiering Validation Runner

Production-grade synthetic validation for tiering consolidation.
Runs Path A and Path B on 500-1000 generated inputs and produces a diff report.

Usage:
    # From backend directory with venv activated:
    python -m tests.validation.run_validation --count 500 --seed 42

    # Full validation (1000 inputs):
    python -m tests.validation.run_validation --count 1000 --seed 42

    # Quick smoke test (50 inputs):
    python -m tests.validation.run_validation --count 50 --seed 42 --quick

Options:
    --count N       Number of synthetic inputs (default: 500)
    --seed N        Random seed for reproducibility (default: 42)
    --concurrency N Max concurrent executions (default: 5)
    --output PATH   Output directory for reports (default: tests/validation/reports/)
    --quick         Quick mode: skip multi-turn sequences
    --save-inputs   Save generated inputs to JSON for replay
"""

import argparse
import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_dir))


async def run_validation(
    count: int = 500,
    seed: int = 42,
    concurrency: int = 5,
    output_dir: str = None,
    quick: bool = False,
    save_inputs: bool = False,
):
    """
    Run the complete validation pipeline.
    """
    from tests.validation.traffic_generator import TrafficGenerator
    from tests.validation.harness_runner import HarnessRunner
    from tests.validation.diff_reporter import DiffReporter

    # Setup output directory
    if output_dir is None:
        output_dir = Path(__file__).parent / "reports"
    else:
        output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    print("\n" + "=" * 70)
    print("TIERING CONSOLIDATION - SYNTHETIC VALIDATION")
    print("=" * 70)
    print(f"\nConfiguration:")
    print(f"  Count: {count}")
    print(f"  Seed: {seed}")
    print(f"  Concurrency: {concurrency}")
    print(f"  Output: {output_dir}")
    print(f"  Quick mode: {quick}")

    # =========================================================================
    # STEP 1: Generate synthetic inputs
    # =========================================================================
    print(f"\n[1/4] Generating {count} synthetic inputs...")

    generator = TrafficGenerator(seed=seed)
    inputs = generator.generate(count=count)

    # Count by type
    by_type = {}
    for inp in inputs:
        by_type[inp.input_type.value] = by_type.get(inp.input_type.value, 0) + 1

    print(f"       Generated {len(inputs)} inputs:")
    for input_type, cnt in by_type.items():
        print(f"         - {input_type}: {cnt}")

    if save_inputs:
        inputs_file = output_dir / f"inputs_{timestamp}.json"
        generator.save(inputs, str(inputs_file))
        print(f"       Saved inputs to {inputs_file}")

    # =========================================================================
    # STEP 2: Run harness
    # =========================================================================
    print(f"\n[2/4] Running harness on {len(inputs)} inputs...")

    runner = HarnessRunner()

    completed = 0
    last_percent = 0

    def progress_callback(done, total):
        nonlocal completed, last_percent
        completed = done
        percent = int(done * 100 / total)
        if percent >= last_percent + 10:
            print(f"       Progress: {done}/{total} ({percent}%)")
            last_percent = percent

    results = await runner.run(
        inputs=inputs,
        concurrency=concurrency,
        progress_callback=progress_callback
    )

    print(f"       Completed {len(results)} comparisons")

    # =========================================================================
    # STEP 3: Generate report
    # =========================================================================
    print(f"\n[3/4] Generating report...")

    reporter = DiffReporter(results, seed=seed)
    report = reporter.generate_report()

    # Save JSON report
    report_file = output_dir / f"validation_report_{timestamp}.json"
    reporter.save_report(report, str(report_file))
    print(f"       Saved report to {report_file}")

    # =========================================================================
    # STEP 4: Print summary
    # =========================================================================
    print(f"\n[4/4] Summary")
    reporter.print_summary(report)

    # Return pass/fail status
    return report.passed


def main():
    parser = argparse.ArgumentParser(
        description="Run tiering validation for Path A/B parity"
    )
    parser.add_argument(
        "--count", type=int, default=500,
        help="Number of synthetic inputs (default: 500)"
    )
    parser.add_argument(
        "--seed", type=int, default=42,
        help="Random seed for reproducibility (default: 42)"
    )
    parser.add_argument(
        "--concurrency", type=int, default=5,
        help="Max concurrent executions (default: 5)"
    )
    parser.add_argument(
        "--output", type=str, default=None,
        help="Output directory for reports"
    )
    parser.add_argument(
        "--quick", action="store_true",
        help="Quick mode for smoke testing"
    )
    parser.add_argument(
        "--save-inputs", action="store_true",
        help="Save generated inputs to JSON"
    )

    args = parser.parse_args()

    # Adjust count for quick mode
    count = args.count
    if args.quick:
        count = min(count, 50)
        print("Quick mode enabled: limiting to 50 inputs")

    # Run validation
    passed = asyncio.run(run_validation(
        count=count,
        seed=args.seed,
        concurrency=args.concurrency,
        output_dir=args.output,
        quick=args.quick,
        save_inputs=args.save_inputs,
    ))

    # Exit with appropriate code
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
