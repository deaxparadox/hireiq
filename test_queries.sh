#!/bin/bash

# Initialize session
echo "Initializing session..."
SESSION_ID=$(curl -s -X POST http://localhost:8000/chat/initialize \
  -H 'Content-Type: application/json' \
  -d '{"session_id": null}' | jq -r '.session_id')

echo "Session ID: $SESSION_ID"
echo ""

# Query 1: Fintech Amsterdam
echo "========================================="
echo "QUERY 1: Fintech companies in Amsterdam"
echo "========================================="
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d "{\"session_id\": \"$SESSION_ID\", \"content\": \"I am a Python backend developer looking for fintech companies in Amsterdam that sponsor visas\"}" \
  > /tmp/response1.json

echo "Response:"
cat /tmp/response1.json | jq -r '.response' | head -30
echo ""
echo "Companies found:"
cat /tmp/response1.json | jq '.panel_data.companies | length'
echo ""
echo "First 3 companies:"
cat /tmp/response1.json | jq -r '.panel_data.companies[0:3] | map(.name + " - " + (.location // "N/A")) | .[]'
echo ""

# Query 2: Startups only
echo "========================================="
echo "QUERY 2: Only startups with €70k+"
echo "========================================="
sleep 2
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d "{\"session_id\": \"$SESSION_ID\", \"content\": \"Only startups, and I need at least 70k euros\"}" \
  > /tmp/response2.json

echo "Response:"
cat /tmp/response2.json | jq -r '.response' | head -30
echo ""
echo "Companies found:"
cat /tmp/response2.json | jq '.panel_data.companies | length'
echo ""
echo "First 3 companies:"
cat /tmp/response2.json | jq -r '.panel_data.companies[0:3] | map(.name + " - " + (.location // "N/A") + " - " + (.company_type // "N/A")) | .[]'
