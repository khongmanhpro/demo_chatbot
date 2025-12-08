#!/usr/bin/env python3
"""
Test script for thread auto-reset functionality

This script sends multiple messages to trigger thread reset after the configured threshold.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import aiohttp


async def test_thread_reset():
    """Test thread reset by sending messages until threshold is reached"""
    
    # Configuration
    base_url = "http://localhost:8880/api/chat"
    agent_id = "InsuranceAdvisorAgent"
    
    # Get API key from environment
    api_key = os.getenv(f"AGENT_API_KEY_{agent_id.upper()}")
    if not api_key:
        print(f"❌ Error: AGENT_API_KEY_{agent_id.upper()} not found in environment")
        print("Please set the API key in .env file")
        return
    
    # Start with a fresh thread (can be any ID for first message)
    thread_id = f"test-reset-{asyncio.get_event_loop().time()}"
    
    print(f"🧪 Testing thread auto-reset functionality")
    print(f"📋 Agent: {agent_id}")
    print(f"🔑 API Key: {api_key[:10]}...")
    print(f"🆔 Initial thread ID: {thread_id}")
    print(f"📊 Threshold: 15 messages (will reset after message 15)")
    print("=" * 80)
    
    message_count = 0
    reset_detected = False
    new_thread_id = None
    
    async with aiohttp.ClientSession() as session:
        # Send 17 messages to trigger reset
        for i in range(1, 18):
            message_count += 1
            query = f"Test message #{i}: What is motorcycle insurance?"
            
            print(f"\n📨 Sending message {i}/17...")
            print(f"   Thread ID: {thread_id}")
            
            # Prepare request
            payload = {
                "query": query,
                "config": {"thread_id": thread_id},
                "x_api_key": api_key,
            }
            
            try:
                async with session.post(
                    f"{base_url}/public/agent/{agent_id}",
                    json=payload,
                    headers={"Content-Type": "application/json"},
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        print(f"   ❌ Error {response.status}: {error_text}")
                        continue
                    
                    # Read streaming response
                    response_chunks = []
                    async for line in response.content:
                        if line:
                            try:
                                chunk = json.loads(line.decode())
                                response_chunks.append(chunk)
                                
                                # Check for thread_reset status
                                if chunk.get("status") == "thread_reset":
                                    reset_detected = True
                                    new_thread_id = chunk.get("new_thread_id")
                                    old_thread_id = chunk.get("old_thread_id")
                                    message = chunk.get("message")
                                    
                                    print(f"\n🔄 THREAD RESET DETECTED!")
                                    print(f"   📬 Message: {message}")
                                    print(f"   🆔 Old thread: {old_thread_id}")
                                    print(f"   🆔 New thread: {new_thread_id}")
                                    print(f"   📊 Reset triggered after message {i}")
                                    
                                    # Update thread_id for next messages
                                    thread_id = new_thread_id
                                    
                            except json.JSONDecodeError:
                                pass
                    
                    # Get final response
                    final_response = response_chunks[-1] if response_chunks else {}
                    status = final_response.get("status", "unknown")
                    
                    if status == "finished":
                        print(f"   ✅ Message {i} completed successfully")
                    else:
                        print(f"   ⚠️  Message {i} status: {status}")
                    
            except Exception as e:
                print(f"   ❌ Error: {e}")
    
    # Print summary
    print("\n" + "=" * 80)
    print("📊 TEST SUMMARY")
    print("=" * 80)
    print(f"Messages sent: {message_count}")
    print(f"Thread reset detected: {'✅ YES' if reset_detected else '❌ NO'}")
    if reset_detected:
        print(f"New thread ID: {new_thread_id}")
        print(f"\n✅ TEST PASSED: Thread auto-reset working correctly!")
    else:
        print(f"\n❌ TEST FAILED: Thread reset not detected after 17 messages")
        print("   Expected reset after message 15")


if __name__ == "__main__":
    asyncio.run(test_thread_reset())
