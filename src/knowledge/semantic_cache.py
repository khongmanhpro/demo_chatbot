"""
Production-Grade Semantic Cache
Features: Graceful degradation, health checks, metrics, safety-first design
"""

import asyncio
import hashlib
import time
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import chromadb
from chromadb.config import Settings

from src.config import config
from src.utils import logger


class SemanticCacheError(Exception):
    """Raised when cache operation fails"""
    pass


class SemanticCache:
    """
    Global semantic cache for Q&A pairs
    
    Safety-First Design:
    - All methods catch exceptions and never crash
    - Returns None on errors (graceful degradation)
    - Feature flag controlled (default disabled)
    - Full health monitoring
    - Thread-safe operations
    
    Features:
    - Semantic similarity matching
    - TTL expiration
    - Size limits
    - Performance metrics
    """
    
    def __init__(
        self,
        cache_dir: str = "./saves/cache",
        similarity_threshold: Optional[float] = None,
        ttl_hours: Optional[int] = None,
        max_size: Optional[int] = None
    ):
        """
        Initialize semantic cache
        
        Args:
            cache_dir: Directory to store cache data
            similarity_threshold: Minimum similarity for cache hit (default: from config)
            ttl_hours: Time-to-live for cache entries (default: from config)
            max_size: Maximum number of cached entries (default: from config)
        """
        self.cache_dir = cache_dir
        self.similarity_threshold = similarity_threshold or config.semantic_cache_similarity_threshold
        self.ttl_hours = ttl_hours or config.semantic_cache_ttl_hours
        self.max_size = max_size or config.semantic_cache_max_size
        
        # Stats
        self._hits = 0
        self._misses = 0
        self._errors = 0
        
        # State
        self._initialized = False
        self._client: Optional[chromadb.Client] = None
        self._collection: Optional[Any] = None
        self._lock = asyncio.Lock()
        
        logger.info(
            f"SemanticCache created: threshold={self.similarity_threshold}, "
            f"ttl={self.ttl_hours}h, max={self.max_size}"
        )
    
    async def initialize(self) -> bool:
        """
        Initialize ChromaDB cache collection
        
        Returns:
            bool: True if successful, False otherwise
            
        Safety: Never raises exceptions
        """
        try:
            async with self._lock:
                if self._initialized:
                    return True
                
                import os
                os.makedirs(self.cache_dir, exist_ok=True)
                
                # Initialize ChromaDB client
                self._client = chromadb.PersistentClient(
                    path=self.cache_dir,
                    settings=Settings(anonymized_telemetry=False)
                )
                
                # Get or create cache collection
                try:
                    self._collection = self._client.get_collection("qa_cache")
                    logger.info("Loaded existing semantic cache collection")
                except Exception:
                    # Create new collection
                    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
                    self._collection = self._client.create_collection(
                        name="qa_cache",
                        embedding_function=DefaultEmbeddingFunction(),
                        metadata={"created_at": datetime.utcnow().isoformat()}
                    )
                    logger.info("Created new semantic cache collection")
                
                self._initialized = True
                logger.info("Semantic cache initialized successfully")
                return True
                
        except Exception as e:
            logger.error(f"Failed to initialize semantic cache: {e}")
            self._initialized = False
            return False
    
    async def get(self, question: str, metadata_filter: Optional[Dict[str, Any]] = None) -> Optional[str]:
        """
        Get cached answer for similar question
        
        Uses hybrid strategy:
        1. L1: Exact hash match (fast, 100% precision)
        2. L2: Semantic match (slower, fuzzy matching)
        
        Args:
            question: User question
            metadata_filter: Optional filter for metadata (e.g. {"agent_version": "v1.0"})
            
        Returns:
            Cached answer if found, None otherwise
            
        Safety: Never raises exceptions, returns None on any error
        """
        # Check feature flag
        if not config.enable_semantic_cache:
            return None
        
        try:
            # Ensure initialized
            if not self._initialized:
                await self.initialize()
            
            if not self._initialized:
                return None
            
            # Validate input
            if not question or len(question.strip()) == 0:
                return None
            
            # L1: Try exact hash match first (fast path)
            # ID phải khớp với cách tạo ID trong set() - bao gồm cả metadata
            id_content = question
            if metadata_filter:
                import json
                id_content += json.dumps(metadata_filter, sort_keys=True)
            cache_id = hashlib.md5(id_content.encode()).hexdigest()
            try:
                exact_results = await asyncio.to_thread(
                    self._collection.get,
                    ids=[cache_id],
                    include=["documents", "metadatas"]
                )
                
                if exact_results and exact_results.get("ids") and len(exact_results["ids"]) > 0:
                    # Exact match found!
                    metadata = exact_results["metadatas"][0]
                    
                    # Check metadata filter
                    if metadata_filter:
                        match = True
                        for k, v in metadata_filter.items():
                            if metadata.get(k) != v:
                                match = False
                                break
                        if not match:
                            raise ValueError("Metadata mismatch")

                    cached_at = datetime.fromisoformat(metadata.get("cached_at"))
                    age = datetime.utcnow() - cached_at
                    
                    if age <= timedelta(hours=self.ttl_hours):
                        answer = exact_results["documents"][0]
                        self._hits += 1
                        logger.info(
                            f"Cache HIT (exact): "
                            f"age={age.total_seconds()/3600:.1f}h"
                        )
                        return answer
            except Exception:
                pass  # Fall through to semantic search
            
            # L2: Semantic search (fuzzy match)
            start_time = time.time()
            
            # Prepare query args
            query_args = {
                "query_texts": [question],
                "n_results": 1,
                "include": ["documents", "metadatas", "distances"]
            }
            
            # Add where clause if filter provided
            if metadata_filter:
                query_args["where"] = metadata_filter

            results = await asyncio.to_thread(
                self._collection.query,
                **query_args
            )
            
            # Check if found
            if not results or not results.get("distances") or len(results["distances"][0]) == 0:
                self._misses += 1
                return None
            
            distance = results["distances"][0][0]
            similarity = 1 - distance
            
            # Check similarity threshold
            if similarity < self.similarity_threshold:
                self._misses += 1
                logger.debug(f"Cache miss: similarity={similarity:.3f} < {self.similarity_threshold}")
                return None
            
            # Check TTL
            metadata = results["metadatas"][0][0]
            cached_at = datetime.fromisoformat(metadata.get("cached_at"))
            age = datetime.utcnow() - cached_at
            
            if age > timedelta(hours=self.ttl_hours):
                self._misses += 1
                logger.debug(f"Cache expired: age={age.total_seconds()/3600:.1f}h")
                return None
            
            # Cache HIT (semantic)!
            answer = results["documents"][0][0]
            latency = (time.time() - start_time) * 1000
            
            self._hits += 1
            logger.info(
                f"Cache HIT (semantic): similarity={similarity:.3f}, "
                f"age={age.total_seconds()/3600:.1f}h, "
                f"latency={latency:.1f}ms"
            )
            
            return answer
            
        except Exception as e:
            self._errors += 1
            logger.warning(f"Cache get error (graceful degradation): {e}")
            return None
    
    async def set(self, question: str, answer: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Cache a Q&A pair
        
        Args:
            question: User question
            answer: Generated answer
            metadata: Optional additional metadata
            
        Returns:
            True if cached successfully, False otherwise
            
        Safety: Never raises exceptions
        """
        # Check feature flag
        if not config.enable_semantic_cache:
            return False
        
        try:
            # Ensure initialized
            if not self._initialized:
                await self.initialize()
            
            if not self._initialized:
                return False
            
            # Validate inputs
            if not question or not answer:
                return False
            
            # Check size limit
            count = self._collection.count()
            if count >= self.max_size:
                logger.warning(f"Cache full: {count} >= {self.max_size}, skipping")
                return False
            
            # Generate unique ID
            # Note: We might want to include metadata in hash if we want different versions to coexist
            # But for now, let's keep it simple. If same question, we overwrite or ignore?
            # ChromaDB upserts by ID. If we use same ID for same question, we overwrite.
            # If we want versioning, we should probably include version in ID or just let it overwrite?
            # If we want to support multiple versions of same question, we need different IDs.
            # Let's append metadata hash to ID if metadata exists.
            
            id_content = question
            if metadata:
                import json
                id_content += json.dumps(metadata, sort_keys=True)
                
            cache_id = hashlib.md5(id_content.encode()).hexdigest()
            
            # Prepare metadata
            meta = {
                "question": question[:500],  # Truncate for storage
                "cached_at": datetime.utcnow().isoformat(),
                "answer_length": len(answer)
            }
            if metadata:
                meta.update(metadata)
            
            # Add to cache
            await asyncio.to_thread(
                self._collection.add,
                documents=[answer],
                metadatas=[meta],
                ids=[cache_id]
            )
            
            logger.debug(f"Cached Q&A pair: {question[:50]}...")
            return True
            
        except Exception as e:
            self._errors += 1
            logger.warning(f"Cache set error (graceful degradation): {e}")
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics
        
        Returns:
            dict: Cache stats including hit rate, errors, etc.
        """
        total = self._hits + self._misses
        hit_rate = (self._hits / total * 100) if total > 0 else 0
        
        return {
            "enabled": config.enable_semantic_cache,
            "initialized": self._initialized,
            "hits": self._hits,
            "misses": self._misses,
            "errors": self._errors,
            "total_queries": total,
            "hit_rate_percent": round(hit_rate, 2),
            "similarity_threshold": self.similarity_threshold,
            "ttl_hours": self.ttl_hours,
            "current_size": self._collection.count() if self._initialized else 0,
            "max_size": self.max_size,
        }
    
    async def health_check(self) -> bool:
        """
        Check if cache is healthy
        
        Returns:
            bool: True if healthy, False otherwise
        """
        try:
            if not self._initialized:
                return False
            
            # Try a simple query
            self._collection.count()
            return True
            
        except Exception:
            return False


# Global singleton instance
_semantic_cache: Optional[SemanticCache] = None


async def get_semantic_cache() -> SemanticCache:
    """
    Get global semantic cache instance
    
    Returns:
        SemanticCache: Global cache instance
    """
    global _semantic_cache
    
    if _semantic_cache is None:
        _semantic_cache = SemanticCache()
        await _semantic_cache.initialize()
    
    return _semantic_cache
