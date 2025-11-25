#!/usr/bin/env python3
"""
Test Agent Cache Integration
Verify that InsuranceAdvisorAgent uses the semantic cache
"""
import sys
import os
import asyncio
import time
sys.path.insert(0, os.getcwd())

from src.agents import agent_manager
from src.knowledge.semantic_cache import get_semantic_cache
from src.utils import logger
import logging

# Configure logging to see cache messages
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
    datefmt='%H:%M:%S'
)

async def test_agent_cache():
    print("🧪 Testing Agent Cache Integration")
    print("=" * 60)
    
    # 1. Get Agent
    agent = agent_manager.get_agent("InsuranceAdvisorAgent")
    if not agent:
        print("❌ InsuranceAdvisorAgent not found!")
        return False
    
    print(f"✅ Found agent: {agent.name}")
    
    # 2. Prepare unique query
    timestamp = int(time.time())
    query = f"Bảo hiểm xe ô tô là gì? (Test ID: {timestamp})"
    print(f"\n📝 Query: {query}")
    
    # 3. First pass (Cache MISS expected)
    print("\nPhase 1: First Query (Expect Cache MISS)")
    print("-" * 60)
    
    start_time = time.time()
    response1 = ""
    # Provide thread_id for checkpointer
    context = {"thread_id": f"test-thread-{timestamp}"}
    
    async for msg, _ in agent.stream_messages([query], input_context=context):
        if hasattr(msg, 'content'):
            response1 += msg.content
            print(".", end="", flush=True)
            
    duration1 = time.time() - start_time
    print(f"\n\nResponse 1 ({duration1:.2f}s): {response1[:100]}...")
    
    # 4. Wait a bit for cache to save (fire-and-forget)
    await asyncio.sleep(1)
    
    # 5. Second pass (Cache HIT expected)
    print("\nPhase 2: Second Query (Expect Cache HIT)")
    print("-" * 60)
    
    start_time = time.time()
    response2 = ""
    async for msg, _ in agent.stream_messages([query], input_context=context):
        if hasattr(msg, 'content'):
            response2 += msg.content
            print(".", end="", flush=True)
            
    duration2 = time.time() - start_time
    print(f"\n\nResponse 2 ({duration2:.2f}s): {response2[:100]}...")
    
    # 6. Verification
    print("\n" + "=" * 60)
    print("📊 Verification Results")
    print("=" * 60)
    
    # Check durations
    print(f"Duration 1 (Miss): {duration1:.2f}s")
    print(f"Duration 2 (Hit) : {duration2:.2f}s")
    
    if duration2 < duration1 * 0.5:
        print("✅ Latency check: Significant speedup detected")
    else:
        print("⚠️  Latency check: No significant speedup (might be fast model or cache miss)")
        
    # Check content match
    if response1 == response2:
        print("✅ Content check: Responses match exactly")
    else:
        print("⚠️  Content check: Responses differ (Cache MISS?)")
        print(f"Len 1: {len(response1)}, Len 2: {len(response2)}")
        
    # Check cache stats
    cache = await get_semantic_cache()
    stats = cache.get_stats()
    print(f"\nCache Stats:")
    print(f"Hits: {stats['hits']}")
    print(f"Misses: {stats['misses']}")
    
    return True

if __name__ == "__main__":
    asyncio.run(test_agent_cache())
