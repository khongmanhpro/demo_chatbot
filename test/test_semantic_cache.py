#!/usr/bin/env python3
"""
Test Semantic Cache
Verify cache initialization, get/set operations, and graceful degradation
"""
import sys
sys.path.insert(0, '.')

import asyncio
from src.knowledge.semantic_cache import get_semantic_cache, SemanticCache
from src.config import config

async def test_semantic_cache():
    print("🧪 Testing Semantic Cache")
    print("=" * 60)
    
    # Test with cache DISABLED (default)
    print("\n## Test 1: Cache disabled (default)")
    print(f"   enable_semantic_cache: {config.enable_semantic_cache}")
    
    cache = await get_semantic_cache()
    
    # Should return None when disabled
    result = await cache.get("test question")
    print(f"   get() returns: {result} (expected: None)")
    
    # Enable cache for testing
    print("\n## Test 2: Enable cache")
    config.enable_semantic_cache = True
    print(f"   enable_semantic_cache: {config.enable_semantic_cache}")
    
    # Test initialization
    print("\n## Test 3: Cache initialization")
    initialized = await cache.initialize()
    print(f"   Initialized: {initialized}")
    
    # Test set
    print("\n## Test 4: Cache set")
    success = await cache.set(
        "Bảo hiểm xe ô tô là gì?",
        "Bảo hiểm xe ô tô là loại bảo hiểm bảo vệ xe hơi..."
    )
    print(f"   Set success: {success}")
    
    # Test exact match get
    print("\n## Test 5: Cache get (exact match)")
    answer = await cache.get("Bảo hiểm xe ô tô là gì?")
    if answer:
        print(f"✅ Cache HIT: {answer[:50]}...")
    else:
        print(f"❌ Cache MISS")
    
    # Test semantic match
    print("\n## Test 6: Cache get (semantic match)")
    answer = await cache.get("Bảo hiểm xe hơi là gì?")  # Similar question
    if answer:
        print(f"✅ Cache HIT (semantic): {answer[:50]}...")
    else:
        print(f"Cache MISS (semantic)")
    
    # Test stats
    print("\n## Test 7: Cache stats")
    stats = cache.get_stats()
    for key, value in stats.items():
        print(f"   {key}: {value}")
    
    # Test health check
    print("\n## Test 8: Health check")
    healthy = await cache.health_check()
    print(f"   Healthy: {healthy}")
    
    # Test graceful degradation (simulate error)
    print("\n## Test 9: Graceful degradation")
    cache._initialized = False  # Simulate initialization failure
    answer = await cache.get("test")
    print(f"   get() on failed cache: {answer} (expected: None)")
    print(f"   System continues normally ✅")
    
    print("\n" + "=" * 60)
    print("✅ All tests complete!")

if __name__ == "__main__":
    asyncio.run(test_semantic_cache())
