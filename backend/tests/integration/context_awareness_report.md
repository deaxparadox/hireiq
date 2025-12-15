# Context Awareness Test Report

## Executive Summary
- **Pass Rate**: 0.0% (0/18 tests)
- **Critical Issues**: 3
- **System Status**: NOT CONTEXT AWARE
- **Generated**: 2025-12-15T00:28:55.112134

## Test Categories

### Context Preservation
- **Pass Rate**: 0.0% (0/5)
- **Tests**: [1, 2, 3, 4, 5]

### Context Isolation
- **Pass Rate**: 0.0% (0/4)
- **Tests**: [6, 7, 8, 9]

### Smart Preservation
- **Pass Rate**: 0.0% (0/4)
- **Tests**: [10, 11, 12, 13]

### Conversation Coherence
- **Pass Rate**: 0.0% (0/4)
- **Tests**: [14, 15, 16, 17]

### Intent Detection
- **Pass Rate**: 0.0% (0/1)
- **Tests**: [18]

## Critical Failures

### Test 6: different_searches_isolated ❌
**Severity**: CRITICAL
**Failure**: Industry mismatch: expected 'ai', got 'none'; Too few companies: got 0, expected >= 1; Industry mismatch: expected 'fintech', got 'none'; Too few companies: got 0, expected >= 1

### Test 10: industry_switch_preserves_location_size ❌
**Severity**: CRITICAL
**Failure**: Industry mismatch: expected 'ai', got 'none'; Location mismatch: expected 'netherlands', got 'none'; Company type mismatch: expected 'mid', got 'none'; Industry mismatch: expected 'bess', got 'none'; Location mismatch: expected 'netherlands', got 'none'; Company type mismatch: expected 'mid', got 'none'

### Test 11: location_addition_preserves_industry ❌
**Severity**: CRITICAL
**Failure**: Industry mismatch: expected 'bess', got 'none'; Industry mismatch: expected 'bess', got 'none'; Location mismatch: expected 'netherlands', got 'none'

## Recommendations

Priority 1: Fix Refinement detection failed - classified as new search (affects tests ['industry_switch_preserves_location_size'])
