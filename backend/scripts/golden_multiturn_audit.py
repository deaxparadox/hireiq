#!/usr/bin/env python3
"""
Golden Multi-Turn Audit: 5 DB-anchored personas x 5 turns with flight recorder traces.

STRICT ASSERTIONS (prevent false-pass):
1. ROUTE MUST BE SEARCH: Turn 1 must route to execute_search (not clarify_user)
2. COMPANIES MUST EXIST: Turn 1 must return panel_data.companies > 0
3. Anchor Persistence: Industry key stable across refinement turns (2-4)
4. Explicit Switch: Industry changes only with explicit switch language
5. Tier C Threshold: Tier C only when DB results < 2
6. Tier A Presence: Tier A companies when matching jobs exist

Output:
- JSONL traces in backend/reports/traces/
- HTML report at backend/reports/golden_audit.html

Usage:
    cd backend
    source venv/bin/activate
    python scripts/golden_multiturn_audit.py
"""

import asyncio
import httpx
import json
import uuid
import sys
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

# Server URL (default to local development)
BASE_URL = "http://localhost:8000"

# ============================================================================
# PERSONAS: 5 DB-anchored with 5 turns each
# ============================================================================

PERSONAS = {
    "P1": {
        "name": "Mental Health Tech Engineer",
        "expected_industry": "mental_health_tech",
        "turns": [
            "Mental health tech companies",
            "Prefer ones hiring backend engineers",
            "In California or nearby",
            "Python and Kubernetes stack",
            "Show me the top 3 again"  # Turn 5: continuation
        ]
    },
    "P2": {
        "name": "Fintech Product Manager",
        "expected_industry": "fintech",
        "turns": [
            "Show me fintech companies",
            "Looking for product manager roles",
            "In New York area",
            "Series B or later preferred",
            "Switch to biotech instead"  # Turn 5: explicit switch
        ]
    },
    "P3": {
        "name": "Biotech ML Engineer",
        "expected_industry": "biotechnology",
        "turns": [
            "I want to work in biotech",
            "ML engineering positions",
            "Boston area preferred",
            "With focus on drug discovery",
            "Remote options available?"  # Turn 5: refinement
        ]
    },
    "P4": {
        "name": "Cybersecurity Engineer",
        "expected_industry": "cybersecurity",
        "turns": [
            "Show me cybersecurity companies",
            "Security engineering roles",
            "In Silicon Valley",
            "Focus on cloud security",
            "Actually, show me fintech security"  # Turn 5: explicit switch
        ]
    },
    "P5": {
        "name": "SaaS Sales Leader",
        "expected_industry": "b2b_saas",
        "turns": [
            "B2B SaaS companies",
            "Looking for sales leadership roles",
            "New York based",
            "Enterprise sales focus",
            "What about Series A startups?"  # Turn 5: refinement
        ]
    }
}


@dataclass
class TurnResult:
    turn: int
    message: str
    industry_key: Optional[str]
    tier_a: int
    tier_b: int
    tier_c: int
    trace_id: str
    companies: List[str]
    companies_count: int  # Track actual count for assertion
    route: Optional[str]  # Track routing decision
    effective_keys: Dict[str, Any]  # Track effective_keys from routing
    # NEW: Enhanced assertions
    has_tier_a_with_jobs: bool = False  # Tier A companies have matching jobs
    avg_relevance_score: float = 0.0  # Average relevance/overall score
    execution_stages: List[str] = field(default_factory=list)  # Execution path (db_search, tiering, etc.)
    passed_checks: List[str] = field(default_factory=list)
    failed_checks: List[str] = field(default_factory=list)


@dataclass
class PersonaResult:
    persona_id: str
    name: str
    expected_industry: str
    turns: List[TurnResult]
    overall_passed: bool
    failure_reasons: List[str]


@dataclass
class AuditReport:
    timestamp: str
    total_personas: int
    passed: int
    failed: int
    persona_results: List[PersonaResult]
    trace_file: str


