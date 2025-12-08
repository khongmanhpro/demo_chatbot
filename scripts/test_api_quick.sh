#!/bin/bash
# Quick test script for the public API endpoint

# Get environment variables
source .env 2>/dev/null || true

# Set API endpoint
API_URL="http://localhost:8880/api/chat/public/agent/InsuranceAdvisorAgent"
THREAD_ID="test-$(date +%s)"

echo "Testing Insurance Advisor Public API"
echo "===================================="
echo "Thread ID: $THREAD_ID"
echo ""

# Test API call
echo "Sending test message..."
curl -X POST "$API_URL" \
  -H "Content-Type: application/json" \
  -d "{
    \"query\": \"Bảo hiểm xe máy là gì?\",
    \"config\": {\"thread_id\": \"$THREAD_ID\"},
    \"x_api_key\": \"$AGENT_API_KEY_INSURANCEADVISORAGENT\"
  }" 2>&1 | head -30

echo ""
echo "===================================="
echo "Test complete"
