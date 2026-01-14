# backend/tests/validation/__init__.py
"""
Synthetic Validation Harness for Tiering Consolidation

This module provides production-grade validation for the tiering consolidation:
- Traffic generator: Creates deterministic, replayable synthetic inputs
- Harness runner: Executes both Path A and Path B on same inputs
- Diff reporter: Produces structured comparison reports

Usage:
    python -m tests.validation.run_validation --count 500 --seed 42

Gate for Step 5 (Canonicalize):
- Zero unexplained diffs
- No state mutation
- No performance regression
"""

from tests.validation.traffic_generator import TrafficGenerator, SyntheticInput
from tests.validation.harness_runner import HarnessRunner, ComparisonResult
from tests.validation.diff_reporter import DiffReporter, ValidationReport

__all__ = [
    "TrafficGenerator",
    "SyntheticInput",
    "HarnessRunner",
    "ComparisonResult",
    "DiffReporter",
    "ValidationReport",
]
