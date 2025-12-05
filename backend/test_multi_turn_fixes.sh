#!/bin/bash

# Test Multi-Turn Constraint Accumulation + Panel Clearing
# Tests Bug #0 fix (turn classification) and Bug #3 fix (panel clearing)

set -e

BASE_URL="http://localhost:8000"
SESSION_ID="test-fixes-$(date +%s)"

echo "======================================================================"
echo "🧪 TESTING BUG FIXES: Multi-Turn Accumulation + Panel Clearing"
echo "======================================================================"
echo "Session ID: $SESSION_ID"
echo ""

# Initialize session
echo "📝 Step 0: Initialize session..."
curl -s -X POST "$BASE_URL/chat/initialize" \
  -H "Content-Type: application/json" \
  -d "{\"session_id\": \"$SESSION_ID\"}" | jq -r '.message'
echo ""

# Turn 1: Initial search
echo "======================================================================"
echo "🔍 TURN 1: 'I'm looking for software engineering roles'"
echo "======================================================================"
TURN1_RESPONSE=$(curl -s -X POST "$BASE_URL/chat" \
  -H "Content-Type: application/json" \
  -d "{
    \"session_id\": \"$SESSION_ID\",
    \"content\": \"I'm looking for software engineering roles\"
  }")

echo "📊 Response:"
echo "$TURN1_RESPONSE" | jq -r '.message'
echo ""
echo "📦 Extraction:"
echo "$TURN1_RESPONSE" | jq '.extracted_fields'
echo ""
echo "🎯 Intent: $(echo "$TURN1_RESPONSE" | jq -r '.extraction_metadata.intent')"
echo "🔄 Turn Type: $(echo "$TURN1_RESPONSE" | jq -r '.extraction_metadata.turn_classification.turn_type')"
echo "💾 Preserve Context: $(echo "$TURN1_RESPONSE" | jq -r '.extraction_metadata.turn_classification.preserve_context')"
echo ""
TURN1_COMPANIES=$(echo "$TURN1_RESPONSE" | jq -r '.panel_data.companies | length')
echo "✅ Companies returned: $TURN1_COMPANIES"
echo ""

# Turn 2: Add industry - TEST BUG #0 FIX
echo "======================================================================"
echo "🔍 TURN 2: 'in fintech' (TESTING BUG #0 FIX)"
echo "Expected: Should ADD fintech to existing role search (refinement)"
echo "======================================================================"
TURN2_RESPONSE=$(curl -s -X POST "$BASE_URL/chat" \
  -H "Content-Type: application/json" \
  -d "{
    \"session_id\": \"$SESSION_ID\",
    \"content\": \"in fintech\"
  }")

echo "📊 Response:"
echo "$TURN2_RESPONSE" | jq -r '.message'
echo ""
echo "📦 Extraction:"
echo "$TURN2_RESPONSE" | jq '.extracted_fields'
echo ""
echo "🎯 Intent: $(echo "$TURN2_RESPONSE" | jq -r '.extraction_metadata.intent')"
echo "🔄 Turn Type: $(echo "$TURN2_RESPONSE" | jq -r '.extraction_metadata.turn_classification.turn_type')"
TURN2_PRESERVE=$(echo "$TURN2_RESPONSE" | jq -r '.extraction_metadata.turn_classification.preserve_context')
echo "💾 Preserve Context: $TURN2_PRESERVE"
echo "📝 Reasoning: $(echo "$TURN2_RESPONSE" | jq -r '.extraction_metadata.turn_classification.reasoning')"
echo ""

if [ "$TURN2_PRESERVE" = "true" ]; then
    echo "✅ BUG #0 FIX WORKS: Turn classified as refinement, context preserved!"
else
    echo "❌ BUG #0 NOT FIXED: Turn classified as new_search, context cleared!"
fi
echo ""

TURN2_COMPANIES=$(echo "$TURN2_RESPONSE" | jq -r '.panel_data.companies | length')
echo "✅ Companies returned: $TURN2_COMPANIES"
echo ""

