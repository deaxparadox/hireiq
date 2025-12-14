"""
Invariant Tests

These tests enforce architectural invariants that must ALWAYS hold:
- State JSON safety (no Enums, all keys strings)
- State schema contracts (all fields declared)
- Routing helper signatures (explicit state parameter)

Run these tests before any refactoring to catch violations early.
"""
