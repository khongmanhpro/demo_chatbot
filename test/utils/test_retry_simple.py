#!/usr/bin/env python3
"""
Simple test script for retry logic.
Tests retry decorators, backoff strategies, and circuit breaker.
"""

import asyncio
import sys
import time
sys.path.insert(0, '.')

from src.utils.retry import *
from src.utils.exceptions import *


def test_retry_logic():
    """Test retry logic and circuit breaker."""
    print("🧪 Testing Retry Logic & Circuit Breaker...\n")
    
    tests_passed = 0
    tests_failed = 0
    
    # Test 1: Exponential Backoff Strategy
    print("1. Testing ExponentialBackoff...")
    try:
        strategy = ExponentialBackoff(base=1.0, max_wait=10.0, jitter=False)
        
        wait0 = strategy.get_wait_time(0)  # 1.0 * 2^0 = 1.0
        wait1 = strategy.get_wait_time(1)  # 1.0 * 2^1 = 2.0
        wait2 = strategy.get_wait_time(2)  # 1.0 * 2^2 = 4.0
        wait3 = strategy.get_wait_time(3)  # 1.0 * 2^3 = 8.0
        wait4 = strategy.get_wait_time(4)  # 1.0 * 2^4 = 16.0 -> capped at 10.0
        
        assert wait0 == 1.0, f"Expected 1.0, got {wait0}"
        assert wait1 == 2.0, f"Expected 2.0, got {wait1}"
        assert wait2 == 4.0, f"Expected 4.0, got {wait2}"
        assert wait3 == 8.0, f"Expected 8.0, got {wait3}"
        assert wait4 == 10.0, f"Expected 10.0 (capped), got {wait4}"
        
        print("   ✅ ExponentialBackoff works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 2: Linear Backoff Strategy
    print("\n2. Testing LinearBackoff...")
    try:
        strategy = LinearBackoff(base=2.0, max_wait=10.0)
        
        wait0 = strategy.get_wait_time(0)  # 2.0 * 1 = 2.0
        wait1 = strategy.get_wait_time(1)  # 2.0 * 2 = 4.0
        wait2 = strategy.get_wait_time(2)  # 2.0 * 3 = 6.0
        wait5 = strategy.get_wait_time(5)  # 2.0 * 6 = 12.0 -> capped at 10.0
        
        assert wait0 == 2.0
        assert wait1 == 4.0
        assert wait2 == 6.0
        assert wait5 == 10.0
        
        print("   ✅ LinearBackoff works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 3: Fixed Delay Strategy
    print("\n3. Testing FixedDelay...")
    try:
        strategy = FixedDelay(delay=3.0)
        
        assert strategy.get_wait_time(0) == 3.0
        assert strategy.get_wait_time(1) == 3.0
        assert strategy.get_wait_time(10) == 3.0
        
        print("   ✅ FixedDelay works!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 4: Retry decorator with success
    print("\n4. Testing retry_with_backoff (success case)...")
    try:
        call_count = [0]
        
        @retry_with_backoff(max_attempts=3, strategy=FixedDelay(0.01))
        def succeeds_immediately():
            call_count[0] += 1
            return "success"
        
        result = succeeds_immediately()
        assert result == "success"
        assert call_count[0] == 1, f"Expected 1 call, got {call_count[0]}"
        
        print("   ✅ Retry succeeds immediately!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 5: Retry decorator with eventual success
    print("\n5. Testing retry_with_backoff (retry then success)...")
    try:
        call_count = [0]
        
        @retry_with_backoff(max_attempts=3, strategy=FixedDelay(0.01))
        def fails_twice_then_succeeds():
            call_count[0] += 1
            if call_count[0] < 3:
                raise ConnectionError("Temporary failure")
            return "success"
        
        result = fails_twice_then_succeeds()
        assert result == "success"
        assert call_count[0] == 3, f"Expected 3 calls, got {call_count[0]}"
        
        print("   ✅ Retry works after failures!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 6: Retry decorator with permanent failure
    print("\n6. Testing retry_with_backoff (permanent failure)...")
    try:
        call_count = [0]
        
        @retry_with_backoff(max_attempts=3, strategy=FixedDelay(0.01))
        def always_fails():
            call_count[0] += 1
            raise ConnectionError("Permanent failure")
        
        try:
            always_fails()
            print("   ❌ Should have raised exception")
            tests_failed += 1
        except ConnectionError:
            assert call_count[0] == 3, f"Expected 3 attempts, got {call_count[0]}"
            print("   ✅ Retry gives up after max attempts!")
            tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 7: Retry only on specific exceptions
    print("\n7. Testing retry_on parameter...")
    try:
        call_count = [0]
        
        @retry_with_backoff(
            max_attempts=3,
            strategy=FixedDelay(0.01),
            retry_on=(ConnectionError,)
        )
        def fails_with_value_error():
            call_count[0] += 1
            raise ValueError("Not retryable")
        
        try:
            fails_with_value_error()
            print("   ❌ Should have raised ValueError")
            tests_failed += 1
        except ValueError:
            # Should fail immediately without retry
            assert call_count[0] == 1, f"Expected 1 call (no retry), got {call_count[0]}"
            print("   ✅ Doesn't retry non-specified exceptions!")
            tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 8: Circuit Breaker - normal operation
    print("\n8. Testing CircuitBreaker (normal operation)...")
    try:
        cb = CircuitBreaker(failure_threshold=3, timeout=1.0)
        
        # Should work normally
        result = cb.call(lambda: "success")
        assert result == "success"
        assert cb.state == CircuitState.CLOSED
        
        print("   ✅ Circuit breaker works in normal state!")
        tests_passed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 9: Circuit Breaker - opens after failures
    print("\n9. Testing CircuitBreaker (opens after failures)...")
    try:
        cb = CircuitBreaker(failure_threshold=3, timeout=0.5)
        
        # Cause failures
        for i in range(3):
            try:
                cb.call(lambda: (_ for _ in ()).throw(ConnectionError("fail")))
            except ConnectionError:
                pass
        
        # Circuit should be open now
        assert cb.state == CircuitState.OPEN, f"Expected OPEN, got {cb.state}"
        
        # Next call should fail immediately
        try:
            cb.call(lambda: "should not execute")
            print("   ❌ Should have raised exception (circuit open)")
            tests_failed += 1
        except Exception as e:
            if "Circuit breaker is OPEN" in str(e):
                print("   ✅ Circuit breaker opens after threshold!")
                tests_passed += 1
            else:
                print(f"   ❌ Wrong exception: {e}")
                tests_failed += 1
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 10: Async retry
    print("\n10. Testing async retry...")
    try:
        call_count = [0]
        
        @retry_async(max_attempts=3, strategy=FixedDelay(0.01))
        async def async_fails_once():
            call_count[0] += 1
            if call_count[0] < 2:
                raise ConnectionError("Temporary")
            return "async success"
        
        result = asyncio.run(async_fails_once())
        assert result == "async success"
        assert call_count[0] == 2
        
        print("   ✅ Async retry works!")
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
        print("\n🎉 All tests passed! Retry logic is working correctly!")
        return 0
    else:
        print(f"\n⚠️  {tests_failed} test(s) failed!")
        return 1


if __name__ == "__main__":
    sys.exit(test_retry_logic())
