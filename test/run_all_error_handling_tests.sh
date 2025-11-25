#!/bin/bash

echo "🧪 Running Error Handling Test Suite..."
echo "======================================="

FAILED=0

run_test() {
    echo ""
    echo "👉 Running $1..."
    PYTHONPATH=. uv run python $1
    if [ $? -ne 0 ]; then
        echo "❌ $1 FAILED"
        FAILED=1
    else
        echo "✅ $1 PASSED"
    fi
}

run_test "test/utils/test_exceptions_simple.py"
run_test "test/utils/test_retry_simple.py"
run_test "test/utils/test_error_handlers_simple.py"
run_test "test/agents/test_agent_error_handling.py"
run_test "test/knowledge/test_kb_error_handling.py"
run_test "test/server/test_api_error_handling.py"

echo ""
echo "======================================="
if [ $FAILED -eq 0 ]; then
    echo "🎉 ALL TESTS PASSED!"
    exit 0
else
    echo "⚠️  SOME TESTS FAILED!"
    exit 1
fi
