#!/bin/bash

# Comprehensive Chatbot Audit Test Suite
TIMESTAMP=$(date +%s)

echo "=== CHATBOT AUDIT - REMAINING TESTS ==="
echo "Timestamp: $(date)"
echo ""

# TEST 4: Context Reset on New Search
echo "### TEST 4: Context Reset on New Search ###"
SESSION_ID="audit_reset_${TIMESTAMP}"
curl -s -X POST "http://localhost:8000/chat/initialize" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'"}' > /dev/null

echo "Turn 1: Show me fintech companies in Amsterdam"
curl -s -X POST "http://localhost:8000/chat" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'", "content": "Show me fintech companies in Amsterdam"}' > /tmp/reset1.json
sleep 3

echo "Turn 2: Show me healthcare companies in Berlin"
curl -s -X POST "http://localhost:8000/chat" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'", "content": "Show me healthcare companies in Berlin"}' > /tmp/reset2.json
sleep 3

echo "Result:"
cat /tmp/reset2.json | jq '{industry: .extracted_fields.target_industry, location: .extracted_fields.location}'
echo ""

# TEST 5: Edge Case - Empty Query
echo "### TEST 5: Edge Case - Empty Query ###"
SESSION_ID="audit_empty_${TIMESTAMP}"
curl -s -X POST "http://localhost:8000/chat/initialize" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'"}' > /dev/null
curl -s -X POST "http://localhost:8000/chat" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'", "content": "Show me companies"}' > /tmp/empty.json
sleep 3
echo "Result:"
cat /tmp/empty.json | jq '{message_preview: .message[0:100], has_panel: (.panel_data != null)}'
echo ""

# TEST 6: Edge Case - No Results
echo "### TEST 6: Edge Case - No Results ###"
SESSION_ID="audit_noresults_${TIMESTAMP}"
curl -s -X POST "http://localhost:8000/chat/initialize" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'"}' > /dev/null
curl -s -X POST "http://localhost:8000/chat" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'", "content": "Show me quantum computing companies in Groningen"}' > /tmp/noresults.json
sleep 3
echo "Result:"
cat /tmp/noresults.json | jq '{message_preview: .message[0:150], companies_count: (.panel_data.companies | length // 0)}'
echo ""

# TEST 7: Edge Case - Long Input
echo "### TEST 7: Edge Case - Long Input ###"
SESSION_ID="audit_long_${TIMESTAMP}"
curl -s -X POST "http://localhost:8000/chat/initialize" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'"}' > /dev/null
curl -s -X POST "http://localhost:8000/chat" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'", "content": "I am a senior Python developer with 10 years experience in fintech looking for companies in Amsterdam that sponsor visas and have good work life balance and offer remote work options"}' > /tmp/long.json
sleep 3
echo "Result:"
cat /tmp/long.json | jq '{
  industry: .extracted_fields.target_industry,
  location: .extracted_fields.location,
  remote: .extracted_fields.remote_friendly,
  visa: .extracted_fields.visa_sponsorship
}'
echo ""

# TEST 8: Error Handling - Invalid Session
echo "### TEST 8: Error Handling - Invalid Session ###"
curl -s -X POST "http://localhost:8000/chat" -H "Content-Type: application/json" -d '{"session_id": "", "content": "test"}' > /tmp/error1.json
echo "Result:"
cat /tmp/error1.json | jq '{error: .detail}'
echo ""

# TEST 9: Error Handling - Empty Message
echo "### TEST 9: Error Handling - Empty Message ###"
SESSION_ID="audit_error_${TIMESTAMP}"
curl -s -X POST "http://localhost:8000/chat/initialize" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'"}' > /dev/null
curl -s -X POST "http://localhost:8000/chat" -H "Content-Type: application/json" -d '{"session_id": "'$SESSION_ID'", "content": ""}' > /tmp/error2.json
echo "Result:"
cat /tmp/error2.json | jq '{error: .detail, message: .message}'
echo ""

echo "=== AUDIT TESTS COMPLETE ==="
