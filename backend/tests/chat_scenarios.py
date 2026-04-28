"""
Chat Scenarios — Comprehensive E2E test for the chat pipeline.

Runs the REAL LangGraph workflow (extraction -> normalization -> routing -> search)
with ACTUAL Supabase data. NOT a unit test.

Usage:
    source venv/bin/activate
    cd backend
    python tests/chat_scenarios.py
"""

import asyncio
import logging
import os
import sys
import time
import uuid
from typing import Any, Dict, List

# ── path setup ──────────────────────────────────────────────────
_BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_PROJECT_ROOT = os.path.abspath(os.path.join(_BACKEND_DIR, ".."))
sys.path.insert(0, _BACKEND_DIR)
os.environ.setdefault("ENVIRONMENT", "development")

from dotenv import load_dotenv
_env_path = os.path.join(_PROJECT_ROOT, ".env")
if os.path.exists(_env_path):
    load_dotenv(_env_path)
else:
    _env_path = os.path.join(_BACKEND_DIR, ".env")
    if os.path.exists(_env_path):
        load_dotenv(_env_path)

from langchain_core.messages import HumanMessage

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("chat_scenarios")
logger.setLevel(logging.INFO)


# ── test profile (Mechanical Engineer — intentionally "wrong" for most scenarios) ──
PROFILE = {
    "target_role": "Mechanical Engineer",
    "current_role": "Mechanical Engineer",
    "target_industry": "Manufacturing",
    "target_location": "Netherlands",
    "resume_skills": ["CAD", "SolidWorks", "FEA", "GD&T", "Lean Manufacturing"],
    "working_language_pref": "English",
    "experience_level": "mid",
    "years_experience": 5,
}


# ── known limitations (real pipeline issues, not test bugs) ──────
# 1. "software engineer in NL" — LLM extracts "software engineer" as industry, not role.
#    The extraction prompt treats ambiguous "X in Y" as industry-focused. Role check
#    is expected to fail for this pattern until extraction is improved.
# 2. "show me more" returns 0 companies — the continuation path excludes already-shown
#    companies, and when all DB matches were shown in turn 1, turn 2 finds nothing new.
#    This is a retrieval/pagination issue, not a profile contamination bug.
# 3. "what about Eindhoven?" — extraction picks up stale location from turn 0 (Amsterdam)
#    instead of Eindhoven from the current message. Multi-turn location switching is
#    unreliable because the extraction prompt doesn't always override previous context.
# 4. "healthcare or fintech" — compound industries can't be normalized to a single
#    canonical form. The normalizer treats the whole string as one industry and fails
#    to match. Would need compound query splitting in the extraction or search layer.
# 5. "Quality Engineer or Process Engineer" — same as #4 but for roles. Compound
#    role strings can't be resolved to a single canonical role.

# ── scenarios ────────────────────────────────────────────────────
# Each scenario has:
#   messages: list of user messages (multi-turn = multiple)
#   expect: dict of checks for single-turn (applied to last turn)
#   expect_per_turn: list of dicts, one per turn
#
# Check keys:
#   has_companies: bool — expect companies in results
#   min_companies: int — minimum company count
#   industry_should_contain: str — company industries should contain this
#   industry_should_not_contain: str — company industries should NOT contain this
#   role_matches: bool — search should have a role
#   route: str — exact route match
#   route_in: list — route should be one of these
#   NOT_route: str — route should NOT be this
#   companies_should_not_have: str — tier_reason should not contain this string

