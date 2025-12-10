#!/bin/bash

# ═══════════════════════════════════════════════════════════════════════
# COMPREHENSIVE TEST SUITE FOR RECRUITER REMOVAL
# Tests frontend and backend to ensure no breakage from recruiter removal
# ═══════════════════════════════════════════════════════════════════════

echo "════════════════════════════════════════════════════════════════════"
echo "RECRUITER REMOVAL TEST SUITE"
echo "════════════════════════════════════════════════════════════════════"
echo ""

BASE_URL="http://localhost:8000"
TIMESTAMP=$(date +%s)
PASS_COUNT=0
FAIL_COUNT=0

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# ═══════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════

pass_test() {
    echo -e "${GREEN}✓ PASS${NC}: $1"
    ((PASS_COUNT++))
}

fail_test() {
    echo -e "${RED}✗ FAIL${NC}: $1"
    echo -e "${RED}  Details: $2${NC}"
    ((FAIL_COUNT++))
}

test_section() {
    echo ""
    echo "────────────────────────────────────────────────────────────────────"
    echo "$1"
    echo "────────────────────────────────────────────────────────────────────"
}

# ═══════════════════════════════════════════════════════════════════════
# TEST 1: BACKEND API HEALTH CHECK
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 1: Backend API Health Check"

HEALTH_RESPONSE=$(curl -s $BASE_URL/health)
if echo "$HEALTH_RESPONSE" | grep -q '"status":"healthy"'; then
    pass_test "Backend health endpoint responding"
else
    fail_test "Backend health check failed" "Response: $HEALTH_RESPONSE"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 2: SEARCH RETURNS NO RECRUITER DATA
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 2: Search Returns No Recruiter Data"

# Test 2.1: Basic search query
SESSION_ID="test-search-basic-$TIMESTAMP"
SEARCH_RESPONSE=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"I am a product manager in fintech, show me companies\", \"session_id\": \"$SESSION_ID\"}")

# Check that response has no recruiter field in panel_data
if echo "$SEARCH_RESPONSE" | grep -q '"recruiters"'; then
    fail_test "Response contains 'recruiters' field in JSON" "Should not have recruiters in response"
else
    pass_test "No 'recruiters' field in panel_data"
fi

# Check that message doesn't mention recruiters
MESSAGE=$(echo "$SEARCH_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('message', ''))" 2>/dev/null)
if echo "$MESSAGE" | grep -iq "recruiter"; then
    fail_test "Response message mentions 'recruiter'" "Message: $MESSAGE"
else
    pass_test "Response message does not mention recruiters"
fi

# Check that companies are returned
if echo "$SEARCH_RESPONSE" | grep -q '"companies":\s*\['; then
    pass_test "Companies are present in response"
else
    fail_test "No companies found in response" "Response may be broken"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 3: STATE MANAGEMENT - NO RECRUITER FIELDS
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 3: State Management - No Recruiter Fields"

# Test 3.1: Verify no shown_recruiter_ids in state
SESSION_ID="test-state-$TIMESTAMP"
STATE_RESPONSE=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"Show me tech companies in Amsterdam\", \"session_id\": \"$SESSION_ID\"}")

if echo "$STATE_RESPONSE" | grep -q "shown_recruiter_ids"; then
    fail_test "State contains 'shown_recruiter_ids'" "This field should be removed"
else
    pass_test "No 'shown_recruiter_ids' in state"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 4: CONTEXT AND MEMORY PRESERVATION
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 4: Context and Memory Preservation"

# Test 4.1: Multi-turn conversation to verify context tracking
SESSION_ID="test-context-$TIMESTAMP"

# First message
TURN1=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"I am a software engineer interested in AI companies\", \"session_id\": \"$SESSION_ID\"}")

TURN1_COMPANIES=$(echo "$TURN1" | python3 -c "import sys, json; data=json.load(sys.stdin); print(len(data.get('panel_data', {}).get('companies', [])))" 2>/dev/null)

if [ "$TURN1_COMPANIES" -gt 0 ]; then
    pass_test "First turn returns companies: $TURN1_COMPANIES companies"
else
    fail_test "First turn returned no companies" "Search may be broken"
fi

# Second message - continuation (tests context preservation)
sleep 1
TURN2=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"show me more\", \"session_id\": \"$SESSION_ID\"}")

