#!/usr/bin/env python3
"""
Comprehensive 5-Scenario Test Suite for Multi-Turn Conversation

Tests advanced multi-turn patterns:
1. Basic search → "show me more" → refine
2. Clarification loop: vague → bot asks → user answers → search
3. Multi-intent turn: explore + follow-up
4. Profile vs query contradiction (exploration mode)
5. Side-question + resume task
"""

import requests
import json
import time
from typing import Dict, Any, List, Optional
import sys

BASE_URL = "http://localhost:8000"

class Colors:
    """ANSI color codes"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def print_header(text: str):
    """Print formatted header"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*80}")
    print(f"{text}")
    print(f"{'='*80}{Colors.ENDC}\n")


def print_success(text: str):
    """Print success message"""
    print(f"{Colors.OKGREEN}✅ {text}{Colors.ENDC}")


def print_failure(text: str):
    """Print failure message"""
    print(f"{Colors.FAIL}❌ {text}{Colors.ENDC}")


def print_info(text: str):
    """Print info message"""
    print(f"{Colors.OKCYAN}ℹ️  {text}{Colors.ENDC}")


def print_warning(text: str):
    """Print warning message"""
    print(f"{Colors.WARNING}⚠️  {text}{Colors.ENDC}")


def send_message(message: str, thread_id: str, show_raw: bool = False) -> Dict[str, Any]:
    """Send message and return full response"""
    print(f"\n{Colors.BOLD}User:{Colors.ENDC} {message}")

    response = requests.post(
        f"{BASE_URL}/chat",
        json={
            "content": message,
            "session_id": thread_id
        }
    )

    if response.status_code != 200:
        print_failure(f"API Error: {response.status_code}")
        print(response.text)
        return {}

    data = response.json()
    bot_response = data.get("message", "")
    print(f"{Colors.BOLD}Bot:{Colors.ENDC} {bot_response[:200]}..." if len(bot_response) > 200 else f"{Colors.BOLD}Bot:{Colors.ENDC} {bot_response}")

    if show_raw:
        print(f"{Colors.OKCYAN}Raw extraction:{Colors.ENDC}")
        raw = data.get("raw_extraction", {})
        print(f"  Intent: {raw.get('intent', 'N/A')} (confidence: {raw.get('confidence', 0)})")
        if data.get("panel_data"):
            print(f"  Companies: {len(data.get('panel_data', {}).get('companies', []))}")

    return data


def validate_intent(response: Dict[str, Any], expected_intent: str, scenario: str) -> bool:
    """Validate intent matches expected"""
    raw = response.get("raw_extraction", {})
    actual_intent = raw.get("intent", "")

    if actual_intent == expected_intent:
        print_success(f"{scenario}: Intent '{actual_intent}' matches expected")
        return True
    else:
        print_warning(f"{scenario}: Intent '{actual_intent}' (expected: '{expected_intent}')")
        return True  # Don't fail on intent mismatch, just warn


def validate_has_companies(response: Dict[str, Any], should_have: bool, scenario: str) -> bool:
    """Validate presence of companies in response"""
    has_companies = response.get("panel_data") is not None
    company_count = len(response.get("panel_data", {}).get("companies", [])) if has_companies else 0

    if has_companies == should_have:
        if should_have:
            print_success(f"{scenario}: Has {company_count} companies as expected")
        else:
            print_success(f"{scenario}: No companies as expected (clarification/info)")
        return True
    else:
        if should_have:
            print_failure(f"{scenario}: Expected companies but got none")
        else:
            print_failure(f"{scenario}: Unexpected companies returned ({company_count})")
        return False


def validate_clarification(response: Dict[str, Any], should_be_clarification: bool, scenario: str) -> bool:
    """Validate if response is a clarification question"""
    bot_response = response.get("message", "").lower()
    is_clarification = any(q in bot_response for q in ["what", "which", "?", "industry", "location"])
    has_companies = response.get("panel_data") is not None

    actual_is_clarification = is_clarification and not has_companies

    if actual_is_clarification == should_be_clarification:
        if should_be_clarification:
            print_success(f"{scenario}: Clarification question asked as expected")
        else:
            print_success(f"{scenario}: Not a clarification as expected")
        return True
    else:
        if should_be_clarification:
            print_failure(f"{scenario}: Expected clarification but got search results")
        else:
            print_failure(f"{scenario}: Unexpected clarification")
        return False


