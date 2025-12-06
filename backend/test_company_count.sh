#!/bin/bash

BASE_URL="http://localhost:8000"
SESSION_ID="test-companies-$(date +%s)"

echo "======================================================================"
echo "🧪 TESTING COMPANY COUNT (NO JOB VERIFICATION)"
echo "======================================================================"
echo "Session ID: $SESSION_ID"
echo ""

# Initialize session
echo "📝 Initializing session..."
curl -s -X POST "$BASE_URL/chat/initialize" \
  -H "Content-Type: application/json" \
  -d "{\"session_id\": \"$SESSION_ID\"}" | jq -r '.message'
echo ""

# Test search
echo "======================================================================"
echo "🔍 Searching for: 'software engineering roles in fintech'"
echo "======================================================================"
RESPONSE=$(curl -s -X POST "$BASE_URL/chat" \
  -H "Content-Type: application/json" \
  -d "{
    \"session_id\": \"$SESSION_ID\",
    \"content\": \"software engineering roles in fintech\"
  }")

echo ""
echo "📊 RESULTS:"
echo "----------------------------------------------------------------------"
COMPANY_COUNT=$(echo "$RESPONSE" | jq -r '.panel_data.companies | length')
echo "✅ Total companies returned: $COMPANY_COUNT"
echo ""

echo "📋 Company names:"
echo "$RESPONSE" | jq -r '.panel_data.companies[].name' | nl
echo ""

echo "🎯 Intent: $(echo "$RESPONSE" | jq -r '.extraction_metadata.intent')"
echo "🔍 Search performed: $(echo "$RESPONSE" | jq -r '.extraction_metadata.search_performed // "unknown"')"
echo ""
echo "======================================================================"
