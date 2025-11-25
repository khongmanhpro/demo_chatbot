#!/usr/bin/env python3
"""
Simple test script for custom exceptions.
Run without pytest dependency.
"""

import sys
sys.path.insert(0, '.')

from src.utils.exceptions import *


def test_exceptions():
    """Test all custom exceptions."""
    print("🧪 Testing Custom Exception Hierarchy...\n")
    
    tests_passed = 0
    tests_failed = 0
    
    # Test 1: Base YuxiException
    print("1. Testing YuxiException...")
    try:
        exc = YuxiException("Test error", code="TEST", details={"key": "value"}, recoverable=True)
        assert exc.message == "Test error"
        assert exc.code == "TEST"
        assert exc.details == {"key": "value"}
        assert exc.recoverable is True
        assert "timestamp" in exc.to_dict()
        print("   ✅ YuxiException works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 2: AgentNotFoundError
    print("\n2. Testing AgentNotFoundError...")
    try:
        exc = AgentNotFoundError("TestAgent")
        assert exc.code == "AGENT_NOT_FOUND"
        assert "TestAgent" in exc.message
        assert exc.recoverable is False
        print("   ✅ AgentNotFoundError works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 3: AgentExecutionError
    print("\n3. Testing AgentExecutionError...")
    try:
        exc = AgentExecutionError("TestAgent", step="tool_call", reason="Timeout")
        assert exc.code == "AGENT_EXECUTION_ERROR"
        assert exc.recoverable is True
        assert exc.details["step"] == "tool_call"
        print("   ✅ AgentExecutionError works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 4: KnowledgeBaseNotFoundError
    print("\n4. Testing KnowledgeBaseNotFoundError...")
    try:
        exc = KnowledgeBaseNotFoundError("kb_123")
        assert exc.code == "KB_NOT_FOUND"
        assert "kb_123" in exc.message
        print("   ✅ KnowledgeBaseNotFoundError works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 5: QueryError
    print("\n5. Testing QueryError...")
    try:
        exc = QueryError("kb_123", query="test query", reason="Timeout")
        assert exc.code == "QUERY_ERROR"
        assert exc.recoverable is True
        print("   ✅ QueryError works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 6: LLMAPIError
    print("\n6. Testing LLMAPIError...")
    try:
        exc = LLMAPIError("openai", model="gpt-4", status_code=429)
        assert exc.code == "LLM_API_ERROR"
        assert exc.details["status_code"] == 429
        assert exc.recoverable is True
        print("   ✅ LLMAPIError works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 7: RateLimitError
    print("\n7. Testing RateLimitError...")
    try:
        exc = RateLimitError("api_service", retry_after=60)
        assert exc.code == "RATE_LIMIT_ERROR"
        assert exc.details["retry_after_seconds"] == 60
        print("   ✅ RateLimitError works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 8: InvalidInputError
    print("\n8. Testing InvalidInputError...")
    try:
        exc = InvalidInputError("email", "invalid@", reason="Invalid format")
        assert exc.code == "INVALID_INPUT"
        assert exc.recoverable is False
        print("   ✅ InvalidInputError works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 9: Serialization
    print("\n9. Testing serialization...")
    try:
        exc = AgentExecutionError("TestAgent", step="test", reason="error")
        data = exc.to_dict()
        assert "code" in data
        assert "message" in data
        assert "details" in data
        assert "recoverable" in data
        assert "timestamp" in data
        print("   ✅ Serialization works!")
        print(f"   Sample: {data}")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 10: Utility functions
    print("\n10. Testing utility functions...")
    try:
        exc1 = AgentExecutionError("test")
        assert is_recoverable_error(exc1) is True
        
        exc2 = AgentNotFoundError("test")
        assert is_recoverable_error(exc2) is False
        
        assert get_error_code(exc1) == "AGENT_EXECUTION_ERROR"
        
        print("   ✅ Utility functions work!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 11: Exception hierarchy
    print("\n11. Testing exception hierarchy...")
    try:
        exc = AgentNotFoundError("test")
        assert isinstance(exc, AgentException)
        assert isinstance(exc, YuxiException)
        assert isinstance(exc, Exception)
        print("   ✅ Exception hierarchy works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Summary
    print("\n" + "="*60)
    print(f"📊 Test Results:")
    print(f"   ✅ Passed: {tests_passed}")
    print(f"   ❌ Failed: {tests_failed}")
    print(f"   📈 Success Rate: {tests_passed/(tests_passed+tests_failed)*100:.1f}%")
    print("="*60)
    
    if tests_failed == 0:
        print("\n🎉 All tests passed! Exception hierarchy is working correctly!")
        return 0
    else:
        print(f"\n⚠️  {tests_failed} test(s) failed!")
        return 1


if __name__ == "__main__":
    sys.exit(test_exceptions())
