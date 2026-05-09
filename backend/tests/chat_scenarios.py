# backend/tests/chat_scenarios.py
"""
Chat quality test — runs scenarios directly against handle_chat_message.

Usage:
    source venv/bin/activate && cd backend
    python tests/chat_scenarios.py
"""
import asyncio
import logging
import os
import sys
import uuid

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

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("chat_scenarios")
logger.setLevel(logging.INFO)

# Profile intentionally "wrong" — Mechanical Engineer — to detect profile contamination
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

SCENARIOS = [
    {
        "name": "fintech Amsterdam",
        "messages": ["fintech companies in Amsterdam"],
        "expect": {"has_companies": True, "industry_contains": "fintech", "no_profile_contamination": True},
    },
    {
        "name": "staffing NL",
        "messages": ["staffing in NL"],
        "expect": {"has_companies": True, "industry_contains": "staffing", "no_profile_contamination": True},
    },
    {
        "name": "software engineer NL",
        "messages": ["software engineer in Netherlands"],
        "expect": {"has_companies": True},
    },
    {
        "name": "quality engineer medical",
        "messages": ["Quality Engineer in Medical Device in Netherlands"],
        "expect": {"has_companies": True},
    },
    {
        "name": "greeting no search",
        "messages": ["hi"],
        "expect": {"has_companies": False},
    },
    {
        "name": "vague clarify or broad",
        "messages": ["find me companies"],
        "expect": {"has_companies_or_question": True},
    },
    {
        "name": "show me more deduplication",
        "messages": ["staffing in NL", "show me more"],
        "expect_per_turn": [
            {"has_companies": True},
            {"has_companies": True},
        ],
    },
    {
        "name": "industry switch",
        "messages": ["staffing in NL", "what about healthcare?"],
        "expect_per_turn": [
            {"has_companies": True, "industry_contains": "staffing"},
            {"has_companies": True, "industry_contains": "health"},
        ],
    },
    {
        "name": "role switch",
        "messages": ["mechanical engineer in NL", "what about data scientist?"],
        "expect_per_turn": [
            {"has_companies": True},
            {"has_companies": True},
        ],
    },
    {
        "name": "profile skills no industry injection",
        "messages": ["find fintech jobs matching my skills"],
        "expect": {"has_companies": True, "no_profile_contamination": True},
    },
    # ── Audit Part 8: previously-missing scenarios ────────────────────────────
    {
        # Multi-field extraction: role + company_type + location + salary in one
        # query. None of the prior scenarios stressed simultaneous company_type
        # and salary parsing.
        "name": "multi-field role+type+location+salary",
        "messages": ["data scientist at a startup in Amsterdam paying over 80k"],
        "expect": {"has_companies": True, "no_profile_contamination": True},
    },
    {
        # Skills-only query: no role, no industry. Tests the path where the
        # agent must rely on skills extraction alone.
        "name": "skills-only python kubernetes",
        "messages": ["companies hiring for Python and Kubernetes"],
        "expect": {"has_companies": True, "no_profile_contamination": True},
    },
    {
        # Company detail lookup: exercises the get_company_details tool path
        # at chat_agent.py:~224, which had zero coverage in the prior
        # scenarios. Either the agent returns the specific company OR a
        # conversational response about it; both are acceptable.
        "name": "company details lookup bunq",
        "messages": ["tell me about bunq"],
        "expect": {"has_companies_or_question": True, "response_contains": "bunq"},
    },
    {
        # Ambiguous role-vs-industry: "consulting" can be either. The agent
        # should classify it as an industry here (not as a role).
        # If it ends up in target_role instead, the run still completes —
        # we just assert the run produces results.
        "name": "ambiguous consulting NL",
        "messages": ["consulting in the Netherlands"],
        "expect": {"has_companies": True, "no_profile_contamination": True},
    },
    {
        # Explicit profile reference: profile injection is the EXPECTED
        # behavior here, the opposite of every prior contamination check.
        # Mechanical-engineering profile → manufacturing companies are the
        # right answer.
        "name": "profile reference my background",
        "messages": ["find jobs matching my background"],
        "expect": {"has_companies": True, "profile_expected": True},
    },
]


def _extract_dominant_industry(companies: list) -> str:
    if not companies:
        return ""
    from collections import Counter
    industries = [c.get("industry", "").lower() for c in companies if c.get("industry")]
    if not industries:
        return ""
    return Counter(industries).most_common(1)[0][0]


def _is_manufacturing_contaminated(companies: list) -> bool:
    industry = _extract_dominant_industry(companies)
    return "manufactur" in industry


