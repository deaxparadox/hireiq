#!/usr/bin/env python3
"""
Static Analysis & Complexity Scanner for Career Advisor Bot

Targets the refactored architecture:
- backend/graph/nodes_v3/
- backend/domains/conversation/
- backend/domains/response/
- backend/graph/nodes/search/ (legacy search)
- backend/services/

Reports:
1. Top 10 functions by cyclomatic complexity
2. Modules over 800 lines (with recommendations)
3. Linting issues summary

Usage:
    cd backend
    source venv/bin/activate
    python scripts/analyze_complexity.py

Requirements:
    pip install radon ruff
"""

import subprocess
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import List, Tuple, Optional
import json
import re

# Configuration
BACKEND_ROOT = Path(__file__).parent.parent
TARGET_PATHS = [
    "graph/nodes_v3",
    "domains/conversation",
    "domains/response",
    "graph/nodes/search",
    "services",
]

LINE_THRESHOLD_MONSTER = 800  # "Monster" files
LINE_THRESHOLD_LARGE = 500    # Large files needing docstrings
LINE_THRESHOLD_MEDIUM = 300   # Medium files worth noting

# Files that are known legacy and should just be documented, not decomposed
LEGACY_NO_DECOMPOSE = [
    "graph/nodes/search/search_engine.py",
]

# Files that are decomposition candidates when touched
DECOMPOSITION_CANDIDATES = [
    "domains/conversation/turn_classification.py",
    "domains/conversation/context_memory.py",
    "domains/conversation/routing.py",
    "domains/response/response.py",
    "graph/nodes/search/search_engine.py",
]


@dataclass
class ComplexityResult:
    module: str
    function: str
    complexity: int
    line: int


@dataclass
class ModuleSize:
    path: str
    lines: int
    recommendation: str


def run_command(cmd: List[str], cwd: Optional[Path] = None) -> Tuple[str, str, int]:
    """Run a command and return stdout, stderr, returncode."""
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd or BACKEND_ROOT,
            capture_output=True,
            text=True,
            timeout=120
        )
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", "Command timed out", 1
    except FileNotFoundError:
        return "", f"Command not found: {cmd[0]}", 1


def check_tool_installed(tool: str) -> bool:
    """Check if a tool is installed."""
    stdout, stderr, code = run_command([tool, "--version"])
    return code == 0


def get_cyclomatic_complexity() -> List[ComplexityResult]:
    """Get cyclomatic complexity using radon."""
    results = []

    for target in TARGET_PATHS:
        target_path = BACKEND_ROOT / target
        if not target_path.exists():
            print(f"  Warning: {target} does not exist, skipping...")
            continue

        # Run radon cc (cyclomatic complexity)
        stdout, stderr, code = run_command([
            "radon", "cc", str(target_path), "-a", "-j"
        ])

        if code != 0:
            print(f"  Warning: radon cc failed for {target}: {stderr}")
            continue

        try:
            data = json.loads(stdout) if stdout.strip() else {}
        except json.JSONDecodeError:
            print(f"  Warning: Could not parse radon output for {target}")
            continue

        for filepath, functions in data.items():
            rel_path = Path(filepath).relative_to(BACKEND_ROOT)
            for func in functions:
                if isinstance(func, dict):
                    results.append(ComplexityResult(
                        module=str(rel_path),
                        function=func.get("name", "unknown"),
                        complexity=func.get("complexity", 0),
                        line=func.get("lineno", 0)
                    ))

    return sorted(results, key=lambda x: x.complexity, reverse=True)


