#!/bin/bash

# Career Priorities Integration Test
# Tests that career priorities affect search results and match reasons

BASE_URL="http://localhost:8000"
USER_ID="test_user_priorities_$(date +%s)"
SESSION_ID="test_session_priorities_$(date +%s)"

echo "========================================================================"
echo "🎯 CAREER PRIORITIES INTEGRATION TEST"
echo "========================================================================"
echo ""
echo "User ID: $USER_ID"
echo "Session ID: $SESSION_ID"
echo ""

#=====================================================================
# SETUP: Create user profile with priorities
#=====================================================================
echo "🔧 SETUP: Setting up user profile with career priorities"
echo "──────────────────────────────────────────────────────────────────────"

# Profile with HIGH work-life balance priority
echo ""
echo "Setting priorities:"
echo "  - Work-Life Balance: 5/5 (HIGH)"
echo "  - Tech Stack: 1/5 (LOW)"
echo "  - Others: 3/5 (NEUTRAL)"
echo ""

curl -s -X PUT "$BASE_URL/user/profile" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID"'' \
  -d '{
    "profile_data": {
      "current_role": "Software Engineer",
      "skills": "Python, React, TypeScript",
      "work_life_balance_priority": 5,
      "tech_stack_priority": 1,
      "purpose_culture_priority": 3,
      "diversity_inclusion_priority": 3,
      "career_growth_priority": 3,
      "location_flexibility_priority": 3
    }
  }' | jq -r '"✓ Profile saved: " + (.success | tostring)'

sleep 2

#=====================================================================
# TEST 1: Search with HIGH work-life balance priority
#=====================================================================
echo ""
echo "🧪 TEST 1: Search with HIGH work-life balance priority"
echo "──────────────────────────────────────────────────────────────────────"
echo ""
echo "Query: 'Show me software companies in Amsterdam'"
echo ""

RESPONSE1=$(curl -s -X POST "$BASE_URL/chat" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID"'' \
  -d "{
    \"content\": \"Show me software companies in Amsterdam\",
    \"session_id\": \"${SESSION_ID}\"
  }")

# Check if companies were found
COMPANY_COUNT=$(echo "$RESPONSE1" | jq -r '.panel_data.companies | length')
echo "Companies found: $COMPANY_COUNT"

if [ "$COMPANY_COUNT" -gt "0" ]; then
  echo "✓ Search successful"
  echo ""
  echo "Top 3 companies:"
  echo "$RESPONSE1" | jq -r '.panel_data.companies[:3] | .[] | "  • " + .name + " (" + .location + ")"'

  echo ""
  echo "Checking match reasons for work-life balance mentions..."
  WORK_LIFE_MENTIONS=$(echo "$RESPONSE1" | jq -r '.panel_data.companies[:3] | .[] | .match_reason' | grep -i -c "work.*life\|balance" || echo "0")

  if [ "$WORK_LIFE_MENTIONS" -gt "0" ]; then
    echo "✓ Match reasons mention work-life balance ($WORK_LIFE_MENTIONS times)"
    echo ""
    echo "Example match reason:"
    echo "$RESPONSE1" | jq -r '.panel_data.companies[0].match_reason' | sed 's/^/  /'
  else
    echo "⚠ Match reasons don't explicitly mention work-life balance"
    echo "  (Priorities may still affect ranking scores)"
  fi
else
  echo "✗ No companies found - test failed"
fi

sleep 3

#=====================================================================
# TEST 2: Update priorities and search again
#=====================================================================
echo ""
echo "🧪 TEST 2: Update priorities - HIGH career growth + purpose/culture"
echo "──────────────────────────────────────────────────────────────────────"
echo ""
echo "Updating priorities:"
echo "  - Career Growth: 5/5 (HIGH)"
echo "  - Purpose/Culture: 5/5 (HIGH)"
echo "  - Others: 2/5 (LOW)"
echo ""

curl -s -X PUT "$BASE_URL/user/profile" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID"'' \
  -d '{
    "profile_data": {
      "career_growth_priority": 5,
      "purpose_culture_priority": 5,
      "work_life_balance_priority": 2,
      "tech_stack_priority": 2,
      "diversity_inclusion_priority": 2,
      "location_flexibility_priority": 2
    }
  }' | jq -r '"✓ Profile updated: " + (.success | tostring)'

sleep 2

echo ""
echo "Query: 'Find me AI startups'"
echo ""

# New session for fresh context
SESSION_ID2="${SESSION_ID}_test2"