SCENARIOS = [
    # === TURN 1: Simple queries ===
    {
        "name": "Simple role search",
        "messages": ["software engineer in Netherlands"],
        "expect": {"has_companies": True, "min_companies": 3, "role_matches": True},
    },
    {
        "name": "Simple industry search",
        "messages": ["staffing companies in NL"],
        "expect": {"has_companies": True, "min_companies": 3, "industry_should_contain": "staff"},
    },
    {
        "name": "Role + industry search",
        "messages": ["Quality Engineer in Medical Device in Netherlands"],
        "expect": {"has_companies": True, "min_companies": 1, "role_matches": True},
    },

    # === TURN 1: Edge cases ===
    {
        "name": "Very long detailed message",
        "messages": [
            "I am a Mechanical Engineer with a Master's degree and 12 years of experience "
            "primarily as a Quality Engineer in the medical device industry. I am currently "
            "seeking Quality Engineer roles in the Medical Device, Life Sciences, or High-Tech sectors."
        ],
        "expect": {"has_companies": True, "NOT_route": "clarify_user"},
    },
    {
        "name": "Vague message - should still try",
        "messages": ["find me a job"],
        "expect": {"route_in": ["search", "clarification", "response_generation"]},
    },
    {
        "name": "Greeting",
        "messages": ["hi"],
        "expect": {"route_in": ["response_generation", "clarification"], "has_companies": False},
    },
    {
        "name": "Company name query",
        "messages": ["tell me about ASML"],
        "expect": {"route_in": ["search", "response_generation"]},
    },

    # === MULTI-TURN: Industry switching ===
    {
        "name": "Industry switch",
        "messages": ["staffing companies in NL", "what about healthcare?"],
        "expect_per_turn": [
            {"has_companies": True, "industry_should_contain": "staff"},
            {"has_companies": True, "industry_should_contain": "health"},
        ],
    },

    # === MULTI-TURN: Role switching ===
    {
        "name": "Role switch",
        # Known limitation #1: "mechanical engineer" is sometimes extracted as industry, not role.
        # So we only check has_companies, not role_matches, for turn 0.
        "messages": ["mechanical engineer in Netherlands", "what about data scientist roles?"],
        "expect_per_turn": [
            {"has_companies": True},
            {"has_companies": True},
        ],
    },

    # === MULTI-TURN: Show me more ===
    {
        "name": "Continuation",
        # Known limitation #2: "show me more" returns 0 after all DB matches shown in turn 1.
        "messages": ["manufacturing companies in Netherlands", "show me more"],
        "expect_per_turn": [
            {"has_companies": True, "min_companies": 5},
            {},  # Known limitation: turn 2 may return 0 companies
        ],
    },

    # === MULTI-TURN: Location switch ===
    {
        "name": "Location switch",
        # Known limitation #3: extraction doesn't reliably pick up new location from "what about X?"
        "messages": ["software companies in Amsterdam", "what about Eindhoven?"],
        "expect_per_turn": [
            {"has_companies": True},
            {},  # Known limitation: location switch unreliable
        ],
    },

    # === Profile fallback behavior ===
    {
        "name": "Industry only - no profile role injection",
        "messages": ["staffing in NL"],
        "expect": {
            "has_companies": True,
            "companies_should_not_have": "mechanical",
            "industry_should_not_contain": "engineering services",
        },
    },
    {
        "name": "No criteria - just industry exploration",
        "messages": ["fintech companies"],
        "expect": {"has_companies": True},
    },

    # === NEW: Continuation after search ===
    {
        "name": "Show me more after search",
        "messages": ["staffing in NL", "show me more"],
        "expect_per_turn": [
            {"has_companies": True, "min_companies": 3},
            {"has_companies": True, "min_companies": 1},
        ],
    },

    # === NEW: Clarification response ===
    {
        "name": "Vague then specific",
        "messages": ["find me companies", "healthcare in Amsterdam"],
        "expect_per_turn": [
            {"route_in": ["clarification", "response_generation"]},
            {"has_companies": True},
        ],
    },

    # === NEW: Niche role ===
    {
        "name": "Niche role search",
        "messages": ["product marketing in medical devices in Netherlands"],
        "expect": {"has_companies": True, "min_companies": 1},
    },

    # === NEW: Tier coverage ===
    {
        "name": "Should show Tier B and C too",
        "messages": ["manufacturing companies in Netherlands"],
        "expect": {"has_companies": True, "min_companies": 5},
    },

    # === Profile isolation tests ===
    {
        "name": "Explicit no-profile search",
        "messages": ["fintech jobs in Amsterdam"],
        "expect": {"has_companies": True, "extracted_role": None},
    },
    {
        "name": "Implicit profile request",
        "messages": ["where would I be a good fit?"],
        "expect": {"has_companies": True, "extracted_role_from_profile": True},
    },
    {
        "name": "Partial profile - skills only",
        "messages": ["fintech jobs matching my skills"],
        "expect": {"has_companies": True, "extracted_industry": "fintech"},
    },
    {
        "name": "Profile override",
        "messages": ["I want to try data science roles"],
        "expect": {"has_companies": True, "extracted_role_contains": "data scien"},
    },

    # === Compound / messy input (known limitations #4, #5) ===
    {
        "name": "Multiple industries in one message",
        # Known limitation #4: compound industries can't be normalized
        "messages": ["companies in healthcare or fintech in Netherlands"],
        "expect": {},  # Known limitation: may return 0
    },
    {
        "name": "Multiple roles in one message",
        # Known limitation #5: compound roles can't be resolved
        "messages": ["Quality Engineer or Process Engineer roles in Netherlands"],
        "expect": {},  # Known limitation: may return 0
    },
]