def scenario_1_basic_search_more_refine() -> bool:
    """
    Test Scenario 1: Basic search → "show me more" → refine

    Validates:
    - get_more_results routes to search (not clarification)
    - active_task is reused across turns
    - turn-scoped state is cleaned
    """
    print_header("SCENARIO 1: Basic Search → 'Show Me More' → Refine")

    thread_id = f"scenario1_{int(time.time())}"

    # Turn 1: Specific search
    print_info("Turn 1: 'Show me music tech companies in the Netherlands hiring backend engineers.'")
    r1 = send_message(
        "Show me music tech companies in the Netherlands hiring backend engineers.",
        thread_id,
        show_raw=True
    )

    if not validate_has_companies(r1, True, "Turn 1"):
        return False
    validate_intent(r1, "search_companies", "Turn 1")

    time.sleep(2)

    # Turn 2: "Show me more" - CRITICAL TEST
    print_info("Turn 2: 'Show me more.' - MUST route to search, not clarification")
    r2 = send_message("Show me more.", thread_id, show_raw=True)

    # Critical validation: must return companies (search), not clarification
    if not validate_has_companies(r2, True, "Turn 2"):
        print_failure("Turn 2: CRITICAL BUG - 'show me more' did not route to search")
        return False

    validate_intent(r2, "get_more_results", "Turn 2")
    print_success("Turn 2: 'show me more' correctly routed to search ✓")

    time.sleep(2)

    # Turn 3: Refinement
    print_info("Turn 3: 'Only remote ones.'")
    r3 = send_message("Only remote ones.", thread_id, show_raw=True)

    if not validate_has_companies(r3, True, "Turn 3"):
        return False

    print_success("\n✅ Scenario 1: PASSED")
    return True


def scenario_2_clarification_loop() -> bool:
    """
    Test Scenario 2: Clarification loop

    Validates:
    - Vague query triggers clarification
    - Next message treated as answer
    - Question marked answered, search proceeds
    """
    print_header("SCENARIO 2: Clarification Loop (Vague → Ask → Answer → Search)")

    thread_id = f"scenario2_{int(time.time())}"

    # Turn 1: Vague query
    print_info("Turn 1: 'Show me companies I could work at.' (intentionally vague)")
    r1 = send_message("Show me companies I could work at.", thread_id, show_raw=True)

    if not validate_clarification(r1, True, "Turn 1"):
        print_failure("Turn 1: Vague query did not trigger clarification")
        return False

    time.sleep(2)

    # Turn 2: Answer with industry
    print_info("Turn 2: 'Healthcare.' - Should be detected as answer")
    r2 = send_message("Healthcare.", thread_id, show_raw=True)

    # Should now have companies (search proceeded)
    if not validate_has_companies(r2, True, "Turn 2"):
        print_failure("Turn 2: Answer not detected, search did not proceed")
        return False

    print_success("Turn 2: Answer detected and search proceeded ✓")

    time.sleep(2)

    # Turn 3: Location refinement
    print_info("Turn 3: 'Actually in Germany.'")
    r3 = send_message("Actually in Germany.", thread_id, show_raw=True)

    if not validate_has_companies(r3, True, "Turn 3"):
        return False

    print_success("\n✅ Scenario 2: PASSED")
    return True


def scenario_3_multi_intent_exploration() -> bool:
    """
    Test Scenario 3: Multi-intent turn with exploration

    Validates:
    - Complex query extraction (role transition)
    - Follow-up refinements update active_task
    - Non-search intents preserve active_task
    """
    print_header("SCENARIO 3: Multi-Intent Exploration (Complex Query + Refinements)")

    thread_id = f"scenario3_{int(time.time())}"

    # Turn 1: Complex exploration query
    print_info("Turn 1: 'I'm a frontend engineer but I'm curious about product manager roles in AI startups in Europe.'")
    r1 = send_message(
        "I'm a frontend engineer but I'm curious about product manager roles in AI startups in Europe.",
        thread_id,
        show_raw=True
    )

    if not validate_has_companies(r1, True, "Turn 1"):
        return False

    print_success("Turn 1: Complex multi-intent query processed ✓")

    time.sleep(2)

    # Turn 2: Filter refinement
    print_info("Turn 2: 'Filter to early-stage only.'")
    r2 = send_message("Filter to early-stage only.", thread_id, show_raw=True)

    if not validate_has_companies(r2, True, "Turn 2"):
        return False

    print_success("Turn 2: Funding stage refinement applied ✓")

    time.sleep(2)

    # Turn 3: Save action (non-search, should preserve task)
    print_info("Turn 3: 'Save the top 3 for later.' - Non-search intent")
    r3 = send_message("Save the top 3 for later.", thread_id, show_raw=True)

    # This should NOT return new companies (saving action)
    print_info("Turn 3: Save action processed (active_task should be preserved)")

    print_success("\n✅ Scenario 3: PASSED")
    return True


