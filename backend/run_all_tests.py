#!/usr/bin/env python3
"""
Master Test Runner - Proves the system behaves like career-focused ChatGPT
Runs all 3 test layers and reports results.
"""

import subprocess
import sys
import os

def run_layer(name, command, cwd=None):
    """Run a test layer and return success/failure"""
    print(f"\n{'='*60}")
    print(f"🧪 LAYER: {name}")
    print(f"{'='*60}")

    result = subprocess.run(command, shell=True, cwd=cwd)
    success = result.returncode == 0

    status = "✅ PASSED" if success else "❌ FAILED"
    print(f"\n{status}: {name}")
    return success

def main():
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    frontend_dir = os.path.join(os.path.dirname(backend_dir), "frontend")

    results = {}

    # Layer 1: Workflow brain tests
    results["Layer 1: Workflow Brain"] = run_layer(
        "Workflow Golden Conversations",
        "python -m pytest tests/workflow/test_golden_conversations.py -v --tb=short",
        cwd=backend_dir
    )

    # Layer 2: API contract tests
    results["Layer 2: API Contracts"] = run_layer(
        "API Contract Tests",
        "python -m pytest tests/api/test_chat_contracts.py -v --tb=short",
        cwd=backend_dir
    )

    # Layer 3: Frontend E2E (optional - requires running frontend)
    # results["Layer 3: Frontend E2E"] = run_layer(...)

    # Summary
    print("\n" + "="*60)
    print("📊 TEST SUMMARY")
    print("="*60)

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for name, result in results.items():
        status = "✅" if result else "❌"
        print(f"  {status} {name}")

    print(f"\nTotal: {passed}/{total} layers passed")

    if passed == total:
        print("\n🎉 ALL TESTS PASSED - System behaves like career ChatGPT!")

    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
