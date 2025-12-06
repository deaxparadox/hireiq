#!/bin/bash

echo "=== Testing Profile Location Fallback Bug ==="
echo ""
echo "This test reproduces the scenario where:"
echo "1. User has profile with target_location='Amsterdam, Netherlands'"
echo "2. User sends query: 'Show me semiconductor companies' (industry specified, location NOT specified)"
echo "3. Expected: Should use Amsterdam from profile"
echo "4. Actual: NameError because user_profile not defined"
echo ""

TIMESTAMP=$(date +%s)
SESSION_ID="test_location_bug_${TIMESTAMP}"

# Initialize session
echo "Initializing session..."
curl -s -X POST "http://localhost:8000/chat/initialize" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "'$SESSION_ID'"}' > /tmp/init_location_test.json

echo "Session initialized"
echo ""

# Send query with industry but NO location
echo "Sending query: 'Show me semiconductor companies' (industry YES, location NO)"
curl -s -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "'$SESSION_ID'",
    "content": "Show me semiconductor companies"
  }' > /tmp/location_test_response.json

echo ""
echo "=== Response Analysis ==="
cat /tmp/location_test_response.json | jq '{
  extracted_industry: .extracted_fields.target_industry,
  extracted_location: .extracted_fields.location,
  companies_count: (.panel_data.companies | length // 0),
  first_company_location: (.panel_data.companies[0].location // "N/A"),
  error: .error
}'

echo ""
echo "Full response saved to /tmp/location_test_response.json"
echo ""
echo "Expected: Companies in Amsterdam (from profile)"
echo "If you see USA companies or NameError, the bug is confirmed"
