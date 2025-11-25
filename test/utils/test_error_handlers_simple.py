#!/usr/bin/env python3
"""
Simple test script for error handlers.
Tests error response format, correlation IDs, and exception handlers.
"""

import sys
sys.path.insert(0, '.')

from server.utils.error_handlers import ErrorResponse
from src.utils.exceptions import *


def test_error_handlers():
    """Test error handlers and response format."""
    print("🧪 Testing Error Handlers & Response Format...\n")
    
    tests_passed = 0
    tests_failed = 0
    
    # Test 1: ErrorResponse.create
    print("1. Testing ErrorResponse.create...")
    try:
        response = ErrorResponse.create(
            error_code="TEST_ERROR",
            message="Test error message",
            details={"key": "value"},
            request_id="test-123",
            recoverable=True,
            status_code=400,
        )
        
        assert response["success"] is False
        assert response["error"]["code"] == "TEST_ERROR"
        assert response["error"]["message"] == "Test error message"
        assert response["error"]["details"] == {"key": "value"}
        assert response["error"]["request_id"] == "test-123"
        assert response["error"]["recoverable"] is True
        assert response["status_code"] == 400
        assert "timestamp" in response["error"]
        
        print("   ✅ ErrorResponse.create works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 2: ErrorResponse from YuxiException
    print("\n2. Testing ErrorResponse.from_exception (YuxiException)...")
    try:
        exc = AgentNotFoundError("TestAgent")
        response = ErrorResponse.from_exception(exc, request_id="req-456")
        
        assert response["success"] is False
        assert response["error"]["code"] == "AGENT_NOT_FOUND"
        assert "TestAgent" in response["error"]["message"]
        assert response["error"]["request_id"] == "req-456"
        assert response["error"]["recoverable"] is False
        assert response["status_code"] == 404  # Not found
        
        print("   ✅ YuxiException conversion works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 3: ErrorResponse from generic exception
    print("\n3. Testing ErrorResponse.from_exception (generic)...")
    try:
        exc = ValueError("Invalid value")
        response = ErrorResponse.from_exception(exc, request_id="req-789")
        
        assert response["success"] is False
        assert response["error"]["code"] == "VALUEERROR"
        assert response["error"]["message"] == "Invalid value"
        assert response["error"]["request_id"] == "req-789"
        assert response["error"]["recoverable"] is False
        assert response["status_code"] == 500
        
        print("   ✅ Generic exception conversion works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 4: Status code mapping - Validation (400)
    print("\n4. Testing status code mapping (Validation -> 400)...")
    try:
        exc = InvalidInputError("email", "invalid@", reason="Bad format")
        response = ErrorResponse.from_exception(exc)
        
        assert response["status_code"] == 400
        
        print("   ✅ Validation errors map to 400!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 5: Status code mapping - Not Found (404)
    print("\n5. Testing status code mapping (Not Found -> 404)...")
    try:
        exc = KnowledgeBaseNotFoundError("kb_123")
        response = ErrorResponse.from_exception(exc)
        
        assert response["status_code"] == 404
        
        print("   ✅ Not found errors map to 404!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 6: Status code mapping - Rate Limit (429)
    print("\n6. Testing status code mapping (Rate Limit -> 429)...")
    try:
        exc = RateLimitError("api_service", retry_after=60)
        response = ErrorResponse.from_exception(exc)
        
        assert response["status_code"] == 429
        
        print("   ✅ Rate limit errors map to 429!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 7: Status code mapping - Agent Error (500)
    print("\n7. Testing status code mapping (Agent Error -> 500)...")
    try:
        exc = AgentExecutionError("TestAgent", step="tool_call")
        response = ErrorResponse.from_exception(exc)
        
        assert response["status_code"] == 500
        
        print("   ✅ Agent errors map to 500!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 8: Status code mapping - External Service (502)
    print("\n8. Testing status code mapping (External Service -> 502)...")
    try:
        exc = LLMAPIError("openai", model="gpt-4", status_code=500)
        response = ErrorResponse.from_exception(exc)
        
        assert response["status_code"] == 502
        
        print("   ✅ External service errors map to 502!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 9: Error response structure
    print("\n9. Testing complete error response structure...")
    try:
        exc = QueryError("kb_123", query="test", reason="Timeout")
        response = ErrorResponse.from_exception(exc, request_id="req-complete")
        
        # Check all required fields
        assert "success" in response
        assert "error" in response
        assert "status_code" in response
        
        error = response["error"]
        assert "code" in error
        assert "message" in error
        assert "details" in error
        assert "timestamp" in error
        assert "request_id" in error
        assert "recoverable" in error
        
        # Verify types
        assert isinstance(response["success"], bool)
        assert isinstance(error["code"], str)
        assert isinstance(error["message"], str)
        assert isinstance(error["details"], dict)
        assert isinstance(error["timestamp"], str)
        assert isinstance(error["recoverable"], bool)
        
        print("   ✅ Error response structure is complete!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 10: Traceback inclusion
    print("\n10. Testing traceback inclusion (dev mode)...")
    try:
        exc = AgentExecutionError("TestAgent")
        response = ErrorResponse.from_exception(exc, include_traceback=True)
        
        assert "traceback" in response["error"]
        assert isinstance(response["error"]["traceback"], str)
        assert len(response["error"]["traceback"]) > 0
        
        print("   ✅ Traceback inclusion works!")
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
        print("\n🎉 All tests passed! Error handlers are working correctly!")
        return 0
    else:
        print(f"\n⚠️  {tests_failed} test(s) failed!")
        return 1


if __name__ == "__main__":
    sys.exit(test_error_handlers())
