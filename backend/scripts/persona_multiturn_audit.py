#!/usr/bin/env python3
"""
Persona Multi-Turn Audit Script

Re-runs persona-anchored multi-turn audit for the /chat endpoint.
For each persona, sends 4 sequential chat turns and collects:
- normalized_keys.target_industry
- Tier counts: A, B, C
- Top 3 companies with name, tier, overall_score

Validates:
1. Industry anchor never drops unless user explicitly changes industry
2. Refinement turns change ordering (preferences/constraints affect ranking)
3. Tier A appears where jobs exist in the DB
4. Tier C only appears when DB results are very low

Usage:
    cd backend
    source venv/bin/activate
    python scripts/persona_multiturn_audit.py
"""

import asyncio
import httpx
import json
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional

# Server URL (default to local development)
BASE_URL = "http://localhost:8000"

# ============================================================================
# PERSONAS AND TURNS
# ============================================================================

PERSONAS = [
    {
        "id": "P1",
        "name": "Mental Health Tech Engineer",
        "turns": [
            "Mental health tech companies",
            "Prefer ones hiring backend engineers",
            "In California or nearby",
            "Python and Kubernetes stack"
        ],
        "expected_industry_anchor": "mental_health"  # Expected to persist
    },
    {
        "id": "P2",
        "name": "Fintech Product Manager",
        "turns": [
            "Show me fintech companies",
            "Looking for product manager roles",
            "In New York area",
            "Show me more fintech companies in NYC"
        ],
        "expected_industry_anchor": "fintech"
    },
    {
        "id": "P3",
        "name": "Biotech ML Engineer",
        "turns": [
            "I want to work in biotech",
            "ML engineering positions",
            "Boston area preferred",
            "With focus on drug discovery"
        ],
        "expected_industry_anchor": "biotech"
    },
    {
        "id": "P4",
        "name": "Cybersecurity Engineer",
        "turns": [
            "Show me cybersecurity companies",
            "Security engineering roles",
            "In Silicon Valley",
            "Focus on cloud security"
        ],
        "expected_industry_anchor": "cybersecurity"
    },
    {
        "id": "P5",
        "name": "SaaS Sales Leader",
        "turns": [
            "B2B SaaS companies",
            "Looking for sales leadership roles",
            "New York based",
            "Enterprise sales focus"
        ],
        "expected_industry_anchor": "saas"
    }
]


# ============================================================================
# AUDIT FUNCTIONS
# ============================================================================

async def send_chat_message(
    client: httpx.AsyncClient,
    session_id: str,
    message: str
) -> Dict[str, Any]:
    """Send a single chat message and return the response."""
    payload = {
        "content": message,
        "session_id": session_id
    }

    response = await client.post(
        f"{BASE_URL}/chat",
        json=payload,
        timeout=120.0  # LLM calls can be slow
    )

    if response.status_code != 200:
        print(f"  ERROR: HTTP {response.status_code}: {response.text[:200]}")
        return {"error": response.status_code, "detail": response.text[:200]}

    return response.json()


def extract_audit_data(response_data: Dict[str, Any]) -> Dict[str, Any]:
    """Extract audit-relevant data from the chat response."""
    # Get debug info if available
    raw_extraction = response_data.get("raw_extraction", {})

    # Get normalized_keys (from debug output)
    normalized_keys = raw_extraction.get("normalized_keys", {})
    normalized_fields = raw_extraction.get("normalized_fields", {})
    tier_stats = raw_extraction.get("tier_stats", {"A": 0, "B": 0, "C": 0})

    # Get companies from panel_data or companies field
    panel_data = response_data.get("panel_data", {})
    companies = panel_data.get("companies", []) if panel_data else []
    if not companies:
        companies = response_data.get("companies", []) or []

    # If tier_stats is empty but we have companies, compute it
    if tier_stats == {"A": 0, "B": 0, "C": 0} and companies:
        tier_stats = {"A": 0, "B": 0, "C": 0}
        for c in companies:
            tier = c.get("tier", "C")
            tier_stats[tier] = tier_stats.get(tier, 0) + 1

    # Extract top 3 companies
    top_3 = []
    for c in companies[:3]:
        top_3.append({
            "name": c.get("name", "Unknown"),
            "tier": c.get("tier", "?"),
            "score": c.get("overall_score") or c.get("match_score") or 0.0
        })

    # Get industry key (from multiple possible locations)
    industry_key = (
        normalized_keys.get("target_industry") or
        normalized_fields.get("target_industry") or
        None
    )

    # Get intent
    intent = raw_extraction.get("intent") or response_data.get("extraction_metadata", {}).get("intent")

    return {
        "industry_key": industry_key,
        "tier_stats": tier_stats,
        "top_3": top_3,
        "total_companies": len(companies),
        "intent": intent,
        "constraint_modifiers": raw_extraction.get("constraint_modifiers", {})
    }


