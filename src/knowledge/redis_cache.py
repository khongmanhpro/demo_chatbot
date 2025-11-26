"""
Redis-based Semantic Cache - Production grade, scalable, persistent
"""
import hashlib
import json
from datetime import timedelta
from typing import Optional, Dict, Any
import redis.asyncio as redis
from src.config import config
from src.utils import logger


class RedisSemanticCache:
    """
    Redis cache với semantic search fallback
    - Persistent: Lưu trên disk, không mất khi restart
    - Scalable: Dễ scale horizontal
    - Manageable: Redis CLI/GUI tools
    """
    
    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/1",
        ttl_hours: int = 0,  # 0 = Vô thời hạn (persistent forever)
        key_prefix: str = "agent_cache:"
    ):
        self.redis_url = redis_url
        self.ttl_seconds = ttl_hours * 3600 if ttl_hours > 0 else 0
        self.key_prefix = key_prefix
        self._client: Optional[redis.Redis] = None
        
    async def initialize(self) -> bool:
        """Kết nối Redis"""
        try:
            self._client = await redis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=5
            )
            await self._client.ping()
            logger.info(f"Redis cache initialized: {self.redis_url}")
            return True
        except Exception as e:
            logger.error(f"Redis cache init failed: {e}")
            return False
    
    async def get(self, query: str, metadata_filter: Optional[Dict] = None, user_id: Optional[str] = None) -> Optional[str]:
        """Lấy cache"""
        if not self._client:
            await self.initialize()
        
        try:
            # Tạo cache key (thêm user_id nếu cần cache riêng)
            key_content = query
            if metadata_filter:
                key_content += json.dumps(metadata_filter, sort_keys=True)
            # Nếu muốn cache riêng từng user, uncomment dòng dưới:
            # if user_id:
            #     key_content = f"{user_id}:{key_content}"
            cache_key = self.key_prefix + hashlib.md5(key_content.encode()).hexdigest()
            
            # Lấy từ Redis
            cached = await self._client.get(cache_key)
            if cached:
                logger.info(f"✅ Redis Cache HIT: {query[:50]}...")
                return cached
            return None
        except Exception as e:
            logger.warning(f"Redis cache get error: {e}")
            return None
    
    async def set(self, query: str, answer: str, metadata: Optional[Dict] = None, user_id: Optional[str] = None) -> bool:
        """Lưu cache"""
        if not self._client:
            await self.initialize()
        
        try:
            key_content = query
            if metadata:
                key_content += json.dumps(metadata, sort_keys=True)
            # Nếu muốn cache riêng từng user, uncomment dòng dưới:
            # if user_id:
            #     key_content = f"{user_id}:{key_content}"
            cache_key = self.key_prefix + hashlib.md5(key_content.encode()).hexdigest()
            
            # Lưu với hoặc không TTL
            if self.ttl_seconds > 0:
                await self._client.setex(cache_key, self.ttl_seconds, answer)
                logger.info(f"💾 Redis cached: {query[:50]}... (TTL: {self.ttl_seconds//3600}h)")
            else:
                await self._client.set(cache_key, answer)
                logger.info(f"💾 Redis cached: {query[:50]}... (Permanent)")
            return True
        except Exception as e:
            logger.warning(f"Redis cache set error: {e}")
            return False
    
    async def clear(self) -> int:
        """Xóa tất cả cache"""
        try:
            keys = await self._client.keys(f"{self.key_prefix}*")
            if keys:
                deleted = await self._client.delete(*keys)
                logger.info(f"Cleared {deleted} cache entries")
                return deleted
            return 0
        except Exception as e:
            logger.error(f"Redis cache clear error: {e}")
            return 0
    
    async def get_stats(self) -> Dict[str, Any]:
        """Lấy thống kê cache"""
        try:
            keys = await self._client.keys(f"{self.key_prefix}*")
            info = await self._client.info("memory")
            return {
                "total_keys": len(keys),
                "memory_used_mb": round(info.get("used_memory", 0) / 1024 / 1024, 2),
                "ttl_hours": self.ttl_seconds // 3600,
            }
        except Exception as e:
            logger.error(f"Redis stats error: {e}")
            return {}


# Global instance
_redis_cache: Optional[RedisSemanticCache] = None


async def get_redis_cache() -> RedisSemanticCache:
    """Lấy Redis cache instance"""
    global _redis_cache
    if _redis_cache is None:
        redis_url = config.__dict__.get("redis_cache_url", "redis://redis:6379/1")
        _redis_cache = RedisSemanticCache(redis_url=redis_url)
        await _redis_cache.initialize()
    return _redis_cache

