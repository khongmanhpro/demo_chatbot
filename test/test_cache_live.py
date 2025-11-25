#!/usr/bin/env python3
"""
Test Semantic Cache với Real Queries
Simulate user queries và monitor cache behavior
"""
import sys
sys.path.insert(0, '.')

import asyncio
from src.knowledge.semantic_cache import get_semantic_cache
from src.config import config

async def test_cache_with_queries():
    print("🧪 Testing Semantic Cache with Real Queries")
    print("=" * 60)
    
    # Verify cache is enabled
    print(f"\n✓ Cache enabled: {config.enable_semantic_cache}")
    
    if not config.enable_semantic_cache:
        print("❌ Cache is DISABLED! Enable it first.")
        return
    
    cache = await get_semantic_cache()
    
    # Test queries
    test_queries = [
        ("Bảo hiểm xe ô tô là gì?", "Bảo hiểm xe ô tô là loại bảo hiểm bảo vệ tài sản..."),
        ("Bảo hiểm sức khỏe bao gồm gì?", "Bảo hiểm sức khỏe bao gồm chi phí khám chữa bệnh..."),
        ("Phí bảo hiểm xe hơi bao nhiêu?", "Phí bảo hiểm xe hơi dao động từ 1-2% giá trị xe..."),
    ]
    
    print("\n" + "=" * 60)
    print("Phase 1: Thêm queries vào cache (first time = MISS)")
    print("=" * 60)
    
    for i, (question, answer) in enumerate(test_queries, 1):
        print(f"\n[{i}] Query: {question}")
        
        # Try get (should MISS first time)
        cached = await cache.get(question)
        if cached:
            print(f"    ⚠️  Unexpected HIT: {cached[:50]}...")
        else:
            print(f"    ✓ Cache MISS (expected - first time)")
        
        # Add to cache
        success = await cache.set(question, answer)
        if success:
            print(f"    ✓ Cached successfully")
        else:
            print(f"    ❌ Failed to cache")
    
    print("\n" + "=" * 60)
    print("Phase 2: Query lại (should HIT với exact match)")
    print("=" * 60)
    
    for i, (question, _) in enumerate(test_queries, 1):
        print(f"\n[{i}] Query: {question}")
        
        # Try get (should HIT now)
        cached = await cache.get(question)
        if cached:
            print(f"    ✅ Cache HIT: {cached[:50]}...")
        else:
            print(f"    ❌ Cache MISS (unexpected!)")
    
    print("\n" + "=" * 60)
    print("Phase 3: Query với paraphrase (semantic match)")
    print("=" * 60)
    
    paraphrases = [
        "Bảo hiểm xe hơi là gì?",  # Similar to query 1
        "BH sức khỏe gồm những gì?",  # Similar to query 2
    ]
    
    for i, question in enumerate(paraphrases, 1):
        print(f"\n[{i}] Paraphrase: {question}")
        
        cached = await cache.get(question)
        if cached:
            print(f"    ✅ Cache HIT (semantic): {cached[:50]}...")
        else:
            print(f"    ⚠️  Cache MISS (semantic matching needs better embeddings)")
    
    # Final stats
    print("\n" + "=" * 60)
    print("Cache Statistics")
    print("=" * 60)
    
    stats = cache.get_stats()
    print(f"\nTotal queries: {stats['total_queries']}")
    print(f"Hits: {stats['hits']}")
    print(f"Misses: {stats['misses']}")
    print(f"Hit rate: {stats['hit_rate_percent']}%")
    print(f"Cache size: {stats['current_size']}/{stats['max_size']}")
    print(f"Errors: {stats['errors']}")
    
    print("\n✅ Test complete! Check above for 'Cache HIT' messages.")

if __name__ == "__main__":
    asyncio.run(test_cache_with_queries())
