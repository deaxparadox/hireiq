#!/bin/bash

echo "=== VERIFYING BUG FIXES ==="
TIMESTAMP=$(date +%s)
SESSION_ID="verify_fix_${TIMESTAMP}"

# Initialize session
curl -s -X POST "http://localhost:8000/chat/initialize" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "'$SESSION_ID'"}' > /dev/null

echo "Testing search after Bug #1 fix..."
curl -s -X POST "http://localhost:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{"session_id": "'$SESSION_ID'", "content": "Show me fintech companies in Amsterdam"}' \
  > /tmp/verify_search.json

echo ""
echo "Results:"
cat /tmp/verify_search.json | jq '{
  has_panel_data: (.panel_data != null),
  companies_count: (.panel_data.companies | length // 0),
  industry: .extracted_fields.target_industry,
  company_type: .extracted_fields.company_type,
  message_preview: .message[0:100]
}'