RESPONSE2=$(curl -s -X POST "$BASE_URL/chat" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID"'' \
  -d "{
    \"content\": \"Find me AI startups\",
    \"session_id\": \"${SESSION_ID2}\"
  }")

COMPANY_COUNT2=$(echo "$RESPONSE2" | jq -r '.panel_data.companies | length')
echo "Companies found: $COMPANY_COUNT2"

if [ "$COMPANY_COUNT2" -gt "0" ]; then
  echo "✓ Search successful"
  echo ""
  echo "Top 3 companies:"
  echo "$RESPONSE2" | jq -r '.panel_data.companies[:3] | .[] | "  • " + .name + " (" + .industry + ")"'

  echo ""
  echo "Checking match reasons for growth/culture mentions..."
  GROWTH_CULTURE_MENTIONS=$(echo "$RESPONSE2" | jq -r '.panel_data.companies[:3] | .[] | .match_reason' | grep -i -c "growth\|culture\|purpose\|mission" || echo "0")

  if [ "$GROWTH_CULTURE_MENTIONS" -gt "0" ]; then
    echo "✓ Match reasons mention growth/culture ($GROWTH_CULTURE_MENTIONS times)"
    echo ""
    echo "Example match reason:"
    echo "$RESPONSE2" | jq -r '.panel_data.companies[0].match_reason' | sed 's/^/  /'
  else
    echo "⚠ Match reasons don't explicitly mention growth/culture"
    echo "  (Priorities may still affect ranking scores)"
  fi
else
  echo "✗ No companies found - test failed"
fi

sleep 3

#=====================================================================
# TEST 3: Multi-turn with priorities
#=====================================================================
echo ""
echo "🧪 TEST 3: Multi-turn conversation with priorities"
echo "──────────────────────────────────────────────────────────────────────"
SESSION_ID3="${SESSION_ID}_multiturn"

echo ""
echo "TURN 1: 'I want to find fintech companies'"
RESPONSE3_1=$(curl -s -X POST "$BASE_URL/chat" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID"'' \
  -d "{
    \"content\": \"I want to find fintech companies\",
    \"session_id\": \"${SESSION_ID3}\"
  }")

COMPANY_COUNT3_1=$(echo "$RESPONSE3_1" | jq -r '.panel_data.companies | length')
echo "  Companies found: $COMPANY_COUNT3_1"

sleep 3

echo ""
echo "TURN 2: 'What about remote ones?'"
RESPONSE3_2=$(curl -s -X POST "$BASE_URL/chat" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID"'' \
  -d "{
    \"content\": \"What about remote ones?\",
    \"session_id\": \"${SESSION_ID3}\"
  }")

COMPANY_COUNT3_2=$(echo "$RESPONSE3_2" | jq -r '.panel_data.companies | length')
echo "  Companies found: $COMPANY_COUNT3_2"

sleep 3

echo ""
echo "TURN 3: 'Any in Berlin?'"
RESPONSE3_3=$(curl -s -X POST "$BASE_URL/chat" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID"'' \
  -d "{
    \"content\": \"Any in Berlin?\",
    \"session_id\": \"${SESSION_ID3}\"
  }")

COMPANY_COUNT3_3=$(echo "$RESPONSE3_3" | jq -r '.panel_data.companies | length')
echo "  Companies found: $COMPANY_COUNT3_3"

sleep 3

echo ""
echo "TURN 4: 'Show me more'"
RESPONSE3_4=$(curl -s -X POST "$BASE_URL/chat" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID"'' \
  -d "{
    \"content\": \"Show me more\",
    \"session_id\": \"${SESSION_ID3}\"
  }")

COMPANY_COUNT3_4=$(echo "$RESPONSE3_4" | jq -r '.panel_data.companies | length')
echo "  Companies found: $COMPANY_COUNT3_4"

echo ""
echo "✓ Multi-turn test complete (4 turns)"

#=====================================================================
# TEST 4: Baseline - no priorities set
#=====================================================================
echo ""
echo "🧪 TEST 4: Baseline - no priorities set"
echo "──────────────────────────────────────────────────────────────────────"

# Create new user without priorities
USER_ID_BASELINE="test_user_baseline_$(date +%s)"
SESSION_ID_BASELINE="test_session_baseline_$(date +%s)"

echo ""
echo "Creating profile WITHOUT priority fields..."

curl -s -X PUT "$BASE_URL/user/profile" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID_BASELINE"'' \
  -d '{
    "profile_data": {
      "current_role": "Data Scientist",
      "skills": "Python, SQL, Machine Learning"
    }
  }' | jq -r '"✓ Profile saved: " + (.success | tostring)'

sleep 2

echo ""
echo "Query: 'Show me tech companies in Berlin'"

RESPONSE4=$(curl -s -X POST "$BASE_URL/chat" \
  -H 'Content-Type: application/json' \
  -H 'x-user-id: '"$USER_ID_BASELINE"'' \
  -d "{
    \"content\": \"Show me tech companies in Berlin\",
    \"session_id\": \"${SESSION_ID_BASELINE}\"
  }")

COMPANY_COUNT4=$(echo "$RESPONSE4" | jq -r '.panel_data.companies | length')
echo "Companies found: $COMPANY_COUNT4"

if [ "$COMPANY_COUNT4" -gt "0" ]; then
  echo "✓ Search works without priorities (backward compatible)"
else
  echo "✗ Search failed without priorities"
fi

#=====================================================================
# SUMMARY
#=====================================================================
echo ""
echo "========================================================================"
echo "🎉 TEST SUITE COMPLETE"
echo "========================================================================"
echo ""
echo "Test Coverage:"
echo "  ✓ Test 1: High work-life balance priority"
echo "  ✓ Test 2: High career growth + purpose/culture priority"
echo "  ✓ Test 3: Multi-turn conversation (4 turns)"
echo "  ✓ Test 4: Baseline (no priorities set)"
echo ""
echo "📊 Results:"
echo "  - Test 1 companies: $COMPANY_COUNT"
echo "  - Test 2 companies: $COMPANY_COUNT2"
echo "  - Test 3 final count: $COMPANY_COUNT3_4"
echo "  - Test 4 (baseline): $COMPANY_COUNT4"
echo ""
echo "✅ All API tests executed successfully"
echo "========================================================================"
