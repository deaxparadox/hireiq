#!/bin/bash

echo "=== VERIFYING BUG #2: company_type in Multi-Turn ==="
TIMESTAMP=$(date +%s)
SESSION_ID="verify_company_type_${TIMESTAMP}"

# Initialize
curl -s -X POST "http://localhost:8000/chat/initialize" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "'$SESSION_ID'"}' > /dev/null

echo "Turn 1: Show me fintech companies in Amsterdam"
curl -s -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "'$SESSION_ID'", "content": "Show me fintech companies in Amsterdam"}' \
  > /tmp/turn1_verify.json

sleep 3

echo "Turn 2: Only startups"
curl -s -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "'$SESSION_ID'", "content": "Only startups"}' \
  > /tmp/turn2_verify.json

echo ""
echo "Turn 2 Results:"
cat /tmp/turn2_verify.json | jq '{
  industry: .extracted_fields.target_industry,
  location: .extracted_fields.location,
  target_company_type: .extracted_fields.target_company_type,
  company_type: .extracted_fields.company_type,
  has_panel_data: (.panel_data != null),
  companies_count: (.panel_data.companies | length // 0)
}'