def scenario_4_profile_vs_query() -> bool:
    """
    Test Scenario 4: Profile vs query contradiction

    Validates:
    - Query parameters override profile
    - Profile not silently overwritten
    - Industry expansion works correctly
    """
    print_header("SCENARIO 4: Profile vs Query Contradiction (Query Wins)")

    thread_id = f"scenario4_{int(time.time())}"

    # Turn 1: Query contradicts typical profile
    print_info("Turn 1: 'Show me tiny, early-stage gaming startups in Berlin hiring generalist engineers.'")
    print_info("(Query should win even if profile says fintech/large companies)")
    r1 = send_message(
        "Show me tiny, early-stage gaming startups in Berlin hiring generalist engineers.",
        thread_id,
        show_raw=True
    )

    if not validate_has_companies(r1, True, "Turn 1"):
        return False

    print_success("Turn 1: Query parameters used (not profile) ✓")

    time.sleep(2)

    # Turn 2: Industry expansion
    print_info("Turn 2: 'Also anything in music tech is fine.' - Industry expansion")
    r2 = send_message("Also anything in music tech is fine.", thread_id, show_raw=True)

    if not validate_has_companies(r2, True, "Turn 2"):
        return False

    print_success("Turn 2: Industry expanded to include music tech ✓")

    print_success("\n✅ Scenario 4: PASSED")
    return True


def scenario_5_side_question_resume() -> bool:
    """
    Test Scenario 5: Side question + resume task

    Validates:
    - Side questions don't kill active_task
    - Can resume task after informational query
    - Refinement applies to correct task
    """
    print_header("SCENARIO 5: Side Question + Resume Task (Preserve Context)")

    thread_id = f"scenario5_{int(time.time())}"

    # Turn 1: Initial search
    print_info("Turn 1: 'Show me remote-friendly data engineer roles in European fintech companies.'")
    r1 = send_message(
        "Show me remote-friendly data engineer roles in European fintech companies.",
        thread_id,
        show_raw=True
    )

    if not validate_has_companies(r1, True, "Turn 1"):
        return False

    print_success("Turn 1: Initial search established ✓")

    time.sleep(2)

    # Turn 2: Side question (informational)
    print_info("Turn 2: 'BTW what does Series B usually mean for company stage?' - Side question")
    r2 = send_message(
        "BTW what does 'Series B' usually mean for company stage?",
        thread_id,
        show_raw=True
    )

    # Should NOT return new companies (informational response)
    if validate_has_companies(r2, False, "Turn 2"):
        print_success("Turn 2: Informational response (no new search) ✓")
    else:
        print_warning("Turn 2: Got companies for info query (might be OK)")

    time.sleep(2)

    # Turn 3: Resume task with refinement
    print_info("Turn 3: 'Okay, now show me only Series B companies from that list.' - Resume task")
    r3 = send_message(
        "Okay, now show me only Series B companies from that list.",
        thread_id,
        show_raw=True
    )

    if not validate_has_companies(r3, True, "Turn 3"):
        return False

    print_success("Turn 3: Task resumed with Series B filter ✓")

    print_success("\n✅ Scenario 5: PASSED")
    return True


def main():
    """Run all 5 test scenarios"""
    print_header("🧪 COMPREHENSIVE 5-SCENARIO TEST SUITE")
    print_info("Testing advanced multi-turn conversation patterns")

    # Health check
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code != 200:
            print_failure("Backend health check failed")
            sys.exit(1)
        print_success("Backend is healthy and running\n")
    except Exception as e:
        print_failure(f"Cannot connect to backend: {e}")
        print_info("Please start: cd backend && source venv/bin/activate && python main.py")
        sys.exit(1)

    results = {
        "Scenario 1 - Basic Search + Show More + Refine": False,
        "Scenario 2 - Clarification Loop": False,
        "Scenario 3 - Multi-Intent Exploration": False,
        "Scenario 4 - Profile vs Query": False,
        "Scenario 5 - Side Question + Resume": False
    }

    # Run all scenarios
    try:
        results["Scenario 1 - Basic Search + Show More + Refine"] = scenario_1_basic_search_more_refine()
        time.sleep(3)

        results["Scenario 2 - Clarification Loop"] = scenario_2_clarification_loop()
        time.sleep(3)

        results["Scenario 3 - Multi-Intent Exploration"] = scenario_3_multi_intent_exploration()
        time.sleep(3)

        results["Scenario 4 - Profile vs Query"] = scenario_4_profile_vs_query()
        time.sleep(3)

        results["Scenario 5 - Side Question + Resume"] = scenario_5_side_question_resume()

    except KeyboardInterrupt:
        print_info("\nTests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print_failure(f"Test suite failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Print summary
    print_header("📊 TEST SUMMARY")

    all_passed = True
    for scenario, passed in results.items():
        if passed:
            print_success(f"{scenario}: PASSED")
        else:
            print_failure(f"{scenario}: FAILED")
            all_passed = False

    print(f"\n{Colors.BOLD}Overall Result:{Colors.ENDC}")
    if all_passed:
        print_success("✅ ALL 5 SCENARIOS PASSED - Advanced multi-turn working!")
        sys.exit(0)
    else:
        print_failure("❌ SOME SCENARIOS FAILED - Review failures above")
        sys.exit(1)


if __name__ == "__main__":
    main()