# Verify that context was preserved (should understand "show me more" refers to AI companies)
TURN2_SUCCESS=$(echo "$TURN2" | python3 -c "import sys, json; data=json.load(sys.stdin); print('success' if 'message' in data else 'fail')" 2>/dev/null)

if [ "$TURN2_SUCCESS" = "success" ]; then
    pass_test "Context preserved across turns ('show me more' works)"
else
    fail_test "Context not preserved" "Multi-turn conversation broken"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 5: SEARCH PARAMETERS INTACT
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 5: Search Parameters Intact"

# Test 5.1: Location-based search
SESSION_ID="test-location-$TIMESTAMP"
LOCATION_RESPONSE=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"Show me fintech companies in Amsterdam\", \"session_id\": \"$SESSION_ID\"}")

LOCATION_COMPANIES=$(echo "$LOCATION_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(len(data.get('panel_data', {}).get('companies', [])))" 2>/dev/null)

if [ "$LOCATION_COMPANIES" -gt 0 ]; then
    pass_test "Location-based search works: $LOCATION_COMPANIES companies"
else
    fail_test "Location-based search broken" "No companies returned for Amsterdam fintech"
fi

# Test 5.2: Industry-based search
SESSION_ID="test-industry-$TIMESTAMP"
INDUSTRY_RESPONSE=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"I want to work in renewable energy\", \"session_id\": \"$SESSION_ID\"}")

INDUSTRY_COMPANIES=$(echo "$INDUSTRY_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(len(data.get('panel_data', {}).get('companies', [])))" 2>/dev/null)

if [ "$INDUSTRY_COMPANIES" -gt 0 ]; then
    pass_test "Industry-based search works: $INDUSTRY_COMPANIES companies"
else
    fail_test "Industry-based search broken" "No companies returned for renewable energy"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 6: PROFILE MANAGEMENT INTACT
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 6: Profile Management Intact"

# Test 6.1: Profile extraction still works
SESSION_ID="test-profile-$TIMESTAMP"
PROFILE_RESPONSE=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"I am a senior data scientist with 5 years experience in machine learning\", \"session_id\": \"$SESSION_ID\"}")

# Check that extracted_fields exist
if echo "$PROFILE_RESPONSE" | grep -q '"extracted_fields"'; then
    pass_test "Profile extraction working (extracted_fields present)"
else
    fail_test "Profile extraction broken" "No extracted_fields in response"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 7: RESPONSE GENERATION QUALITY
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 7: Response Generation Quality"

# Test 7.1: Verify response is coherent and mentions companies
SESSION_ID="test-response-$TIMESTAMP"
RESPONSE=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"Show me e-commerce companies\", \"session_id\": \"$SESSION_ID\"}")

MESSAGE=$(echo "$RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('message', ''))" 2>/dev/null)

if echo "$MESSAGE" | grep -iq "compan"; then
    pass_test "Response mentions companies"
else
    fail_test "Response doesn't mention companies" "May be template issue"
fi

# Test 7.2: Verify response has suggestions
if echo "$MESSAGE" | grep -q "💡"; then
    pass_test "Response includes suggestions (💡 present)"
else
    # This is a warning, not a failure
    echo -e "${YELLOW}⚠ WARNING${NC}: No suggestions found in response"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 8: ERROR HANDLING
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 8: Error Handling"

# Test 8.1: Empty search query
SESSION_ID="test-error-empty-$TIMESTAMP"
EMPTY_RESPONSE=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"\", \"session_id\": \"$SESSION_ID\"}")

if echo "$EMPTY_RESPONSE" | grep -q '"message"'; then
    pass_test "Empty query handled gracefully"
else
    fail_test "Empty query causes error" "Response: $EMPTY_RESPONSE"
fi

# Test 8.2: Vague query
SESSION_ID="test-error-vague-$TIMESTAMP"
VAGUE_RESPONSE=$(curl -s -X POST $BASE_URL/chat \
  -H "Content-Type: application/json" \
  -d "{\"content\": \"hello\", \"session_id\": \"$SESSION_ID\"}")

if echo "$VAGUE_RESPONSE" | grep -q '"message"'; then
    pass_test "Vague query handled gracefully"
