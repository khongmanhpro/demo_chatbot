"""
Retry Logic with Exponential Backoff for Yuxi-Know Platform

Provides:
- Retry decorators for sync and async functions
- Exponential backoff with jitter
- Circuit breaker pattern
- Configurable retry strategies
"""

from __future__ import annotations

import asyncio
import functools
import random
import time
from enum import Enum
from typing import Any, Callable, Type, TypeVar

from src.utils import logger
from src.utils.exceptions import YuxiException, is_recoverable_error

T = TypeVar("T")


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


class RetryStrategy:
    """Base class for retry strategies."""
    
    def get_wait_time(self, attempt: int) -> float:
        """Get wait time for given attempt number.
        
        Args:
            attempt: Current attempt number (0-indexed)
            
        Returns:
            Wait time in seconds
        """
        raise NotImplementedError


class ExponentialBackoff(RetryStrategy):
    """Exponential backoff strategy: wait = base * (2 ^ attempt)."""
    
    def __init__(
        self,
        base: float = 1.0,
        max_wait: float = 60.0,
        jitter: bool = True,
    ):
        """Initialize exponential backoff.
        
        Args:
            base: Base wait time in seconds
            max_wait: Maximum wait time in seconds
            jitter: Whether to add random jitter to prevent thundering herd
        """
        self.base = base
        self.max_wait = max_wait
        self.jitter = jitter
    
    def get_wait_time(self, attempt: int) -> float:
        """Calculate exponential backoff with optional jitter."""
        wait = min(self.base * (2 ** attempt), self.max_wait)
        
        if self.jitter:
            # Add random jitter: 0% to 25% of wait time
            jitter_amount = wait * random.uniform(0, 0.25)
            wait += jitter_amount
        
        return wait


class LinearBackoff(RetryStrategy):
    """Linear backoff strategy: wait = base * attempt."""
    
    def __init__(self, base: float = 1.0, max_wait: float = 30.0):
        self.base = base
        self.max_wait = max_wait
    
    def get_wait_time(self, attempt: int) -> float:
        """Calculate linear backoff."""
        return min(self.base * (attempt + 1), self.max_wait)


class FixedDelay(RetryStrategy):
    """Fixed delay strategy: always wait the same amount."""
    
    def __init__(self, delay: float = 1.0):
        self.delay = delay
    
    def get_wait_time(self, attempt: int) -> float:
        """Return fixed delay."""
        return self.delay