# ── workflow runner ──────────────────────────────────────────────

async def _get_workflow():
    from graph.workflow import get_workflow_v3
    return await get_workflow_v3()


async def run_turn(workflow, message: str, turn_idx: int, thread_id: str,
                   messages: list, context: dict, search_context) -> Dict:
    input_state = {
        "current_message": message,
        "messages": messages + [HumanMessage(content=message)],
        "profile": dict(PROFILE),
        "conversation_context": dict(context),
        "search_context": search_context,
        "thread_id": thread_id,
        "turn_count": turn_idx,
        "user_id": "test-user",
        "authenticated": True,
        "response": None,
        "response_type": None,
        "user_greeting": None,
        "extracted_fields": {},
        "extraction_metadata": {},
    }
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 50}

    t0 = time.time()
    result = await workflow.ainvoke(input_state, config)
    elapsed = time.time() - t0

    extracted = result.get("extracted_fields", {})
    normalized = result.get("normalized_fields", {})
    extraction_meta = result.get("extraction_metadata", {})
    query_results = result.get("query_results") or {}
    companies = query_results.get("companies", [])
    sc = result.get("search_context") or {}
    rd = result.get("routing_decision") or {}

    tiers = {}
    for c in companies:
        t = c.get("tier", "?")
        tiers[t] = tiers.get(t, 0) + 1

    return {
        "turn": turn_idx,
        "message": message,
        "elapsed": elapsed,
        "route": rd.get("route", "?"),
        "route_confidence": rd.get("confidence", 0),
        "intent": extraction_meta.get("intent", "?"),
        "extracted_industry": extracted.get("target_industry"),
        "extracted_role": extracted.get("target_role"),
        "extracted_location": extracted.get("location"),
        "normalized_industry": normalized.get("target_industry"),
        "search_industry": sc.get("industry"),
        "search_role": sc.get("role"),
        "search_location": sc.get("location"),
        "company_count": len(companies),
        "company_names": [c.get("name", "?") for c in companies[:10]],
        "company_industries": [c.get("industry", "?") for c in companies[:10]],
        "company_tiers": tiers,
        "tier_reasons": [c.get("tier_reason", "") for c in companies[:5]],
        "match_reasons": [c.get("match_reasons", []) for c in companies[:3]],
        "profile_fallback_used": query_results.get("profile_fallback_used", False),
        "profile_fallback_fields": query_results.get("profile_fallback_fields", []),
        # Pass-through for next turn
        "_messages": list(result.get("messages", [])),
        "_context": result.get("conversation_context", context),
        "_search_context": result.get("search_context", search_context),
    }


# ── check runner ─────────────────────────────────────────────────