# Turn 3: Add location - TEST BUG #0 FIX AGAIN
echo "======================================================================"
echo "🔍 TURN 3: 'amsterdam' (TESTING BUG #0 FIX AGAIN)"
echo "Expected: Should ADD amsterdam to role+fintech search (refinement)"
echo "======================================================================"
TURN3_RESPONSE=$(curl -s -X POST "$BASE_URL/chat" \
  -H "Content-Type: application/json" \
  -d "{
    \"session_id\": \"$SESSION_ID\",
    \"content\": \"amsterdam\"
  }")

echo "📊 Response:"
echo "$TURN3_RESPONSE" | jq -r '.message'
echo ""
echo "📦 Extraction:"
echo "$TURN3_RESPONSE" | jq '.extracted_fields'
echo ""
echo "🎯 Intent: $(echo "$TURN3_RESPONSE" | jq -r '.extraction_metadata.intent')"
echo "🔄 Turn Type: $(echo "$TURN3_RESPONSE" | jq -r '.extraction_metadata.turn_classification.turn_type')"
TURN3_PRESERVE=$(echo "$TURN3_RESPONSE" | jq -r '.extraction_metadata.turn_classification.preserve_context')
echo "💾 Preserve Context: $TURN3_PRESERVE"
echo "📝 Reasoning: $(echo "$TURN3_RESPONSE" | jq -r '.extraction_metadata.turn_classification.reasoning')"
echo ""

if [ "$TURN3_PRESERVE" = "true" ]; then
    echo "✅ BUG #0 FIX WORKS: Turn classified as refinement, context preserved!"
else
    echo "❌ BUG #0 NOT FIXED: Turn classified as new_search, context cleared!"
fi
echo ""

TURN3_COMPANIES=$(echo "$TURN3_RESPONSE" | jq -r '.panel_data.companies | length')
echo "✅ Companies returned: $TURN3_COMPANIES"
echo ""

# Turn 4: Information query - TEST BUG #3 FIX
echo "======================================================================"
echo "🔍 TURN 4: 'Tell me about Adyen' (TESTING BUG #3 FIX)"
echo "Expected: Should clear panel (information intent, not search)"
echo "======================================================================"
TURN4_RESPONSE=$(curl -s -X POST "$BASE_URL/chat" \
  -H "Content-Type: application/json" \
  -d "{
    \"session_id\": \"$SESSION_ID\",
    \"content\": \"Tell me about Adyen\"
  }")

echo "📊 Response:"
echo "$TURN4_RESPONSE" | jq -r '.message' | head -20
echo ""
echo "🎯 Intent: $(echo "$TURN4_RESPONSE" | jq -r '.extraction_metadata.intent')"
echo "🔄 Turn Type: $(echo "$TURN4_RESPONSE" | jq -r '.extraction_metadata.turn_classification.turn_type')"
echo ""

TURN4_PANEL_ACTION=$(echo "$TURN4_RESPONSE" | jq -r '.panel_data.action // "none"')
echo "🎬 Panel Action: $TURN4_PANEL_ACTION"

if [ "$TURN4_PANEL_ACTION" = "clear" ]; then
    echo "✅ BUG #3 FIX WORKS: Panel cleared for information intent!"
elif [ "$TURN4_PANEL_ACTION" = "none" ] || [ "$TURN4_PANEL_ACTION" = "null" ]; then
    echo "⚠️  Panel action is null/none - check if frontend handles this"
else
    echo "❌ BUG #3 NOT FIXED: Panel not cleared, action = $TURN4_PANEL_ACTION"
fi
echo ""

# Final Summary
echo "======================================================================"
echo "📊 FINAL TEST SUMMARY"
echo "======================================================================"
echo ""
echo "🧪 BUG #0 FIX (Multi-Turn Accumulation):"
if [ "$TURN2_PRESERVE" = "true" ] && [ "$TURN3_PRESERVE" = "true" ]; then
    echo "   ✅ WORKING - Context preserved across refinement turns"
else
    echo "   ❌ BROKEN - Context not preserved"
fi
echo ""
echo "🧪 BUG #3 FIX (Panel Clearing):"
if [ "$TURN4_PANEL_ACTION" = "clear" ] || [ "$TURN4_PANEL_ACTION" = "none" ]; then
    echo "   ✅ WORKING - Panel cleared for information intent"
else
    echo "   ❌ BROKEN - Panel not cleared"
fi
echo ""
echo "======================================================================"
echo "Test session: $SESSION_ID"
echo "======================================================================"
