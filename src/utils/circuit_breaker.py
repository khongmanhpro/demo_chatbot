"""
Circuit Breaker Pattern Implementation
Protects system from cascading failures by temporarily blocking operations when error rate is high
"""

import asyncio
import time
from enum import Enum
from typing import Callable, TypeVar, Optional

from src.utils import logger


class CircuitState(Enum):
    """States of the circuit breaker"""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Blocking all requests
    HALF_OPEN = "half_open"  # Testing if system recovered


T = TypeVar('T')


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is open"""
    pass


class CircuitBreaker:
    """
    Production-grade circuit breaker implementation
    
    Pattern:
    - CLOSED → OPEN (after failure_threshold consecutive failures)
    - OPEN → HALF_OPEN (after recovery_timeout)
    - HALF_OPEN → CLOSED (on success)
    - HALF_OPEN → OPEN (on failure)
    
    Args:
        failure_threshold: Number of failures before opening circuit
        recovery_timeout: Seconds to wait before trying again
        half_open_max_calls: Max calls to allow in half-open state
        expected_exception: Exception type to catch (default: Exception)
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_max_calls: int = 3,
        expected_exception: type = Exception
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls
        self.expected_exception = expected_exception
        
        # State
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[float] = None
        self._half_open_calls = 0
        
        # Thread safety
        self._lock = asyncio.Lock()
        
        logger.info(
            f"CircuitBreaker initialized: threshold={failure_threshold}, "
            f"recovery={recovery_timeout}s"
        )
    
    @property
    def state(self) -> CircuitState:
        """Get current circuit state"""
        return self._state
    
    @property
    def is_closed(self) -> bool:
        """Check if circuit is closed (normal operation)"""
        return self._state == CircuitState.CLOSED
    
    @property
    def is_open(self) -> bool:
        """Check if circuit is open (blocking requests)"""
        return self._state == CircuitState.OPEN
    
    async def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        """
        Execute function with circuit breaker protection
        
        Args:
            func: Function to execute
            *args, **kwargs: Arguments to pass to func
            
        Returns:
            Result of func
            
        Raises:
            CircuitBreakerOpenError: If circuit is open
            Exception: Original exception from func
        """
        async with self._lock:
            await self._check_state()
            
            if self._state == CircuitState.OPEN:
                raise CircuitBreakerOpenError(
                    f"Circuit breaker is OPEN. Waiting for recovery "
                    f"(last failure: {time.time() - self._last_failure_time:.1f}s ago)"
                )
        
        # Execute function
        try:
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = await asyncio.to_thread(func, *args, **kwargs)
            
            # Success!
            await self._on_success()
            return result
            
        except self.expected_exception as e:
            # Expected failure
            await self._on_failure()
            raise e
    
    async def _check_state(self):
        """Check and update circuit state"""
        if self._state == CircuitState.OPEN:
            # Check if recovery timeout passed
            if self._last_failure_time is not None:
                elapsed = time.time() - self._last_failure_time
                if elapsed >= self.recovery_timeout:
                    logger.info(
                        f"Circuit breaker transitioning to HALF_OPEN "
                        f"(after {elapsed:.1f}s)"
                    )
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
    
    async def _on_success(self):
        """Handle successful call"""
        async with self._lock:
            self._failure_count = 0
            
            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                logger.debug(
                    f"Circuit breaker half-open success: "
                    f"{self._success_count}/{self.half_open_max_calls}"
                )
                
                # If enough successes, close circuit
                if self._success_count >= self.half_open_max_calls:
                    logger.info("Circuit breaker transitioning to CLOSED")
                    self._state = CircuitState.CLOSED
                    self._success_count = 0
    
    async def _on_failure(self):
        """Handle failed call"""
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()
            
            if self._state == CircuitState.HALF_OPEN:
                # Immediate fail in half-open state
                logger.warning(
                    f"Circuit breaker failed in HALF_OPEN state, "
                    f"reopening circuit"
                )
                self._state = CircuitState.OPEN
                self._success_count = 0
                self._failure_count = 0
                
            elif self._state == CircuitState.CLOSED:
                # Check if should open
                if self._failure_count >= self.failure_threshold:
                    logger.error(
                        f"Circuit breaker OPENING after {self._failure_count} "
                        f"consecutive failures"
                    )
                    self._state = CircuitState.OPEN
    
    def get_stats(self) -> dict:
        """
        Get circuit breaker statistics
        
        Returns:
            dict: Current stats including state, failure count, etc.
        """
        return {
            "state": self._state.value,
            "failure_count": self._failure_count,
            "success_count": self._success_count,
            "last_failure_time": self._last_failure_time,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
        }
    
    async def reset(self):
        """Manually reset circuit breaker to closed state"""
        async with self._lock:
            logger.info("Circuit breaker manually reset to CLOSED")
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._success_count = 0
            self._last_failure_time = None
            self._half_open_calls = 0