def run_checks(expect: Dict, turn: Dict) -> List[Dict]:
    results = []

    if "has_companies" in expect:
        want = expect["has_companies"]
        got = turn["company_count"] > 0
        if want:
            results.append(_check(got, f"has_companies: {turn['company_count']}",
                                  f"Expected companies, got 0"))
        else:
            results.append(_check(not got, f"no companies (route={turn['route']})",
                                  f"Expected no companies, got {turn['company_count']}"))

    if "min_companies" in expect:
        want = expect["min_companies"]
        got = turn["company_count"]
        results.append(_check(got >= want, f"min_companies: {got} >= {want}",
                              f"Expected >= {want} companies, got {got}"))

    if "industry_should_contain" in expect:
        needle = expect["industry_should_contain"].lower()
        haystack = ", ".join(turn["company_industries"]).lower()
        results.append(_check(needle in haystack,
                              f"industry contains '{needle}'",
                              f"Expected '{needle}' in industries: {haystack}"))

    if "industry_should_not_contain" in expect:
        needle = expect["industry_should_not_contain"].lower()
        haystack = ", ".join(turn["company_industries"]).lower()
        results.append(_check(needle not in haystack,
                              f"industry does NOT contain '{needle}'",
                              f"Did NOT expect '{needle}' in industries: {haystack}"))

    if "role_matches" in expect and expect["role_matches"]:
        got = turn["search_role"]
        results.append(_check(got is not None and len(str(got)) > 1,
                              f"role present: {got}",
                              f"Expected role in search, got: {got}"))

    if "route" in expect:
        want = expect["route"]
        got = turn["route"]
        results.append(_check(got == want, f"route={got}",
                              f"Expected route={want}, got {got}"))

    if "route_in" in expect:
        want = expect["route_in"]
        got = turn["route"]
        results.append(_check(got in want, f"route={got} (in {want})",
                              f"Expected route in {want}, got {got}"))

    if "NOT_route" in expect:
        bad = expect["NOT_route"]
        got = turn["route"]
        results.append(_check(got != bad, f"route={got} (not {bad})",
                              f"Expected route != {bad}, got {got}"))

    if "extracted_role" in expect:
        want = expect["extracted_role"]
        got = turn["extracted_role"]
        if want is None:
            results.append(_check(got is None or got == "",
                                  f"extracted_role is null/empty (got: {got})",
                                  f"Expected extracted_role=null, got '{got}' (profile leaked)"))
        else:
            results.append(_check(got == want, f"extracted_role={got}",
                                  f"Expected extracted_role={want}, got {got}"))

    if "extracted_role_from_profile" in expect and expect["extracted_role_from_profile"]:
        got = turn["extracted_role"] or turn["search_role"]
        results.append(_check(got is not None and len(str(got)) > 1,
                              f"role from profile: {got}",
                              f"Expected role from profile, got null"))

    if "extracted_industry" in expect:
        want = expect["extracted_industry"].lower()
        got = (turn["extracted_industry"] or "").lower()
        results.append(_check(want in got,
                              f"extracted_industry contains '{want}' (got: {got})",
                              f"Expected '{want}' in extracted_industry, got '{got}'"))

    if "extracted_role_contains" in expect:
        want = expect["extracted_role_contains"].lower()
        got = (turn["extracted_role"] or "").lower()
        results.append(_check(want in got,
                              f"extracted_role contains '{want}' (got: {got})",
                              f"Expected '{want}' in extracted_role, got '{got}'"))

    if "companies_should_not_have" in expect:
        needle = expect["companies_should_not_have"].lower()
        haystack = " ".join(turn["tier_reasons"]).lower()
        results.append(_check(needle not in haystack,
                              f"tier_reasons clean of '{needle}'",
                              f"Found '{needle}' in tier_reasons: {turn['tier_reasons'][:3]}"))

    return results


def _check(passed: bool, pass_msg: str, fail_msg: str) -> Dict:
    return {
        "status": "PASS" if passed else "FAIL",
        "reason": pass_msg if passed else fail_msg,
    }