class CircuitBreaker:
    """Circuit breaker pattern implementation.
    
    Prevents cascading failures by stopping requests to failing services.
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        success_threshold: int = 2,
        timeout: float = 60.0,
    ):
        """Initialize circuit breaker.
        
        Args:
            failure_threshold: Number of failures before opening circuit
            success_threshold: Number of successes needed to close circuit
            timeout: Time in seconds before trying half-open state
        """
        self.failure_threshold = failure_threshold
        self.success_threshold = success_threshold
        self.timeout = timeout
        
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: float | None = None
    
    def call(self, func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Execute function through circuit breaker.
        
        Args:
            func: Function to execute
            *args: Positional arguments
            **kwargs: Keyword arguments
            
        Returns:
            Function result
            
        Raises:
            Exception: If circuit is open or function fails
        """
        if self.state == CircuitState.OPEN:
            # Check if timeout has passed
            if (
                self.last_failure_time
                and time.time() - self.last_failure_time >= self.timeout
            ):
                logger.info("Circuit breaker entering HALF_OPEN state")
                self.state = CircuitState.HALF_OPEN
                self.success_count = 0
            else:
                raise Exception("Circuit breaker is OPEN")
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise
    
    async def call_async(
        self,
        func: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """Execute async function through circuit breaker."""
        if self.state == CircuitState.OPEN:
            if (
                self.last_failure_time
                and time.time() - self.last_failure_time >= self.timeout
            ):
                logger.info("Circuit breaker entering HALF_OPEN state")
                self.state = CircuitState.HALF_OPEN
                self.success_count = 0
            else:
                raise Exception("Circuit breaker is OPEN")
        
        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise
    
    def _on_success(self):
        """Handle successful call."""
        self.failure_count = 0
        
        if self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.success_threshold:
                logger.info("Circuit breaker closing (service recovered)")
                self.state = CircuitState.CLOSED
                self.success_count = 0
    
    def _on_failure(self):
        """Handle failed call."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.state == CircuitState.HALF_OPEN:
            logger.warning("Circuit breaker opening (service still failing)")
            self.state = CircuitState.OPEN
            self.failure_count = 0
        elif self.failure_count >= self.failure_threshold:
            logger.warning(
                f"Circuit breaker opening (threshold reached: {self.failure_count})"
            )
            self.state = CircuitState.OPEN


def retry_with_backoff(
    max_attempts: int = 3,
    strategy: RetryStrategy | None = None,
    retry_on: tuple[Type[Exception], ...] | None = None,
    on_retry: Callable[[Exception, int], None] | None = None,
):
    """Decorator to retry function with exponential backoff.
    
    Args:
        max_attempts: Maximum number of attempts (including first try)
        strategy: Retry strategy (default: ExponentialBackoff)
        retry_on: Tuple of exception types to retry on (default: recoverable errors)
        on_retry: Callback function called on each retry (exc, attempt)
        
    Example:
        @retry_with_backoff(max_attempts=3)
        def call_api():
            return requests.get("https://api.example.com")
    """
    if strategy is None:
        strategy = ExponentialBackoff()
    
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception: Exception | None = None
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    # Check if we should retry this exception
                    should_retry = False
                    if retry_on:
                        should_retry = isinstance(e, retry_on)
                    else:
                        should_retry = is_recoverable_error(e)
                    
                    # Don't retry if not recoverable or last attempt
                    if not should_retry or attempt == max_attempts - 1:
                        raise
                    
                    # Calculate wait time
                    wait_time = strategy.get_wait_time(attempt)
                    
                    # Log retry
                    logger.warning(
                        f"Attempt {attempt + 1}/{max_attempts} failed for {func.__name__}: {e}. "
                        f"Retrying in {wait_time:.2f}s..."
                    )
                    
                    # Call retry callback if provided
                    if on_retry:
                        on_retry(e, attempt)
                    
                    # Wait before retry
                    time.sleep(wait_time)
            
            # Should never reach here, but just in case
            if last_exception:
                raise last_exception
            raise Exception("Retry failed without exception")
        
        return wrapper
    return decorator


def retry_async(
    max_attempts: int = 3,
    strategy: RetryStrategy | None = None,
    retry_on: tuple[Type[Exception], ...] | None = None,
    on_retry: Callable[[Exception, int], None] | None = None,
):
    """Async version of retry_with_backoff decorator.
    
    Args:
        max_attempts: Maximum number of attempts
        strategy: Retry strategy
        retry_on: Exception types to retry on
        on_retry: Callback on retry
        
    Example:
        @retry_async(max_attempts=3)
        async def call_api():
            async with httpx.AsyncClient() as client:
                return await client.get("https://api.example.com")
    """
    if strategy is None:
        strategy = ExponentialBackoff()
    
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception: Exception | None = None
            
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    # Check if we should retry
                    should_retry = False
                    if retry_on:
                        should_retry = isinstance(e, retry_on)
                    else:
                        should_retry = is_recoverable_error(e)
                    
                    if not should_retry or attempt == max_attempts - 1:
                        raise
                    
                    wait_time = strategy.get_wait_time(attempt)
                    
                    logger.warning(
                        f"Attempt {attempt + 1}/{max_attempts} failed for {func.__name__}: {e}. "
                        f"Retrying in {wait_time:.2f}s..."
                    )
                    
                    if on_retry:
                        on_retry(e, attempt)
                    
                    await asyncio.sleep(wait_time)
            
            if last_exception:
                raise last_exception
            raise Exception("Retry failed without exception")
        
        return wrapper
    return decorator


# Convenience decorators with common configurations

def retry_on_network_error(max_attempts: int = 3):
    """Retry on network-related errors."""
    return retry_with_backoff(
        max_attempts=max_attempts,
        retry_on=(ConnectionError, TimeoutError, ConnectionResetError),
    )


def retry_on_rate_limit(max_attempts: int = 5):
    """Retry on rate limit errors with longer backoff."""
    from src.utils.exceptions import RateLimitError
    
    return retry_with_backoff(
        max_attempts=max_attempts,
        strategy=ExponentialBackoff(base=2.0, max_wait=120.0),
        retry_on=(RateLimitError,),
    )


def retry_llm_call(max_attempts: int = 3):
    """Retry LLM API calls."""
    from src.utils.exceptions import LLMAPIError
    
    return retry_async(
        max_attempts=max_attempts,
        strategy=ExponentialBackoff(base=1.0, max_wait=30.0),
        retry_on=(LLMAPIError, ConnectionError, TimeoutError),
    )


__all__ = [
    # Strategies
    "RetryStrategy",
    "ExponentialBackoff",
    "LinearBackoff",
    "FixedDelay",
    # Circuit Breaker
    "CircuitBreaker",
    "CircuitState",
    # Decorators
    "retry_with_backoff",
    "retry_async",
    # Convenience
    "retry_on_network_error",
    "retry_on_rate_limit",
    "retry_llm_call",
]
