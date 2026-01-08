# backend/tests/invariants/__init__.py
"""
LangGraph Correctness Invariants Test Suite.

This module tests structural correctness invariants for the LangGraph workflow:

1. State & Schema (S1-S5): JSON serialization, schema versioning, field ownership
2. SearchContext & Anchors (SC1-SC6): SSOT enforcement, anchor persistence
3. Turn Classification (TC1-TC4): Authority, propagation, context preservation
4. Checkpointer (CP1-CP5): Round-trip, isolation, time-travel determinism
5. Query Rewrite (QR1-QR4): Integration with extraction and normalization

Run with:
    cd backend && source venv/bin/activate
    pytest tests/invariants/ -v

Run specific category:
    pytest tests/invariants/test_state_invariants.py -v
    pytest tests/invariants/test_checkpoint_invariants.py -v
"""