def get_module_sizes() -> List[ModuleSize]:
    """Get line counts for all Python files in target paths."""
    results = []

    for target in TARGET_PATHS:
        target_path = BACKEND_ROOT / target
        if not target_path.exists():
            continue

        for py_file in target_path.rglob("*.py"):
            if py_file.name.startswith("__"):
                continue

            try:
                lines = len(py_file.read_text().splitlines())
            except (OSError, UnicodeDecodeError):
                # TD1-2: Avoid blind exception handling; reading files can fail for expected IO/encoding issues.
                continue

            rel_path = str(py_file.relative_to(BACKEND_ROOT))

            # Determine recommendation
            if lines >= LINE_THRESHOLD_MONSTER:
                if rel_path in LEGACY_NO_DECOMPOSE or any(rel_path.endswith(p) for p in LEGACY_NO_DECOMPOSE):
                    recommendation = "LEGACY MONSTER: No decomposition planned. Add high-level docstring at top explaining what it does. Leave as-is."
                elif rel_path in DECOMPOSITION_CANDIDATES or any(rel_path.endswith(p) for p in DECOMPOSITION_CANDIDATES):
                    recommendation = "DECOMPOSITION CANDIDATE: Break into smaller domain concepts when you next touch it. For now, add high-level docstring and section comments."
                else:
                    recommendation = "LARGE MODULE: Consider adding section comments and improving documentation."
            elif lines >= LINE_THRESHOLD_LARGE:
                recommendation = "DOCSTRING CANDIDATE: Add high-level module docstring explaining purpose and key functions."
            elif lines >= LINE_THRESHOLD_MEDIUM:
                recommendation = "MEDIUM: Consider adding section comments if logic is complex."
            else:
                recommendation = "OK: Size is manageable."

            results.append(ModuleSize(
                path=rel_path,
                lines=lines,
                recommendation=recommendation
            ))

    return sorted(results, key=lambda x: x.lines, reverse=True)


def get_linting_summary() -> dict:
    """Get linting issues using ruff."""
    issues = {"errors": 0, "warnings": 0, "by_rule": {}}

    for target in TARGET_PATHS:
        target_path = BACKEND_ROOT / target
        if not target_path.exists():
            continue

        stdout, stderr, code = run_command([
            "ruff", "check", str(target_path), "--output-format=json"
        ])

        if stdout.strip():
            try:
                data = json.loads(stdout)
                for issue in data:
                    rule = issue.get("code", "unknown")
                    issues["by_rule"][rule] = issues["by_rule"].get(rule, 0) + 1
                    if rule.startswith("E"):
                        issues["errors"] += 1
                    else:
                        issues["warnings"] += 1
            except json.JSONDecodeError:
                pass

    return issues


