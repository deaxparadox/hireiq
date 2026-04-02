#!/usr/bin/env python3
"""
Active testing script for deprecation tracking.

This script exercises key multi-turn scenarios to quickly identify
all legacy state access patterns before migration.

Run with: python scripts/test_deprecation_scenarios.py

Scenarios covered:
1. New search → refinement → continuation
2. Sparse fields (remote, visa sponsorship)
3. Clarification triggers
4. Anchor changes (industry switch)
5. Reference resolution ("the second one")
"""
import asyncio
import sys
import os
import json
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import Dict, Any, List
import logging

# Configure logging to see deprecation warnings
logging.basicConfig(
    level=logging.WARNING,
    format='%(name)s - %(levelname)s - %(message)s'
)

# Capture deprecation warnings
deprecation_logger = logging.getLogger("deprecated.state_access")
deprecation_logger.setLevel(logging.WARNING)


class DeprecationTestRunner:
    """Run test scenarios and collect deprecation warnings."""

    def __init__(self):
        self.thread_id = f"deprecation-test-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        self.results: List[Dict[str, Any]] = []

    async def run_workflow(self, message: str, scenario_name: str) -> Dict[str, Any]:
        """Run a single message through the workflow."""
        from graph.workflow.graph import get_enhanced_workflow
        from graph.state import ConversationState

        print(f"\n{'='*60}")
        print(f"SCENARIO: {scenario_name}")
        print(f"MESSAGE: {message}")
        print(f"{'='*60}")

        try:
            workflow = await get_enhanced_workflow()

            # Build initial state
            initial_state: ConversationState = {
                "messages": [],
                "current_message": message,
                "thread_id": self.thread_id,
                "turn_count": len(self.results) + 1,
                "profile": {},
                "conversation_context": {},
                "active_context": {},
                "extracted_fields": {},
                "normalized_fields": {},
                "response": "",
            }

            # Run workflow
            config = {"configurable": {"thread_id": self.thread_id}}
            result = await workflow.ainvoke(initial_state, config)

            response = result.get("response", "No response")
            print(f"\nRESPONSE: {response[:200]}...")

            self.results.append({
                "scenario": scenario_name,
                "message": message,
                "success": True,
                "response_length": len(response)
            })

            return result

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; workflow debug is best-effort and should surface expected dependency/shape errors.
            print(f"\nERROR: {str(e)}")
            self.results.append({
                "scenario": scenario_name,
                "message": message,
                "success": False,
                "error": str(e)
            })
            return {}

    async def run_all_scenarios(self):
        """Run all test scenarios."""
        print("\n" + "="*70)
        print("DEPRECATION TRACKING - ACTIVE TEST SCENARIOS")
        print("="*70)

        # Scenario 1: New search
        await self.run_workflow(
            "Show me AI companies in San Francisco",
            "1. New Search"
        )

        # Scenario 2: Refinement (preserve context)
        await self.run_workflow(
            "Only startups please",
            "2. Refinement"
        )

        # Scenario 3: Continuation
        await self.run_workflow(
            "Show me more options",
            "3. Continuation"
        )

        # Scenario 4: Sparse field - remote
        await self.run_workflow(
            "Which ones are remote friendly?",
            "4. Sparse Field - Remote"
        )

        # Scenario 5: Sparse field - visa
        await self.run_workflow(
            "Do any offer visa sponsorship?",
            "5. Sparse Field - Visa"
        )

        # Scenario 6: Industry switch (anchor change)
        await self.run_workflow(
            "Actually, switch to healthcare companies instead",
            "6. Industry Switch"
        )

        # Scenario 7: Location change
        await self.run_workflow(
            "Show me companies in London",
            "7. Location Change"
        )

        # Scenario 8: Vague query (should trigger clarification)
        await self.run_workflow(
            "Find me good companies",
            "8. Vague Query (Clarification)"
        )

        # Scenario 9: Reference resolution
        await self.run_workflow(
            "Tell me more about the second one",
            "9. Reference Resolution"
        )

        # Scenario 10: Multi-field refinement
        await self.run_workflow(
            "Senior roles in fintech startups in Berlin",
            "10. Multi-Field New Search"
        )

    def print_summary(self):
        """Print test summary and deprecation report."""
        print("\n" + "="*70)
        print("TEST SUMMARY")
        print("="*70)

        passed = sum(1 for r in self.results if r["success"])
        failed = len(self.results) - passed

        print(f"\nTotal scenarios: {len(self.results)}")
        print(f"Passed: {passed}")
        print(f"Failed: {failed}")

        if failed > 0:
            print("\nFailed scenarios:")
            for r in self.results:
                if not r["success"]:
                    print(f"  - {r['scenario']}: {r.get('error', 'Unknown error')}")

        # Get deprecation report
        print("\n" + "="*70)
        print("DEPRECATION REPORT")
        print("="*70)

        try:
            from core.search_context import get_deprecation_report
            report = get_deprecation_report()

            print(f"\nStarted at: {report['started_at']}")
            print(f"Total deprecated accesses: {report['total_accesses']}")
            print(f"Unique locations: {report['unique_locations']}")

            if report['files_needing_migration']:
                print(f"\nFiles needing migration ({len(report['files_needing_migration'])}):")
                for f in report['files_needing_migration']:
                    print(f"  - {f}")

            if report['by_location']:
                print(f"\nAccess breakdown:")
                for loc, count in sorted(report['by_location'].items(), key=lambda x: -x[1]):
                    # Shorten the path for readability
                    short_loc = loc.split('career-advisor-bot/')[-1] if 'career-advisor-bot' in loc else loc
                    print(f"  {count:3d}x {short_loc}")
            else:
                print("\n✅ No deprecated state access detected!")
                print("   All code is using the new SearchContext API.")

        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; deprecation report is best-effort in a debug script.
            print(f"\nError getting deprecation report: {e}")

        print("\n" + "="*70)


async def main():
    """Main entry point."""
    runner = DeprecationTestRunner()

    try:
        await runner.run_all_scenarios()
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user.")
    finally:
        runner.print_summary()


if __name__ == "__main__":
    asyncio.run(main())
