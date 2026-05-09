"""Smoke tests for scripts/backfill_extracted_skills.py.

These don't run the script (which would hit Supabase + Gemini); they
verify the entry point imports cleanly and the argument parser accepts
all documented modes. Catches the regression where someone breaks the
CLI in a refactor and the operator only finds out at the next cron tick.
"""

import importlib
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def backfill_module():
    # The script lives under scripts/, not on the import path. Load it
    # by file path so the test works without polluting sys.path globally.
    import importlib.util
    import sys

    script_path = Path(__file__).resolve().parents[2] / "scripts" / "backfill_extracted_skills.py"
    assert script_path.exists(), f"missing script: {script_path}"

    spec = importlib.util.spec_from_file_location(
        "backfill_extracted_skills_under_test", str(script_path)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("backfill_extracted_skills_under_test", None)


def test_module_imports_and_exposes_expected_symbols(backfill_module):
    # Public surface the cron wrapper + manual operator both rely on.
    assert hasattr(backfill_module, "build_parser")
    assert hasattr(backfill_module, "main")
    assert hasattr(backfill_module, "_process_one_batch")
    assert hasattr(backfill_module, "_drain_all")
    assert hasattr(backfill_module, "_print_coverage_report")


def test_cli_default_run(backfill_module):
    args = backfill_module.build_parser().parse_args([])
    assert args.batch_size == backfill_module.DEFAULT_BATCH_SIZE
    assert args.dry_run is False
    assert args.drain_all is False
    assert args.report is False
    assert args.max_batches is None


def test_cli_drain_all_with_batch_size(backfill_module):
    args = backfill_module.build_parser().parse_args(["--all", "--batch-size", "200"])
    assert args.drain_all is True
    assert args.batch_size == 200


def test_cli_report_mode(backfill_module):
    args = backfill_module.build_parser().parse_args(["--report"])
    assert args.report is True


def test_cli_dry_run_mode(backfill_module):
    args = backfill_module.build_parser().parse_args(["--dry-run"])
    assert args.dry_run is True


def test_cli_max_batches_safety_cap(backfill_module):
    args = backfill_module.build_parser().parse_args(["--all", "--max-batches", "10"])
    assert args.max_batches == 10


def test_cron_wrapper_script_exists_and_is_executable():
    """The cron wrapper must exist and be marked executable so cron can
    invoke it without an explicit `bash` prefix."""
    wrapper = Path(__file__).resolve().parents[2] / "scripts" / "cron_skill_backfill.sh"
    assert wrapper.exists(), f"missing cron wrapper: {wrapper}"
    # Permission bits must include 'execute' for owner.
    import stat

    mode = wrapper.stat().st_mode
    assert mode & stat.S_IXUSR, f"cron wrapper {wrapper} is not executable (chmod +x)"
