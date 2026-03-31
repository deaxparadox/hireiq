#!/usr/bin/env python3
# backend/scripts/diagnose_pipeline.py
"""
Pipeline Diagnostic Script - Analyzes codebase for potential state flow issues.

This script scans the codebase to identify:
1. State fields that are read but never written
2. State fields written in multiple places (potential conflicts)
3. Service boundaries that might break state flow
4. Contract violations (components not producing what downstream expects)

Run:
    cd backend && source venv/bin/activate
    python scripts/diagnose_pipeline.py

Or specific checks:
    python scripts/diagnose_pipeline.py --check state_access
    python scripts/diagnose_pipeline.py --check contracts
    python scripts/diagnose_pipeline.py --check service_boundaries
"""

import os
import re
import sys
import argparse
from pathlib import Path
from collections import defaultdict
from typing import Dict, Set, List, Tuple

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))


# ============================================================================
# STATE ACCESS ANALYSIS
# ============================================================================

def analyze_state_access(base_path: Path) -> Dict[str, Dict[str, List[str]]]:
    """
    Analyze all Python files to find state.get() and state[x] patterns.

    Returns:
        {
            "reads": {"field_name": ["file1.py", "file2.py"]},
            "writes": {"field_name": ["file1.py"]},
        }
    """
    reads = defaultdict(list)
    writes = defaultdict(list)

    # Patterns to match
    read_patterns = [
        r'state\.get\(["\'](\w+)["\']',         # state.get("field")
        r'state\[["\'](\w+)["\']\](?!\s*=)',    # state["field"] (not followed by =)
        r'state\.get\(["\'](\w+)["\'],',        # state.get("field", default)
    ]
    write_patterns = [
        r'state\[["\'](\w+)["\']\]\s*=',        # state["field"] =
    ]

    # Scan all Python files
    for py_file in base_path.rglob("*.py"):
        # Skip test files, __pycache__, and venv
        if "test" in str(py_file) or "__pycache__" in str(py_file) or "venv" in str(py_file):
            continue

        try:
            content = py_file.read_text()
            rel_path = str(py_file.relative_to(base_path))

            # Find reads
            for pattern in read_patterns:
                for match in re.finditer(pattern, content):
                    field = match.group(1)
                    if rel_path not in reads[field]:
                        reads[field].append(rel_path)

            # Find writes
            for pattern in write_patterns:
                for match in re.finditer(pattern, content):
                    field = match.group(1)
                    if rel_path not in writes[field]:
                        writes[field].append(rel_path)

        except (OSError, UnicodeDecodeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; file reads can fail for expected IO/encoding issues.
            print(f"Warning: Could not read {py_file}: {e}")

    return {"reads": dict(reads), "writes": dict(writes)}


def report_state_access(analysis: Dict) -> List[str]:
    """Generate report from state access analysis."""
    issues = []
    reads = analysis["reads"]
    writes = analysis["writes"]

    print("\n" + "=" * 70)
    print("STATE ACCESS ANALYSIS")
    print("=" * 70)

    # Orphaned reads (read but never written)
    print("\n" + "-" * 50)
    print("ORPHANED READS (read but never written in pipeline)")
    print("-" * 50)
    orphaned = 0
    for field in sorted(reads.keys()):
        if field not in writes:
            # Skip known external fields
            if field in {"thread_id", "current_message", "turn_count", "messages"}:
                continue
            print(f"  {field}:")
            for f in reads[field][:3]:  # Show first 3 files
                print(f"    - read by: {f}")
            if len(reads[field]) > 3:
                print(f"    + {len(reads[field]) - 3} more files")
            orphaned += 1
            issues.append(f"ORPHAN: '{field}' is read but never written")

    if orphaned == 0:
        print("  None found")

    # Multi-writer fields
    print("\n" + "-" * 50)
    print("MULTI-WRITER FIELDS (written in multiple places)")
    print("-" * 50)
    multi_write = 0
    for field in sorted(writes.keys()):
        writers = list(set(writes[field]))
        if len(writers) > 1:
            print(f"  {field}:")
            for f in writers[:5]:
                print(f"    - {f}")
            if len(writers) > 5:
                print(f"    + {len(writers) - 5} more files")
            multi_write += 1
            # Only flag as issue if written in very different parts of codebase
            if any("services" in w for w in writers) and any("graph" in w for w in writers):
                issues.append(f"MULTI-WRITE: '{field}' written in both services/ and graph/")

    if multi_write == 0:
        print("  None found")

    # Summary
    print("\n" + "-" * 50)
    print(f"SUMMARY: {len(reads)} fields read, {len(writes)} fields written")
    print(f"  Orphaned reads: {orphaned}")
    print(f"  Multi-writer fields: {multi_write}")
    print("-" * 50)

    return issues


# ============================================================================
# SERVICE BOUNDARY ANALYSIS
# ============================================================================

def analyze_service_boundaries(base_path: Path) -> List[str]:
    """
    Analyze service files to find potential state flow breaks.

    Services should pass all necessary state fields to underlying components.
    """
    issues = []

    print("\n" + "=" * 70)
    print("SERVICE BOUNDARY ANALYSIS")
    print("=" * 70)

    services_path = base_path / "services"
    if not services_path.exists():
        print("  No services directory found")
        return issues

    # Pattern to find temp_state or similar dict construction
    temp_state_pattern = r'(\w+_state|temp_state)\s*=\s*\{'

    for py_file in services_path.rglob("*.py"):
        if "__pycache__" in str(py_file):
            continue

        try:
            content = py_file.read_text()
            rel_path = str(py_file.relative_to(base_path))

            # Find temp_state constructions
            for match in re.finditer(temp_state_pattern, content):
                var_name = match.group(1)
                # Find the dict construction
                start = match.start()
                # Find matching closing brace
                brace_count = 0
                end = start
                for i, char in enumerate(content[start:], start):
                    if char == '{':
                        brace_count += 1
                    elif char == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            end = i + 1
                            break

                dict_content = content[start:end]

                # Check for commonly forgotten fields
                forgotten_fields = []
                if "query_rewrite_metadata" not in dict_content and "normalization" in rel_path:
                    forgotten_fields.append("query_rewrite_metadata")
                if "active_context" not in dict_content and "extraction" not in dict_content:
                    pass  # active_context not always needed

                if forgotten_fields:
                    print(f"\n  {rel_path}:")
                    print(f"    Variable: {var_name}")
                    print(f"    Potentially missing: {forgotten_fields}")
                    for field in forgotten_fields:
                        issues.append(f"SERVICE_BOUNDARY: {rel_path} may be missing '{field}' in {var_name}")

        except (OSError, UnicodeDecodeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; analysis can fail for expected IO/encoding issues.
            print(f"Warning: Could not analyze {py_file}: {e}")

    if not issues:
        print("  No obvious issues found")

    return issues


# ============================================================================
# CONTRACT VALIDATION
# ============================================================================

def analyze_contracts() -> List[str]:
    """
    Load and validate component contracts.
    """
    issues = []

    print("\n" + "=" * 70)
    print("CONTRACT VALIDATION")
    print("=" * 70)

    try:
        from utils.diagnostics.contracts import CONTRACTS, check_pipeline_connectivity, get_all_contracts_summary

        # Print contract summary
        print("\n" + get_all_contracts_summary())

        # Check pipeline connectivity
        print("\n" + "-" * 50)
        print("PIPELINE CONNECTIVITY CHECK")
        print("-" * 50)

        pipeline_issues = check_pipeline_connectivity()
        if pipeline_issues:
            for issue in pipeline_issues:
                print(f"  {issue}")
                issues.append(issue)
        else:
            print("  All contracts are compatible")

    except ImportError as e:
        print(f"  Could not load contracts module: {e}")
        issues.append(f"IMPORT_ERROR: {e}")

    return issues


# ============================================================================
# COMMON ANTI-PATTERNS
# ============================================================================

def find_anti_patterns(base_path: Path) -> List[str]:
    """Find common anti-patterns that cause state issues."""
    issues = []

    print("\n" + "=" * 70)
    print("ANTI-PATTERN DETECTION")
    print("=" * 70)

    patterns = [
        # Pattern: Creating new dict instead of using existing state
        (r'state\s*=\s*\{\s*\}', "STATE_RESET: Creating empty state dict (may lose context)"),
        # Pattern: Returning state early without all fields
        (r'return\s+state\s*$', None),  # This is fine, just noting it
        # Pattern: Overwriting entire state field
        (r'state\[["\']active_context["\']\]\s*=\s*\{\}', "CONTEXT_RESET: Overwriting active_context with empty dict"),
        (r'state\[["\']conversation_context["\']\]\s*=\s*\{\}', "CONTEXT_RESET: Overwriting conversation_context with empty dict"),
    ]

    for py_file in base_path.rglob("*.py"):
        if "test" in str(py_file) or "__pycache__" in str(py_file) or "venv" in str(py_file):
            continue

        try:
            content = py_file.read_text()
            rel_path = str(py_file.relative_to(base_path))

            for pattern, issue_type in patterns:
                if issue_type is None:
                    continue
                for match in re.finditer(pattern, content):
                    line_num = content[:match.start()].count('\n') + 1
                    print(f"  {rel_path}:{line_num}")
                    print(f"    {issue_type}")
                    issues.append(f"{issue_type} in {rel_path}:{line_num}")

        except (OSError, UnicodeDecodeError, ValueError) as e:
            # TD1-2: Avoid blind exception handling; anti-pattern scan can fail for expected IO/encoding issues.
            print(f"Warning: Could not scan {py_file}: {e}")

    if not issues:
        print("  No anti-patterns found")

    return issues


# ============================================================================
# MAIN
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description="Pipeline diagnostic tool")
    parser.add_argument(
        "--check",
        choices=["all", "state_access", "contracts", "service_boundaries", "anti_patterns"],
        default="all",
        help="Which check to run"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose output"
    )
    args = parser.parse_args()

    # Find backend directory
    script_path = Path(__file__).resolve()
    backend_path = script_path.parent.parent

    print("\n" + "=" * 70)
    print("PIPELINE DIAGNOSTICS")
    print(f"Analyzing: {backend_path}")
    print("=" * 70)

    all_issues = []

    if args.check in ("all", "state_access"):
        analysis = analyze_state_access(backend_path)
        issues = report_state_access(analysis)
        all_issues.extend(issues)

    if args.check in ("all", "service_boundaries"):
        issues = analyze_service_boundaries(backend_path)
        all_issues.extend(issues)

    if args.check in ("all", "contracts"):
        issues = analyze_contracts()
        all_issues.extend(issues)

    if args.check in ("all", "anti_patterns"):
        issues = find_anti_patterns(backend_path)
        all_issues.extend(issues)

    # Final summary
    print("\n" + "=" * 70)
    print("FINAL SUMMARY")
    print("=" * 70)

    if all_issues:
        print(f"\nFound {len(all_issues)} potential issues:\n")
        for i, issue in enumerate(all_issues[:20], 1):
            print(f"  {i}. {issue}")
        if len(all_issues) > 20:
            print(f"\n  ... and {len(all_issues) - 20} more")
    else:
        print("\nNo issues found!")

    print("\n" + "=" * 70)

    # Exit with error code if issues found
    return 1 if all_issues else 0


if __name__ == "__main__":
    sys.exit(main())