def print_persona_table(persona: Dict, turn_results: List[Dict[str, Any]]):
    """Print a summary table for a persona."""
    persona_id = persona["id"]
    persona_name = persona["name"]

    print(f"\n{'='*90}")
    print(f"Persona {persona_id}: {persona_name}")
    print(f"{'='*90}")
    print()
    print(f"{'Turn':<5} | {'Query':<40} | {'industry_key':<20} | {'A':<4} | {'B':<4} | {'C':<4}")
    print(f"{'-'*5}-+-{'-'*40}-+-{'-'*20}-+-{'-'*4}-+-{'-'*4}-+-{'-'*4}")

    for i, (query, result) in enumerate(zip(persona["turns"], turn_results), 1):
        industry = result.get("industry_key") or "None"
        if len(industry) > 20:
            industry = industry[:17] + "..."

        tier_a = result["tier_stats"].get("A", 0)
        tier_b = result["tier_stats"].get("B", 0)
        tier_c = result["tier_stats"].get("C", 0)

        query_display = query[:40] if len(query) <= 40 else query[:37] + "..."

        print(f" {i:<4} | {query_display:<40} | {industry:<20} | {tier_a:<4} | {tier_b:<4} | {tier_c:<4}")

    # Print top 3 for turn 2 (refinement turn with role preference)
    if len(turn_results) >= 2 and turn_results[1].get("top_3"):
        print()
        print(f"Top 3 for Turn 2:")
        for c in turn_results[1]["top_3"]:
            score = c['score']
            if isinstance(score, float):
                score_str = f"{score:.2f}"
            else:
                score_str = str(score)
            print(f"  - {c['name']} (tier={c['tier']}, score={score_str})")


def print_diagnostics(persona: Dict, turn_results: List[Dict[str, Any]]):
    """Print diagnostic checks for a persona."""
    print()
    print("Diagnostics:")

    # Check 1: Industry key persistence
    industry_keys = [r.get("industry_key") for r in turn_results]
    first_industry = industry_keys[0] if industry_keys else None

    if first_industry is None:
        print(f"  [WARN] Industry key was None on Turn 1")
    elif all(k == first_industry or k is None for k in industry_keys):
        non_none = [k for k in industry_keys if k is not None]
        if len(non_none) == len(industry_keys):
            print(f"  [PASS] Industry key stable: {first_industry}")
        else:
            dropped_turns = [i+1 for i, k in enumerate(industry_keys) if k is None]
            print(f"  [WARN] Industry key dropped to None on turns: {dropped_turns}")
    else:
        changes = []
        for i in range(1, len(industry_keys)):
            if industry_keys[i] != industry_keys[i-1]:
                changes.append(f"Turn {i+1}: {industry_keys[i-1]} -> {industry_keys[i]}")
        print(f"  [FAIL] Industry key changed unexpectedly: {changes}")

    # Check 2: Tier A presence
    tier_a_turns = [i+1 for i, r in enumerate(turn_results) if r["tier_stats"].get("A", 0) > 0]
    if tier_a_turns:
        print(f"  [INFO] Tier A appeared on turns: {tier_a_turns}")
    else:
        print(f"  [WARN] No Tier A companies in any turn")

    # Check 3: Tier C fallback
    for i, r in enumerate(turn_results, 1):
        tier_a = r["tier_stats"].get("A", 0)
        tier_b = r["tier_stats"].get("B", 0)
        tier_c = r["tier_stats"].get("C", 0)
        db_results = tier_a + tier_b

        if tier_c > 0:
            if db_results < 2:
                print(f"  [PASS] Turn {i}: Tier C used correctly (DB results: {db_results})")
            else:
                print(f"  [INFO] Turn {i}: Tier C ({tier_c}) mixed with DB results ({db_results})")

    # Check 4: Refinement effects
    if len(turn_results) >= 2:
        turn1_top = [c["name"] for c in turn_results[0].get("top_3", [])]
        turn2_top = [c["name"] for c in turn_results[1].get("top_3", [])]

        if turn1_top and turn2_top:
            # Check if order changed or new companies appeared
            if turn1_top != turn2_top:
                print(f"  [PASS] Refinement Turn 2 changed ordering/companies")
            else:
                print(f"  [INFO] Turn 2 ordering unchanged (may still have score changes)")


