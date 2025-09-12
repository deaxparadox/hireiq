#!/usr/bin/env python3
"""Debug dimension detection"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from graph.nodes.extraction import map_to_10_dimensions

# Test a simple query that should trigger compensation
message = "jobs with high salary"
extracted_fields = {}
intent = "search_companies"

print(f"Testing: '{message}'")
print("=" * 50)

result = map_to_10_dimensions(extracted_fields, message, intent)

print("Raw result:")
for dim_name, dim_data in result.items():
    print(f"  {dim_name}: {dim_data}")

print("\nDetected dimensions:")
detected_count = 0
for dim_name, dim_data in result.items():
    # Check if score > 0.2 (the actual detection criteria)
    if dim_data.get('score', 0.0) > 0.2:
        detected_count += 1
        print(f"  ✅ {dim_name}: score={dim_data.get('score', 0):.3f}, confidence={dim_data.get('confidence', 0):.3f}")
        print(f"      patterns: {dim_data.get('matches', [])}")
        print(f"      triggers: {dim_data.get('field_triggers', [])}")

if detected_count == 0:
    print("  ❌ No dimensions detected!")

print(f"\nTotal detected: {detected_count}")