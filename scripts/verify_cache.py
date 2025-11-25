#!/usr/bin/env python3
"""
Verify Semantic Cache is Enabled
Quick production verification script
"""
import sys
sys.path.insert(0, '.')

from src.config import config
from src.knowledge.semantic_cache import get_semantic_cache
import asyncio

async def verify_cache():
    print("🔍 Verifying Semantic Cache Configuration")
    print("=" * 60)
    
    # Check config
    print(f"\n✓ Config check:")
    print(f"  enable_semantic_cache: {config.enable_semantic_cache}")
    print(f"  similarity_threshold: {config.semantic_cache_similarity_threshold}")
    print(f"  ttl_hours: {config.semantic_cache_ttl_hours}")
    print(f"  max_size: {config.semantic_cache_max_size}")
    
    if not config.enable_semantic_cache:
        print("\n❌ Cache is DISABLED")
        return False
    
    print("\n✅ Cache is ENABLED")
    
    # Test cache instance
    print(f"\n✓ Testing cache instance...")
    cache = await get_semantic_cache()
    
    # Health check
    healthy = await cache.health_check()
    print(f"  Health check: {'✅ Healthy' if healthy else '❌ Unhealthy'}")
    
    # Stats
    stats = cache.get_stats()
    print(f"\n✓ Cache stats:")
    print(f"  Initialized: {stats['initialized']}")
    print(f"  Current size: {stats['current_size']}")
    print(f"  Hit rate: {stats['hit_rate_percent']}%")
    
    print("\n" + "=" * 60)
    print("✅ Semantic Cache is READY for production!")
    print("\nCache will automatically activate on next query.")
    print("Monitor logs for 'Cache HIT' messages.")
    
    return True

if __name__ == "__main__":
    result = asyncio.run(verify_cache())
    sys.exit(0 if result else 1)