async def run_scenario(messages: list) -> list:
    from services.chat.chat_agent import handle_chat_message

    results = []
    thread_id = str(uuid.uuid4())
    history = []
    shown_ids = []

    for msg in messages:
        try:
            result = await handle_chat_message(
                message=msg,
                history=history,
                profile=PROFILE,
                thread_id=thread_id,
                shown_company_ids=shown_ids,
            )
            companies = result.get("companies", [])
            results.append({
                "message": msg,
                "companies": companies,
                "has_companies": len(companies) > 0,
                "response": result.get("response", ""),
                "search_context": result.get("search_context", {}),
            })
            history.append({"role": "user", "content": msg})
            history.append({"role": "assistant", "content": result.get("response", "")})
            for c in companies:
                cid = c.get("id") or c.get("company_id")
                if cid and cid not in shown_ids:
                    shown_ids.append(cid)
        except Exception as e:  # noqa: BLE001 — diagnostic harness; capture any failure per turn so the run continues across all scenarios
            logger.error(f"Error on '{msg}': {e}")
            results.append({"message": msg, "companies": [], "has_companies": False, "response": "", "search_context": {}, "error": str(e)})

    return results


def _check_turn(result: dict, expect: dict) -> list:
    issues = []

    if "has_companies" in expect:
        if result["has_companies"] != expect["has_companies"]:
            issues.append(f"has_companies={result['has_companies']} expected={expect['has_companies']}")

    if "has_companies_or_question" in expect:
        if not result["has_companies"] and "?" not in result.get("response", ""):
            issues.append("neither companies nor question in response")

    if "industry_contains" in expect:
        needle = expect["industry_contains"].lower()
        ctx = result.get("search_context", {})
        # Check search_context first (what was actually searched for),
        # then fall back to dominant company industry label.
        # Company industry labels in DB often differ from search terms
        # (e.g. searching "staffing" returns companies tagged "facilities services").
        ctx_industry = str(ctx.get("target_industry", "")).lower()
        dominant = _extract_dominant_industry(result["companies"])
        if needle not in ctx_industry and needle not in dominant:
            issues.append(f"industry: search_context='{ctx_industry}', dominant='{dominant}', expected to contain '{needle}'")

    if "no_profile_contamination" in expect:
        if _is_manufacturing_contaminated(result["companies"]):
            issues.append("profile contamination: returned Manufacturing companies")

    if "profile_expected" in expect:
        # Inverse of no_profile_contamination: when the user explicitly asks
        # for jobs matching their background, the profile (Mechanical
        # Engineer + Manufacturing) SHOULD drive the result. Empty results
        # or all non-manufacturing both fail this scenario.
        if not result["companies"]:
            issues.append("profile_expected: no companies returned")
        elif not _is_manufacturing_contaminated(result["companies"]):
            issues.append("profile_expected: dominant industry is not manufacturing")

    if "response_contains" in expect:
        needle = str(expect["response_contains"]).lower()
        if needle not in (result.get("response") or "").lower():
            issues.append(f"response_contains: '{needle}' not in response")

    return issues


async def main():
    passed = 0
    failed = 0
    all_issues = []

    for scenario in SCENARIOS:
        name = scenario["name"]
        messages = scenario["messages"]
        print(f"\n{'='*55}")
        print(f"SCENARIO: {name}")

        results = await run_scenario(messages)

        expects = scenario.get("expect_per_turn") or [scenario.get("expect", {})] * len(messages)

        scenario_ok = True
        for i, (res, exp) in enumerate(zip(results, expects)):
            if not exp:
                continue
            msg = messages[i]
            companies = res["companies"]
            ctx = res.get("search_context", {})
            print(f"  Turn {i+1}: '{msg}'")
            print(f"    companies={len(companies)}, has={res['has_companies']}, ctx={ctx}")
            if res.get("error"):
                print(f"    ERROR: {res['error']}")
                scenario_ok = False
                continue

            issues = _check_turn(res, exp)
            if issues:
                print(f"    ISSUES: {issues}")
                scenario_ok = False
                all_issues.append({"scenario": name, "turn": i + 1, "issues": issues})
            else:
                print(f"    OK ✓")

        if scenario_ok:
            passed += 1
            print(f"  PASS ✓")
        else:
            failed += 1
            print(f"  FAIL ✗")

    total = passed + failed
    pct = int(passed / total * 100) if total > 0 else 0
    print(f"\n{'='*55}")
    print(f"OVERALL: {passed}/{total} pass ({pct}%)")
    if all_issues:
        print(f"\nISSUES ({len(all_issues)}):")
        for iss in all_issues:
            print(f"  [{iss['scenario']} t{iss['turn']}]: {'; '.join(iss['issues'])}")
    threshold = 70  # 7/10 scenarios
    print(f"\nACCEPTANCE: {'PASS ✓' if pct >= threshold else f'FAIL ✗ (need >={threshold}%)'}")
    return pct >= threshold


if __name__ == "__main__":
    ok = asyncio.run(main())
    sys.exit(0 if ok else 1)
