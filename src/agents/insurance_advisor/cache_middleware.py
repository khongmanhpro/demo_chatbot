"""
Cache middleware for insurance advisor agent
Provides caching with graceful degradation
"""

from typing import Callable, Any
from src.knowledge.semantic_cache import get_semantic_cache
from src.utils import logger


async def with_semantic_cache(
    query: str,
    generate_func: Callable,
    *args,
    **kwargs
) -> Any:
    """
    Wrapper that adds semantic caching to any generation function
    
    Safety: If cache fails at any point, falls back to normal generation
    
    Args:
        query: User query
        generate_func: Function to call if cache misses
        *args, **kwargs: Arguments for generate_func
        
    Returns:
        Generated answer (from cache or generation)
    """
    # Try cache first (with full error protection)
    try:
        cache = await get_semantic_cache()
        cached_answer = await cache.get(query)
        
        if cached_answer:
            logger.info(f"✅ Cache HIT for query: {query[:50]}...")
            return cached_answer
            
    except Exception as e:
        # Cache failed - log but continue
        logger.warning(f"Cache lookup failed, continuing normally: {e}")
    
    # Cache miss or error - generate normally
    logger.debug(f"Cache MISS for query: {query[:50]}...")
    answer = await generate_func(*args, **kwargs)
    
    # Try to cache result (fire-and-forget, don't block on errors)
    try:
        cache = await get_semantic_cache()
        await cache.set(query, str(answer))
    except Exception as e:
        logger.warning(f"Cache save failed (non-critical): {e}")
    
    return answer