def generate_report() -> str:
    """Generate the full maintainability report."""
    lines = []
    lines.append("# Maintainability Spot-Check Report")
    lines.append("")
    lines.append(f"**Generated:** {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"**Backend Root:** `{BACKEND_ROOT}`")
    lines.append("")
    lines.append("## Target Paths Analyzed")
    lines.append("")
    for target in TARGET_PATHS:
        exists = "✅" if (BACKEND_ROOT / target).exists() else "❌"
        lines.append(f"- `{target}` {exists}")
    lines.append("")

    # Tool check
    lines.append("## Tool Availability")
    lines.append("")
    radon_ok = check_tool_installed("radon")
    ruff_ok = check_tool_installed("ruff")
    lines.append(f"- radon: {'✅ installed' if radon_ok else '❌ not installed (pip install radon)'}")
    lines.append(f"- ruff: {'✅ installed' if ruff_ok else '❌ not installed (pip install ruff)'}")
    lines.append("")

    # Complexity analysis
    lines.append("---")
    lines.append("")
    lines.append("## 1. Top 10 Functions by Cyclomatic Complexity")
    lines.append("")

    if radon_ok:
        complexity_results = get_cyclomatic_complexity()
        if complexity_results:
            lines.append("| Rank | Module | Function | Complexity | Line |")
            lines.append("|------|--------|----------|------------|------|")
            for i, result in enumerate(complexity_results[:10], 1):
                # Complexity rating
                if result.complexity >= 20:
                    rating = "🔴 Very High"
                elif result.complexity >= 10:
                    rating = "🟠 High"
                elif result.complexity >= 5:
                    rating = "🟡 Medium"
                else:
                    rating = "🟢 Low"
                lines.append(f"| {i} | `{result.module}` | `{result.function}` | {result.complexity} ({rating}) | {result.line} |")
            lines.append("")

            # Summary stats
            high_complexity = len([r for r in complexity_results if r.complexity >= 10])
            lines.append(f"**Summary:** {len(complexity_results)} functions analyzed, {high_complexity} with complexity >= 10")
        else:
            lines.append("No complexity data available.")
    else:
        lines.append("⚠️ radon not installed. Run `pip install radon` to enable complexity analysis.")
    lines.append("")

    # Module sizes
    lines.append("---")
    lines.append("")
    lines.append("## 2. Module Size Analysis")
    lines.append("")

    module_sizes = get_module_sizes()

    # Monster files (>800 lines)
    monsters = [m for m in module_sizes if m.lines >= LINE_THRESHOLD_MONSTER]
    if monsters:
        lines.append(f"### Modules Over {LINE_THRESHOLD_MONSTER} Lines (Monster Files)")
        lines.append("")
        lines.append("| Module | Lines | Recommendation |")
        lines.append("|--------|-------|----------------|")
        for m in monsters:
            lines.append(f"| `{m.path}` | {m.lines} | {m.recommendation} |")
        lines.append("")

    # Large files (500-800 lines)
    large = [m for m in module_sizes if LINE_THRESHOLD_LARGE <= m.lines < LINE_THRESHOLD_MONSTER]
    if large:
        lines.append(f"### Modules {LINE_THRESHOLD_LARGE}-{LINE_THRESHOLD_MONSTER} Lines (Large)")
        lines.append("")
        lines.append("| Module | Lines | Recommendation |")
        lines.append("|--------|-------|----------------|")
        for m in large:
            lines.append(f"| `{m.path}` | {m.lines} | {m.recommendation} |")
        lines.append("")

    # Medium files (300-500 lines)
    medium = [m for m in module_sizes if LINE_THRESHOLD_MEDIUM <= m.lines < LINE_THRESHOLD_LARGE]
    if medium:
        lines.append(f"### Modules {LINE_THRESHOLD_MEDIUM}-{LINE_THRESHOLD_LARGE} Lines (Medium)")
        lines.append("")
        lines.append("| Module | Lines |")
        lines.append("|--------|-------|")
        for m in medium:
            lines.append(f"| `{m.path}` | {m.lines} |")
        lines.append("")

    # Summary
    lines.append("### Size Summary")
    lines.append("")
    lines.append(f"- Monster files (>{LINE_THRESHOLD_MONSTER} lines): {len(monsters)}")
    lines.append(f"- Large files ({LINE_THRESHOLD_LARGE}-{LINE_THRESHOLD_MONSTER} lines): {len(large)}")
    lines.append(f"- Medium files ({LINE_THRESHOLD_MEDIUM}-{LINE_THRESHOLD_LARGE} lines): {len(medium)}")
    lines.append(f"- Small files (<{LINE_THRESHOLD_MEDIUM} lines): {len([m for m in module_sizes if m.lines < LINE_THRESHOLD_MEDIUM])}")
    lines.append("")

    # Linting
    lines.append("---")
    lines.append("")
    lines.append("## 3. Linting Summary (ruff)")
    lines.append("")

    if ruff_ok:
        lint_results = get_linting_summary()
        total_issues = lint_results["errors"] + lint_results["warnings"]
        lines.append(f"**Total Issues:** {total_issues} (Errors: {lint_results['errors']}, Warnings: {lint_results['warnings']})")
        lines.append("")

        if lint_results["by_rule"]:
            lines.append("### Issues by Rule")
            lines.append("")
            lines.append("| Rule | Count |")
            lines.append("|------|-------|")
            for rule, count in sorted(lint_results["by_rule"].items(), key=lambda x: x[1], reverse=True)[:10]:
                lines.append(f"| {rule} | {count} |")
            lines.append("")
    else:
        lines.append("⚠️ ruff not installed. Run `pip install ruff` to enable linting analysis.")
    lines.append("")

    # Decomposition candidates
    lines.append("---")
    lines.append("")
    lines.append("## 4. Decomposition Candidates")
    lines.append("")
    lines.append("These files are flagged for potential decomposition when next touched:")
    lines.append("")
    for candidate in DECOMPOSITION_CANDIDATES:
        full_path = BACKEND_ROOT / candidate
        if full_path.exists():
            try:
                line_count = len(full_path.read_text().splitlines())
                status = "✅ exists" if line_count > 0 else "⚠️ empty"
                lines.append(f"- `{candidate}` ({line_count} lines) {status}")
            except (OSError, UnicodeDecodeError):
                # TD1-2: Avoid blind exception handling; reading files can fail for expected IO/encoding reasons.
                lines.append(f"- `{candidate}` (unable to read)")
        else:
            lines.append(f"- `{candidate}` ❌ does not exist")
    lines.append("")
    lines.append("**Action:** When touching these files, consider breaking into smaller domain concepts. For now, ensure high-level docstring and section comments exist.")
    lines.append("")

    # Legacy no-decompose
    lines.append("---")
    lines.append("")
    lines.append("## 5. Legacy Files (Document Only)")
    lines.append("")
    lines.append("These files are legacy and should NOT be decomposed, only documented:")
    lines.append("")
    for legacy in LEGACY_NO_DECOMPOSE:
        full_path = BACKEND_ROOT / legacy
        if full_path.exists():
            try:
                line_count = len(full_path.read_text().splitlines())
                lines.append(f"- `{legacy}` ({line_count} lines)")
            except (OSError, UnicodeDecodeError):
                # TD1-2: Avoid blind exception handling; reading files can fail for expected IO/encoding reasons.
                lines.append(f"- `{legacy}` (unable to read)")
        else:
            lines.append(f"- `{legacy}` ❌ does not exist")
    lines.append("")
    lines.append("**Action:** Add high-level docstring at top explaining purpose. Do not refactor.")
    lines.append("")

    # Recommendations
    lines.append("---")
    lines.append("")
    lines.append("## 6. Recommended Actions")
    lines.append("")
    lines.append("### Immediate (Before Next Feature)")
    lines.append("")
    lines.append("1. Add high-level docstrings to all monster files (>800 lines)")
    lines.append("2. Add section comments (`# === SECTION NAME ===`) to complex functions")
    lines.append("3. Run `ruff check --fix` to auto-fix simple linting issues")
    lines.append("")
    lines.append("### When Touching Files")
    lines.append("")
    lines.append("1. If touching a decomposition candidate: consider splitting if change is significant")
    lines.append("2. If touching a legacy file: document only, do not restructure")
    lines.append("3. If adding new functions: keep complexity < 10 (aim for < 5)")
    lines.append("")
    lines.append("### Periodic")
    lines.append("")
    lines.append("1. Re-run this script monthly to track trends")
    lines.append("2. Update `DECOMPOSITION_CANDIDATES` list as architecture evolves")
    lines.append("3. Review and address top complexity functions")
    lines.append("")

    return "\n".join(lines)


def main():
    print("=" * 60)
    print("Static Analysis & Complexity Scanner")
    print("=" * 60)
    print()

    # Check we're in the right place
    if not (BACKEND_ROOT / "main.py").exists():
        print(f"Error: Cannot find main.py in {BACKEND_ROOT}")
        print("Make sure to run this script from the backend directory.")
        sys.exit(1)

    print(f"Analyzing: {BACKEND_ROOT}")
    print()

    # Generate report
    print("Generating report...")
    report = generate_report()

    # Write to file
    output_path = BACKEND_ROOT.parent / "docs" / "MAINTAINABILITY_SPOTCHECK.md"
    output_path.parent.mkdir(exist_ok=True)
    output_path.write_text(report)
    print(f"Report written to: {output_path}")

    # Also print to console
    print()
    print("=" * 60)
    print("REPORT PREVIEW")
    print("=" * 60)
    print()
    print(report)


if __name__ == "__main__":
    main()