async def run_persona_audit(persona: Dict) -> List[Dict[str, Any]]:
    """Run the multi-turn audit for a single persona."""
    persona_id = persona["id"]
    persona_name = persona["name"]

    # Generate unique session ID
    session_id = f"audit_{persona_id}_{uuid.uuid4().hex[:8]}"

    print(f"\nRunning audit for {persona_name}...")
    print(f"  Session ID: {session_id}")

    turn_results = []

    async with httpx.AsyncClient() as client:
        for i, message in enumerate(persona["turns"], 1):
            print(f"  Turn {i}: {message[:50]}...")

            response_data = await send_chat_message(client, session_id, message)

            if "error" in response_data:
                turn_results.append({
                    "industry_key": None,
                    "tier_stats": {"A": 0, "B": 0, "C": 0},
                    "top_3": [],
                    "error": response_data.get("detail", "Unknown error")
                })
            else:
                audit_data = extract_audit_data(response_data)
                turn_results.append(audit_data)

            # Small delay between turns to be nice to the server
            await asyncio.sleep(0.5)

    return turn_results


async def main():
    """Run the full persona multi-turn audit."""
    print("="*90)
    print("PERSONA MULTI-TURN AUDIT")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Server: {BASE_URL}")
    print("="*90)

    all_results = {}

    for persona in PERSONAS:
        try:
            turn_results = await run_persona_audit(persona)
            all_results[persona["id"]] = turn_results

            # Print table for this persona
            print_persona_table(persona, turn_results)
            print_diagnostics(persona, turn_results)

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; audit runner should be explicit about expected transport/shape errors.
            print(f"\nERROR running audit for {persona['name']}: {e}")
            import traceback
            traceback.print_exc()

    # Print final summary
    print("\n" + "="*90)
    print("AUDIT SUMMARY")
    print("="*90)

    passed = 0
    warnings = 0
    failed = 0

    for persona in PERSONAS:
        pid = persona["id"]
        results = all_results.get(pid, [])

        if not results:
            failed += 1
            print(f"  {pid} ({persona['name']}): FAILED - No results")
            continue

        # Check industry persistence
        industry_keys = [r.get("industry_key") for r in results]
        first_industry = industry_keys[0]

        if first_industry is None:
            warnings += 1
            status = "WARN"
        elif all(k == first_industry or k is None for k in industry_keys):
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"

        # Check Tier A presence
        has_tier_a = any(r["tier_stats"].get("A", 0) > 0 for r in results)
        tier_note = "Tier A present" if has_tier_a else "No Tier A"

        print(f"  {pid} ({persona['name']}): {status} - industry={first_industry}, {tier_note}")

    print()
    print(f"Results: {passed} passed, {warnings} warnings, {failed} failed")
    print("="*90)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