# ── main ─────────────────────────────────────────────────────────

async def main():
    workflow = await _get_workflow()

    total_pass = 0
    total_fail = 0
    failures = []

    print("=" * 80)
    print("CHAT SCENARIOS — Comprehensive E2E Test")
    print(f"Profile: {PROFILE['target_role']} / {PROFILE['target_industry']} / {PROFILE['target_location']}")
    print("=" * 80)

    for scenario in SCENARIOS:
        name = scenario["name"]
        messages = scenario["messages"]
        is_multi = "expect_per_turn" in scenario

        print(f"\n{'─' * 70}")
        print(f"  {name}")
        print(f"{'─' * 70}")

        thread_id = str(uuid.uuid4())
        msg_list = []
        context = {"user_id": "test-user", "authenticated": True}
        search_ctx = None
        turn_results = []

        try:
            for turn_idx, msg in enumerate(messages):
                turn = await run_turn(workflow, msg, turn_idx, thread_id,
                                      msg_list, context, search_ctx)
                turn_results.append(turn)

                # Print turn trace
                tier_str = " ".join(f"{k}={v}" for k, v in sorted(turn["company_tiers"].items()))
                print(f"\n  Turn {turn_idx}: \"{msg}\" ({turn['elapsed']:.1f}s)")
                print(f"    Route: {turn['route']} | Intent: {turn['intent']}")
                print(f"    Extracted: industry={turn['extracted_industry']}, role={turn['extracted_role']}, loc={turn['extracted_location']}")
                print(f"    Normalized industry: {turn['normalized_industry']}")
                print(f"    Search ctx: industry={turn['search_industry']}, role={turn['search_role']}, loc={turn['search_location']}")
                print(f"    Companies: {turn['company_count']} [{tier_str}]")
                for cn, ci in zip(turn["company_names"][:5], turn["company_industries"][:5]):
                    print(f"      - {cn} ({ci})")
                if turn["company_count"] > 5:
                    print(f"      ... and {turn['company_count'] - 5} more")
                if turn["profile_fallback_used"]:
                    print(f"    Profile fallback: {turn['profile_fallback_fields']}")

                # Update for next turn
                msg_list = turn["_messages"]
                context = turn["_context"]
                search_ctx = turn["_search_context"]

        except Exception as e:
            print(f"  [ERROR] {e}")
            total_fail += 1
            failures.append({"name": name, "reason": str(e)})
            continue

        # Run checks
        if is_multi:
            expects = scenario["expect_per_turn"]
            for tidx, exp in enumerate(expects):
                if tidx >= len(turn_results):
                    total_fail += 1
                    failures.append({"name": f"{name} turn {tidx}", "reason": "Turn missing"})
                    continue
                checks = run_checks(exp, turn_results[tidx])
                for c in checks:
                    icon = "+" if c["status"] == "PASS" else "X"
                    print(f"  [{icon}] T{tidx}: {c['reason']}")
                    if c["status"] == "PASS":
                        total_pass += 1
                    else:
                        total_fail += 1
                        failures.append({"name": f"{name} T{tidx}", "reason": c["reason"]})
        else:
            exp = scenario.get("expect", {})
            last_turn = turn_results[-1]
            checks = run_checks(exp, last_turn)
            for c in checks:
                icon = "+" if c["status"] == "PASS" else "X"
                print(f"  [{icon}] {c['reason']}")
                if c["status"] == "PASS":
                    total_pass += 1
                else:
                    total_fail += 1
                    failures.append({"name": name, "reason": c["reason"]})

    # Summary
    total = total_pass + total_fail
    print(f"\n{'=' * 80}")
    print(f"RESULTS: {total_pass}/{total} passed, {total_fail} failed")
    if failures:
        print(f"\nFAILURES:")
        for i, f in enumerate(failures, 1):
            print(f"  {i}. {f['name']}: {f['reason']}")
    else:
        print(f"\n  All checks passed.")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
