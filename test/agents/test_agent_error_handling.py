#!/usr/bin/env python3
"""
Test script for Agent Error Handling.
Mocks BaseAgent and tests error wrapping and retry logic.
"""

import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, '.')

from src.agents.common.base import BaseAgent
from src.utils.exceptions import AgentExecutionError, DatabaseException
from src.utils.retry import ExponentialBackoff


class MockAgent(BaseAgent):
    """Mock agent for testing."""
    name = "mock_agent"
    
    @property
    def module_name(self) -> str:
        return "mock_agent"
    
    async def get_graph(self, **kwargs):
        return MagicMock()


async def test_agent_error_handling():
    """Test agent error handling and retry logic."""
    print("🧪 Testing Agent Error Handling...\n")
    
    tests_passed = 0
    tests_failed = 0
    
    # Test 1: invoke_messages wraps generic exception
    print("1. Testing invoke_messages error wrapping...")
    try:
        agent = MockAgent()
        
        # Mock get_graph to raise generic exception
        agent.get_graph = AsyncMock(side_effect=ValueError("Generic error"))
        
        try:
            await agent.invoke_messages(["hello"])
            print("   ❌ Should have raised AgentExecutionError")
            tests_failed += 1
        except AgentExecutionError as e:
            assert e.code == "AGENT_EXECUTION_ERROR"
            assert e.details["agent_id"] == "mock_agent"
            assert "Generic error" in str(e)
            print("   ✅ Generic exception wrapped in AgentExecutionError!")
            tests_passed += 1
        except Exception as e:
            print(f"   ❌ Wrong exception type: {type(e).__name__}")
            tests_failed += 1
            
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 2: invoke_messages retries on DatabaseException
    print("\n2. Testing invoke_messages retry logic...")
    try:
        agent = MockAgent()
        
        # Mock get_graph to fail twice then succeed
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value="success")
        
        # Use a counter to simulate failures
        call_count = [0]
        async def side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] < 3:
                # Use ConnectionError which is recoverable=True
                from src.utils.exceptions import ConnectionError
                raise ConnectionError("test_db", "Connection failed")
            return mock_graph

            
        agent.get_graph = AsyncMock(side_effect=side_effect)
        
        # Patch asyncio.sleep to skip waiting
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            result = await agent.invoke_messages(["hello"])
        
        assert call_count[0] == 3
        assert mock_sleep.call_count == 2  # Should sleep twice for 3 attempts

        
        assert call_count[0] == 3
        # Note: result depends on what ainvoke returns, here we mocked get_graph but not ainvoke call flow fully
        # The important part is that it retried 3 times
        
        print("   ✅ Retry logic works for DatabaseException!")
        tests_passed += 1
            
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
    
    # Test 3: stream_messages error wrapping
    print("\n3. Testing stream_messages error wrapping...")
    try:
        agent = MockAgent()
        agent.get_graph = AsyncMock(side_effect=ValueError("Stream error"))
        
        try:
            async for msg in agent.stream_messages(["hello"]):
                pass
            print("   ❌ Should have raised AgentExecutionError")
            tests_failed += 1
        except AgentExecutionError as e:
            assert "Stream error" in str(e)
            print("   ✅ Stream error wrapped correctly!")
            tests_passed += 1
        except Exception as e:
            print(f"   ❌ Wrong exception type: {type(e).__name__}")
            tests_failed += 1
            
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        tests_failed += 1
        
    # Test 4: Graceful degradation for get_history
    print("\n4. Testing get_history graceful degradation...")
    try:
        agent = MockAgent()
        agent.get_graph = AsyncMock(side_effect=ValueError("History error"))
        
        history = await agent.get_history("user1", "thread1")
        
        assert history == []
        print("   ✅ get_history returns empty list on error!")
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
        print("\n🎉 All tests passed! Agent error handling is working!")
        return 0
    else:
        print(f"\n⚠️  {tests_failed} test(s) failed!")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(test_agent_error_handling()))
