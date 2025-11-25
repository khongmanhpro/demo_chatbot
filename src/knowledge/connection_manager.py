"""
ChromaDB Connection Manager
Production-grade connection management with health checks and auto-recovery
"""

import asyncio
import time
from typing import Optional

import chromadb
from chromadb.config import Settings

from src.utils import logger


class ChromaConnectionManager:
    """
    Production-grade ChromaDB connection manager
    
    Features:
    - Auto-reconnect on connection failures
    - Periodic health checks
    - Connection pooling (singleton client)
    - Exponential backoff retry logic
    """
    
    def __init__(self, db_path: str, max_retries: int = 3):
        """
        Initialize connection manager
        
        Args:
            db_path: Path to ChromaDB persistent storage
            max_retries: Maximum connection retry attempts
        """
        self.db_path = db_path
        self.max_retries = max_retries
        self._client: Optional[chromadb.Client] = None
        self._last_health_check: Optional[float] = None
        self._health_check_interval = 60  # seconds
        self._lock = asyncio.Lock()
        self._connection_failures = 0
        
        logger.info(f"ChromaConnectionManager initialized for {db_path}")
        
    async def get_client(self) -> chromadb.Client:
        """
        Get healthy ChromaDB client with auto-reconnect
        
        Returns:
            chromadb.Client: Healthy ChromaDB client
            
        Raises:
            ConnectionError: If unable to establish connection after retries
        """
        async with self._lock:
            # Check if health check is needed
            if self._should_health_check():
                is_healthy = await self._health_check()
                if not is_healthy:
                    logger.warning("Health check failed, recreating ChromaDB client")
                    self._client = None
            
            # Create client if doesn't exist
            if self._client is None:
                self._client = await self._create_client()
            
            return self._client
    
    async def _create_client(self) -> chromadb.Client:
        """
        Create ChromaDB client with retry logic
        
        Returns:
            chromadb.Client: Newly created client
            
        Raises:
            ConnectionError: If all retry attempts fail
        """
        for attempt in range(self.max_retries):
            try:
                logger.info(f"Creating ChromaDB client (attempt {attempt + 1}/{self.max_retries})")
                
                client = chromadb.PersistentClient(
                    path=self.db_path,
                    settings=Settings(
                        anonymized_telemetry=False,
                        allow_reset=False,
                        # Production settings
                        persist_directory=self.db_path
                    )
                )
                
                # Verify connection with heartbeat
                try:
                    client.heartbeat()
                except Exception as hb_error:
                    logger.warning(f"Heartbeat failed on attempt {attempt + 1}: {hb_error}")
                    # Try basic operation instead
                    client.list_collections()
                
                # Success!
                logger.info("ChromaDB client created successfully")
                self._last_health_check = time.time()
                self._connection_failures = 0
                return client
                
            except Exception as e:
                self._connection_failures += 1
                
                if attempt == self.max_retries - 1:
                    error_msg = (
                        f"Failed to connect to ChromaDB after {self.max_retries} attempts. "
                        f"Last error: {str(e)}"
                    )
                    logger.error(error_msg)
                    raise ConnectionError(error_msg) from e
                
                # Exponential backoff
                wait_time = min(2 ** attempt, 10)  # Max 10 seconds
                logger.warning(
                    f"ChromaDB connection attempt {attempt + 1} failed: {e}. "
                    f"Retrying in {wait_time}s..."
                )
                await asyncio.sleep(wait_time)
        
        # Should never reach here due to raise in loop
        raise ConnectionError("Unexpected error in connection creation")
    
    async def _health_check(self) -> bool:
        """
        Check if ChromaDB client is healthy
        
        Returns:
            bool: True if healthy, False otherwise
        """
        if self._client is None:
            return False
        
        try:
            # Try heartbeat first
            try:
                self._client.heartbeat()
            except Exception:
                # Fallback to list_collections if heartbeat not available
                self._client.list_collections()
            
            self._last_health_check = time.time()
            logger.debug("ChromaDB health check passed")
            return True
            
        except Exception as e:
            logger.warning(f"ChromaDB health check failed: {e}")
            return False
    
    def _should_health_check(self) -> bool:
        """
        Determine if health check is needed based on interval
        
        Returns:
            bool: True if health check should run
        """
        if self._last_health_check is None:
            return True
        
        elapsed = time.time() - self._last_health_check
        return elapsed > self._health_check_interval
    
    async def close(self):
        """Cleanup resources and close connection"""
        async with self._lock:
            if self._client is not None:
                logger.info("Closing ChromaDB connection manager")
                # ChromaDB PersistentClient doesn't have explicit close
                # but we clear the reference
                self._client = None
                self._last_health_check = None
    
    def get_stats(self) -> dict:
        """
        Get connection manager statistics
        
        Returns:
            dict: Statistics including health status and failures
        """
        return {
            "connected": self._client is not None,
            "last_health_check": self._last_health_check,
            "health_check_interval": self._health_check_interval,
            "connection_failures": self._connection_failures,
            "db_path": self.db_path,
        }