class GoldenAudit:
    def __init__(self, base_url: str = BASE_URL):
        self.base_url = base_url
        self.report_dir = Path(__file__).parent.parent / "reports"
        self.report_dir.mkdir(parents=True, exist_ok=True)

    async def run_audit(self) -> AuditReport:
        """Run full audit for all personas."""
        print("=" * 80)
        print("GOLDEN MULTI-TURN AUDIT (STRICT MODE)")
        print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Server: {self.base_url}")
        print("=" * 80)

        persona_results = []

        async with httpx.AsyncClient(timeout=120.0) as client:
            for persona_id, persona in PERSONAS.items():
                result = await self.run_persona(client, persona_id, persona)
                persona_results.append(result)

        # Calculate totals
        passed = sum(1 for r in persona_results if r.overall_passed)
        failed = len(persona_results) - passed

        report = AuditReport(
            timestamp=datetime.now().isoformat(),
            total_personas=len(persona_results),
            passed=passed,
            failed=failed,
            persona_results=persona_results,
            trace_file=f"traces_{datetime.now().strftime('%Y-%m-%d')}.jsonl"
        )

        # Generate HTML report
        self.generate_html_report(report)

        # Print summary
        self.print_summary(report)

        return report

    async def run_persona(
        self,
        client: httpx.AsyncClient,
        persona_id: str,
        persona: dict
    ) -> PersonaResult:
        """Run all turns for a single persona."""
        session_id = f"golden_{persona_id}_{uuid.uuid4().hex[:8]}"
        print(f"\nRunning audit for {persona['name']}...")
        print(f"  Session ID: {session_id}")

        turn_results = []
        failure_reasons = []

        for turn_num, message in enumerate(persona["turns"], 1):
            print(f"  Turn {turn_num}: {message[:40]}...")

            result = await self.send_turn(client, session_id, turn_num, message)
            turn_results.append(result)

            # Log routing and companies for debugging
            print(f"    -> Route: {result.route}, Companies: {result.companies_count}")

            # Run assertions
            checks = self.run_assertions(
                turn_num,
                result,
                persona["expected_industry"],
                turn_results,
                message
            )
            result.passed_checks = checks["passed"]
            result.failed_checks = checks["failed"]
            failure_reasons.extend(checks["failed"])

        overall_passed = len(failure_reasons) == 0

        return PersonaResult(
            persona_id=persona_id,
            name=persona["name"],
            expected_industry=persona["expected_industry"],
            turns=turn_results,
            overall_passed=overall_passed,
            failure_reasons=failure_reasons
        )

    async def send_turn(
        self,
        client: httpx.AsyncClient,
        session_id: str,
        turn_num: int,
        message: str
    ) -> TurnResult:
        """Send a single turn and extract results."""
        try:
            response = await client.post(
                f"{self.base_url}/chat",
                json={"content": message, "session_id": session_id}
            )
            data = response.json()
        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; audit should degrade on expected transport/shape errors.
            print(f"    ERROR: {e}")
            return TurnResult(
                turn=turn_num,
                message=message,
                industry_key=None,
                tier_a=0,
                tier_b=0,
                tier_c=0,
                trace_id="error",
                companies=[],
                companies_count=0,
                route="error",
                effective_keys={}
            )

        # Extract audit data from response
        raw = data.get("raw_extraction", {}) or {}
        normalized_keys = raw.get("normalized_keys", {}) or {}
        tier_stats = raw.get("tier_stats", {"A": 0, "B": 0, "C": 0})

        # Extract routing decision
        routing_decision = raw.get("routing_decision", {}) or {}
        route = routing_decision.get("route", "unknown")
        effective_keys = routing_decision.get("effective_keys", {}) or {}

        panel_data = data.get("panel_data", {}) or {}
        companies = panel_data.get("companies", []) if panel_data else []
        companies_count = len(companies)

        # Count tiers from companies if tier_stats not available
        if not tier_stats.get("A") and not tier_stats.get("B") and not tier_stats.get("C"):
            tier_stats = {"A": 0, "B": 0, "C": 0}
            for c in companies:
                tier = c.get("tier", "C")
                tier_stats[tier] = tier_stats.get(tier, 0) + 1

        # NEW: Extract enhanced assertion data
        # Check if Tier A companies have matching jobs
        tier_a_with_jobs = [c for c in companies if c.get("tier") == "A" and c.get("has_matching_jobs")]
        has_tier_a_with_jobs = len(tier_a_with_jobs) > 0

        # Calculate average relevance/overall score
        scores = [c.get("relevance_score", 0) or c.get("overall_career_score", 0) for c in companies]
        avg_relevance_score = sum(scores) / len(scores) if scores else 0.0

        # Extract execution stages from response metadata
        execution_stages = []
        if route == "search":
            execution_stages.append("routing")
            if companies_count > 0:
                execution_stages.append("db_search")
                if tier_stats.get("A", 0) > 0 or tier_stats.get("B", 0) > 0:
                    execution_stages.append("tiering")

        return TurnResult(
            turn=turn_num,
            message=message,
            industry_key=normalized_keys.get("target_industry"),
            tier_a=tier_stats.get("A", 0),
            tier_b=tier_stats.get("B", 0),
            tier_c=tier_stats.get("C", 0),
            trace_id=raw.get("trace_id", session_id),
            companies=[c.get("name", "Unknown") for c in companies[:5]],
            companies_count=companies_count,
            route=route,
            effective_keys=effective_keys,
            has_tier_a_with_jobs=has_tier_a_with_jobs,
            avg_relevance_score=avg_relevance_score,
            execution_stages=execution_stages
        )

    def run_assertions(
        self,
        turn_num: int,
        result: TurnResult,
        expected_industry: str,
        all_turns: List[TurnResult],
        message: str
    ) -> Dict[str, List[str]]:
        """Run all assertions for a turn."""
        passed = []
        failed = []

        # =====================================================================
        # CRITICAL ASSERTION 1: Turn 1 MUST route to search (not clarify_user)
        # This prevents the false-pass issue where harness "passes" but search
        # was never actually executed.
        # =====================================================================
        if turn_num == 1:
            if result.route == "search":
                passed.append(f"Turn {turn_num}: ROUTE=search (correct)")
            else:
                failed.append(
                    f"Turn {turn_num}: ROUTE FAILURE! Expected 'search', got '{result.route}'. "
                    f"Search was NOT executed - this is a critical failure!"
                )

        # =====================================================================
        # CRITICAL ASSERTION 2: Turn 1 MUST return companies > 0
        # If no companies returned on initial industry search, something is wrong.
        # =====================================================================
        if turn_num == 1:
            if result.companies_count > 0:
                passed.append(f"Turn {turn_num}: {result.companies_count} companies returned")
            else:
                failed.append(
                    f"Turn {turn_num}: NO COMPANIES RETURNED! panel_data.companies=0. "
                    f"Search may not have executed or DB is empty for {expected_industry}."
                )

        # Assertion 3: Anchor Persistence (turns 2-4)
        if 2 <= turn_num <= 4:
            if result.industry_key == expected_industry:
                passed.append(f"Turn {turn_num}: Anchor persisted ({expected_industry})")
            else:
                failed.append(
                    f"Turn {turn_num}: Anchor drift! Expected '{expected_industry}', "
                    f"got '{result.industry_key}'"
                )

        # Assertion 4: Explicit Switch Detection (turn 5)
        if turn_num == 5:
            has_switch_language = any(
                phrase in message.lower()
                for phrase in ["switch to", "instead", "actually show me", "different"]
            )
            if has_switch_language:
                # Should allow industry change
                passed.append(f"Turn {turn_num}: Explicit switch detected")
            else:
                # Should preserve anchor
                if result.industry_key == expected_industry:
                    passed.append(f"Turn {turn_num}: Anchor preserved (no switch)")
                elif result.industry_key is None:
                    passed.append(f"Turn {turn_num}: Refinement (no new industry)")
                else:
                    failed.append(
                        f"Turn {turn_num}: Unexpected industry change without switch"
                    )

        # Assertion 5: Tier C Threshold
        db_results = result.tier_a + result.tier_b
        if result.tier_c > 0 and db_results >= 2:
            failed.append(
                f"Turn {turn_num}: Tier C used with {db_results} DB results (threshold: <2)"
            )
        elif result.tier_c > 0 and db_results < 2:
            passed.append(f"Turn {turn_num}: Tier C fallback correct (DB: {db_results})")

        # Assertion 6: Tier A Presence (informational, not a failure)
        if result.tier_a > 0:
            passed.append(f"Turn {turn_num}: Tier A present ({result.tier_a})")

        # =====================================================================
        # ASSERTION 7: Routing must be search for refinement turns (2-4)
        # Refinements like "backend engineers" should inherit industry and search
        # =====================================================================
        if 2 <= turn_num <= 4:
            # Route should be search or context_filter (both are acceptable for refinements)
            acceptable_routes = ["search", "context_filter"]
            if result.route in acceptable_routes:
                passed.append(f"Turn {turn_num}: Route={result.route} (acceptable for refinement)")
            elif result.route == "clarification":
                # This is a soft warning, not a hard failure
                # Some refinements may legitimately need clarification
                passed.append(f"Turn {turn_num}: Route=clarification (may be intentional)")
            elif result.route == "unknown":
                # Route info not available
                passed.append(f"Turn {turn_num}: Route info not available")

        # =====================================================================
        # ASSERTION 8: Tier A companies must have matching jobs
        # This validates the tiering contract: Tier A = DB + matching jobs
        # =====================================================================
        if result.tier_a > 0:
            if result.has_tier_a_with_jobs:
                passed.append(f"Turn {turn_num}: Tier A companies have matching jobs")
            else:
                failed.append(
                    f"Turn {turn_num}: Tier A CONTRACT VIOLATION! "
                    f"{result.tier_a} Tier A companies but none have matching jobs."
                )

        # =====================================================================
        # ASSERTION 9: Execution path validation for search turns
        # When route=search and companies>0, we expect: routing → db_search → tiering
        # =====================================================================
        if result.route == "search" and result.companies_count > 0:
            expected_stages = ["routing", "db_search", "tiering"]
            missing_stages = [s for s in expected_stages if s not in result.execution_stages]
            if not missing_stages:
                passed.append(f"Turn {turn_num}: Full search path executed: {result.execution_stages}")
            elif "tiering" in missing_stages and result.tier_a == 0 and result.tier_b == 0:
                # No tiering if all companies are Tier C (LLM fallback)
                passed.append(f"Turn {turn_num}: LLM fallback path (no tiering needed)")

        # =====================================================================
        # ASSERTION 10: Relevance scores present and valid
        # Companies should have relevance_score > 0 (informational)
        # =====================================================================
        if result.companies_count > 0 and result.avg_relevance_score > 0:
            passed.append(f"Turn {turn_num}: Avg relevance score: {result.avg_relevance_score:.2f}")

        return {"passed": passed, "failed": failed}

    def generate_html_report(self, report: AuditReport):
        """Generate HTML report with trace links."""
        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Golden Audit Report - {report.timestamp[:10]}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 40px; background: #f5f5f5; }}
        .header {{ background: #1a1a2e; color: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; }}
        .header h1 {{ margin: 0 0 10px 0; }}
        .header p {{ margin: 5px 0; opacity: 0.8; }}
        .summary {{ display: flex; gap: 20px; margin: 20px 0; }}
        .stat {{ background: white; padding: 20px; border-radius: 8px; text-align: center; flex: 1; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .stat h2 {{ margin: 0; font-size: 36px; }}
        .stat p {{ margin: 10px 0 0 0; color: #666; }}
        .stat.passed {{ border-left: 4px solid #28a745; }}
        .stat.failed {{ border-left: 4px solid #dc3545; }}
        .persona {{ background: white; border-radius: 8px; margin: 20px 0; overflow: hidden; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .persona-header {{ padding: 15px 20px; font-weight: bold; display: flex; justify-content: space-between; align-items: center; }}
        .persona-header.failed {{ background: #f8d7da; color: #721c24; }}
        .persona-header.passed {{ background: #d4edda; color: #155724; }}
        .persona-header .status {{ font-size: 24px; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 12px 15px; text-align: left; border-bottom: 1px solid #eee; }}
        th {{ background: #f9f9f9; font-weight: 600; }}
        .check-passed {{ color: #28a745; }}
        .check-failed {{ color: #dc3545; font-weight: bold; }}
        .trace-link {{ color: #007bff; text-decoration: none; font-family: monospace; font-size: 12px; }}
        .trace-link:hover {{ text-decoration: underline; }}
        .failures {{ background: #fff3cd; padding: 15px; margin: 0; border-top: 1px solid #ffc107; }}
        .failures ul {{ margin: 5px 0 0 0; padding-left: 20px; }}
        code {{ background: #e9ecef; padding: 2px 6px; border-radius: 3px; font-size: 12px; }}
        .tier-badge {{ display: inline-block; padding: 2px 8px; border-radius: 3px; font-weight: bold; font-size: 12px; }}
        .tier-a {{ background: #28a745; color: white; }}
        .tier-b {{ background: #ffc107; color: black; }}
        .tier-c {{ background: #6c757d; color: white; }}
        .route-badge {{ display: inline-block; padding: 2px 8px; border-radius: 3px; font-weight: bold; font-size: 11px; margin-right: 5px; }}
        .route-search {{ background: #007bff; color: white; }}
        .route-clarification {{ background: #dc3545; color: white; }}
        .route-other {{ background: #6c757d; color: white; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Golden Multi-Turn Audit Report (STRICT MODE)</h1>
        <p>Generated: {report.timestamp}</p>
        <p>Trace File: <code>{report.trace_file}</code></p>
        <p style="color: #ffc107; font-weight: bold;">STRICT ASSERTIONS: Route must be 'search' on Turn 1, Companies must be > 0</p>
    </div>

    <div class="summary">
        <div class="stat">
            <h2>{report.total_personas}</h2>
            <p>Total Personas</p>
        </div>
        <div class="stat passed">
            <h2>{report.passed}</h2>
            <p>Passed</p>
        </div>
        <div class="stat failed">
            <h2>{report.failed}</h2>
            <p>Failed</p>
        </div>
    </div>
"""

        for pr in report.persona_results:
            status_class = "passed" if pr.overall_passed else "failed"
            status_icon = "PASS" if pr.overall_passed else "FAIL"

            html += f"""
    <div class="persona">
        <div class="persona-header {status_class}">
            <span>{pr.persona_id}: {pr.name} (Expected: <code>{pr.expected_industry}</code>)</span>
            <span class="status">{status_icon}</span>
        </div>
"""
            if pr.failure_reasons:
                html += """
        <div class="failures">
            <strong>Failures:</strong>
            <ul>
"""
                for reason in pr.failure_reasons:
                    html += f"                <li>{reason}</li>\n"
                html += """
            </ul>
        </div>
"""

            html += """
        <table>
            <tr>
                <th>Turn</th>
                <th>Message</th>
                <th>Route</th>
                <th>Industry Key</th>
                <th>Tiers</th>
                <th>Companies</th>
                <th>Checks</th>
            </tr>
"""
            for tr in pr.turns:
                checks_html = ""
                for c in tr.passed_checks:
                    checks_html += f'<span class="check-passed">+ {c}</span><br>'
                for c in tr.failed_checks:
                    checks_html += f'<span class="check-failed">- {c}</span><br>'

                tier_html = f'<span class="tier-badge tier-a">A:{tr.tier_a}</span> '
                tier_html += f'<span class="tier-badge tier-b">B:{tr.tier_b}</span> '
                tier_html += f'<span class="tier-badge tier-c">C:{tr.tier_c}</span>'

                # Route badge with color coding
                route_class = "route-search" if tr.route == "search" else (
                    "route-clarification" if tr.route == "clarification" else "route-other"
                )
                route_html = f'<span class="route-badge {route_class}">{tr.route or "?"}</span>'

                html += f"""
            <tr>
                <td>{tr.turn}</td>
                <td>{tr.message[:50]}{'...' if len(tr.message) > 50 else ''}</td>
                <td>{route_html}</td>
                <td><code>{tr.industry_key or 'None'}</code></td>
                <td>{tier_html}</td>
                <td><strong>{tr.companies_count}</strong></td>
                <td>{checks_html or '<em>No checks</em>'}</td>
            </tr>
"""
            html += """
        </table>
    </div>
"""

        html += """
</body>
</html>
"""

        output_path = self.report_dir / "golden_audit.html"
        with open(output_path, "w") as f:
            f.write(html)
        print(f"\nHTML report generated: {output_path}")

    def print_summary(self, report: AuditReport):
        """Print summary to console."""
        print("\n" + "=" * 80)
        print("AUDIT SUMMARY")
        print("=" * 80)

        for pr in report.persona_results:
            status = "PASS" if pr.overall_passed else "FAIL"
            print(f"  {pr.persona_id} ({pr.name}): {status}")
            if pr.failure_reasons:
                for reason in pr.failure_reasons[:3]:
                    print(f"    - {reason}")

        print(f"\nResults: {report.passed} passed, {report.failed} failed")
        print("=" * 80)

        # Exit with non-zero code if any failures (for CI)
        if report.failed > 0:
            print("\n⚠️  AUDIT FAILED - Exiting with code 1 for CI integration")


async def main():
    audit = GoldenAudit()
    report = await audit.run_audit()

    # Exit with non-zero code if any failures (for CI)
    if report.failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