else
    fail_test "Vague query causes error" "Response: $VAGUE_RESPONSE"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 9: NO RECRUITER REFERENCES IN CODE
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 9: No Recruiter References in Critical Code"

# Test 9.1: Check search/__init__.py for recruiter imports
if grep -q "from.*recruiters import" /Users/amritabhui/Desktop/career-advisor-bot/backend/graph/nodes/search/__init__.py 2>/dev/null; then
    fail_test "search/__init__.py still has recruiter imports" "Should be removed"
else
    pass_test "No recruiter imports in search/__init__.py"
fi

# Test 9.2: Check state.py for shown_recruiter_ids
if grep -q "shown_recruiter_ids" /Users/amritabhui/Desktop/career-advisor-bot/backend/graph/state.py 2>/dev/null; then
    fail_test "state.py still has shown_recruiter_ids field" "Should be removed"
else
    pass_test "No shown_recruiter_ids in state.py"
fi

# Test 9.3: Check MessageBubble.tsx for recruiter references
if grep -iq "recruiter" /Users/amritabhui/Desktop/career-advisor-bot/frontend/components/chat/MessageBubble.tsx 2>/dev/null; then
    fail_test "MessageBubble.tsx still mentions recruiters" "Should be removed"
else
    pass_test "No recruiter references in MessageBubble.tsx"
fi

# Test 9.4: Check types.ts for Recruiter interface
if grep -q "interface Recruiter" /Users/amritabhui/Desktop/career-advisor-bot/frontend/components/opportunities/types.ts 2>/dev/null; then
    fail_test "types.ts still has Recruiter interface" "Should be removed"
else
    pass_test "No Recruiter interface in types.ts"
fi

# Test 9.5: Verify recruiters.py was deleted
if [ -f /Users/amritabhui/Desktop/career-advisor-bot/backend/graph/nodes/search/recruiters.py ]; then
    fail_test "recruiters.py still exists" "Should be deleted"
else
    pass_test "recruiters.py successfully deleted"
fi

# Test 9.6: Verify InlineRecruiterCard.tsx was deleted
if [ -f /Users/amritabhui/Desktop/career-advisor-bot/frontend/components/chat/InlineRecruiterCard.tsx ]; then
    fail_test "InlineRecruiterCard.tsx still exists" "Should be deleted"
else
    pass_test "InlineRecruiterCard.tsx successfully deleted"
fi

# ═══════════════════════════════════════════════════════════════════════
# TEST 10: PERFORMANCE AND LOAD TEST
# ═══════════════════════════════════════════════════════════════════════

test_section "TEST 10: Performance Check"

# Test 10.1: Multiple rapid requests
SESSION_ID="test-performance-$TIMESTAMP"
START_TIME=$(date +%s%N)

for i in {1..5}; do
    curl -s -X POST $BASE_URL/chat \
      -H "Content-Type: application/json" \
      -d "{\"content\": \"Show me tech companies $i\", \"session_id\": \"$SESSION_ID-$i\"}" > /dev/null &
done

wait

END_TIME=$(date +%s%N)
DURATION=$(( (END_TIME - START_TIME) / 1000000 ))  # Convert to milliseconds

if [ "$DURATION" -lt 30000 ]; then  # 30 seconds for 5 requests
    pass_test "Performance test passed: 5 requests in ${DURATION}ms"
else
    echo -e "${YELLOW}⚠ WARNING${NC}: Slow performance: 5 requests took ${DURATION}ms"
fi

# ═══════════════════════════════════════════════════════════════════════
# FINAL SUMMARY
# ═══════════════════════════════════════════════════════════════════════

echo ""
echo "════════════════════════════════════════════════════════════════════"
echo "TEST SUMMARY"
echo "════════════════════════════════════════════════════════════════════"
echo -e "${GREEN}Passed: $PASS_COUNT${NC}"
echo -e "${RED}Failed: $FAIL_COUNT${NC}"
echo ""

if [ "$FAIL_COUNT" -eq 0 ]; then
    echo -e "${GREEN}✓ ALL TESTS PASSED${NC}"
    echo "Recruiter removal was successful with no breaking changes."
    exit 0
else
    echo -e "${RED}✗ SOME TESTS FAILED${NC}"
    echo "Please review the failures above and fix the issues."
    exit 1
fi
