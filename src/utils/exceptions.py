"""
Custom Exception Hierarchy for Yuxi-Know Platform

Provides structured, domain-specific exceptions with:
- Error codes for programmatic handling
- Detailed error information
- Recoverability indicators
- Serialization for API responses
"""

from __future__ import annotations

from datetime import datetime
from typing import Any


class YuxiException(Exception):
    """Base exception for all Yuxi-Know errors.
    
    Attributes:
        message: Human-readable error message
        code: Machine-readable error code
        details: Additional error context (dict)
        recoverable: Whether the error can be recovered via retry
        timestamp: When the error occurred
    """
    
    def __init__(
        self,
        message: str,
        code: str | None = None,
        details: dict[str, Any] | None = None,
        recoverable: bool = False,
        status_code: int | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code or self.__class__.__name__.upper()
        self.details = details or {}
        self.recoverable = recoverable
        self.status_code = status_code
        self.timestamp = datetime.utcnow().isoformat()

    
    def to_dict(self) -> dict[str, Any]:
        """Convert exception to dictionary for API responses."""
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
            "recoverable": self.recoverable,
            "timestamp": self.timestamp,
        }
    
    def __str__(self) -> str:
        details_str = f", details={self.details}" if self.details else ""
        return f"{self.code}: {self.message}{details_str}"
    
    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}("
            f"message={self.message!r}, "
            f"code={self.code!r}, "
            f"details={self.details!r}, "
            f"recoverable={self.recoverable!r})"
        )


# =============================================================================
# Agent-related Exceptions
# =============================================================================

class AgentException(YuxiException):
    """Base exception for agent-related errors."""
    pass


class AgentNotFoundError(AgentException):
    """Raised when requested agent does not exist."""
    
    def __init__(self, agent_id: str, **kwargs):
        super().__init__(
            message=f"Agent '{agent_id}' not found",
            code="AGENT_NOT_FOUND",
            details={"agent_id": agent_id},
            recoverable=False,
            **kwargs
        )


class AgentInitializationError(AgentException):
    """Raised when agent fails to initialize."""
    
    def __init__(self, agent_id: str, reason: str, **kwargs):
        super().__init__(
            message=f"Failed to initialize agent '{agent_id}': {reason}",
            code="AGENT_INITIALIZATION_ERROR",
            details={"agent_id": agent_id, "reason": reason},
            recoverable=True,  # Có thể retry
            **kwargs
        )


class AgentExecutionError(AgentException):
    """Raised when agent execution fails."""
    
    def __init__(
        self,
        agent_id: str,
        step: str | None = None,
        reason: str | None = None,
        **kwargs
    ):
        details = {"agent_id": agent_id}
        if step:
            details["step"] = step
        if reason:
            details["reason"] = reason
            
        super().__init__(
            message=f"Agent '{agent_id}' execution failed" + (f" at step '{step}'" if step else ""),
            code="AGENT_EXECUTION_ERROR",
            details=details,
            recoverable=True,
            **kwargs
        )


class ToolExecutionError(AgentException):
    """Raised when agent tool execution fails."""
    
    def __init__(
        self,
        tool_name: str,
        agent_id: str | None = None,
        reason: str | None = None,
        **kwargs
    ):
        details = {"tool_name": tool_name}
        if agent_id:
            details["agent_id"] = agent_id
        if reason:
            details["reason"] = reason
            
        super().__init__(
            message=f"Tool '{tool_name}' execution failed" + (f": {reason}" if reason else ""),
            code="TOOL_EXECUTION_ERROR",
            details=details,
            recoverable=True,
            **kwargs
        )


# =============================================================================
# Knowledge Base Exceptions
# =============================================================================

class KnowledgeBaseException(YuxiException):
    """Base exception for knowledge base errors."""
    pass


class KnowledgeBaseNotFoundError(KnowledgeBaseException):
    """Raised when knowledge base does not exist."""
    
    def __init__(self, db_id: str, **kwargs):
        super().__init__(
            message=f"Knowledge base '{db_id}' not found",
            code="KB_NOT_FOUND",
            details={"db_id": db_id},
            recoverable=False,
            **kwargs
        )


class DocumentProcessingError(KnowledgeBaseException):
    """Raised when document processing fails."""
    
    def __init__(
        self,
        document_path: str,
        reason: str | None = None,
        **kwargs
    ):
        super().__init__(
            message=f"Failed to process document '{document_path}'" + (f": {reason}" if reason else ""),
            code="DOCUMENT_PROCESSING_ERROR",
            details={"document_path": document_path, "reason": reason},
            recoverable=True,
            **kwargs
        )


class QueryError(KnowledgeBaseException):
    """Raised when knowledge base query fails."""
    
    def __init__(
        self,
        db_id: str,
        query: str | None = None,
        reason: str | None = None,
        **kwargs
    ):
        details = {"db_id": db_id}
        if query:
            details["query"] = query[:100]  # Truncate long queries
        if reason:
            details["reason"] = reason
            
        super().__init__(
            message=f"Query failed on knowledge base '{db_id}'" + (f": {reason}" if reason else ""),
            code="QUERY_ERROR",
            details=details,
            recoverable=True,
            **kwargs
        )


class EmbeddingError(KnowledgeBaseException):
    """Raised when embedding generation fails."""
    
    def __init__(
        self,
        text: str | None = None,
        model: str | None = None,
        reason: str | None = None,
        **kwargs
    ):
        details = {}
        if text:
            details["text_preview"] = text[:50]
        if model:
            details["model"] = model
        if reason:
            details["reason"] = reason
            
        super().__init__(
            message=f"Failed to generate embedding" + (f": {reason}" if reason else ""),
            code="EMBEDDING_ERROR",
            details=details,
            recoverable=True,
            **kwargs
        )


# =============================================================================
# Database Exceptions
# =============================================================================

class DatabaseException(YuxiException):
    """Base exception for database errors."""
    pass


class ConnectionError(DatabaseException):
    """Raised when database connection fails."""
    
    def __init__(
        self,
        database: str,
        reason: str | None = None,
        **kwargs
    ):
        super().__init__(
            message=f"Failed to connect to database '{database}'" + (f": {reason}" if reason else ""),
            code="DB_CONNECTION_ERROR",
            details={"database": database, "reason": reason},
            recoverable=True,
            **kwargs
        )


class QueryTimeoutError(DatabaseException):
    """Raised when database query times out."""
    
    def __init__(
        self,
        query: str | None = None,
        timeout: float | None = None,
        **kwargs
    ):
        details = {}
        if query:
            details["query"] = query[:100]
        if timeout:
            details["timeout_seconds"] = timeout
            
        super().__init__(
            message=f"Database query timed out" + (f" after {timeout}s" if timeout else ""),
            code="DB_QUERY_TIMEOUT",
            details=details,
            recoverable=True,
            **kwargs
        )


class TransactionError(DatabaseException):
    """Raised when database transaction fails."""
    
    def __init__(
        self,
        operation: str | None = None,
        reason: str | None = None,
        **kwargs
    ):
        super().__init__(
            message=f"Transaction failed" + (f" during {operation}" if operation else "") + (f": {reason}" if reason else ""),
            code="DB_TRANSACTION_ERROR",
            details={"operation": operation, "reason": reason},
            recoverable=True,
            **kwargs
        )


# =============================================================================
# External Service Exceptions
# =============================================================================

class ExternalServiceException(YuxiException):
    """Base exception for external service errors."""
    pass


class LLMAPIError(ExternalServiceException):
    """Raised when LLM API call fails."""
    
    def __init__(
        self,
        provider: str,
        model: str | None = None,
        reason: str | None = None,
        status_code: int | None = None,
        **kwargs
    ):
        details = {"provider": provider}
        if model:
            details["model"] = model
        if reason:
            details["reason"] = reason
        if status_code:
            details["status_code"] = status_code
            
        super().__init__(
            message=f"LLM API call failed ({provider})" + (f": {reason}" if reason else ""),
            code="LLM_API_ERROR",
            details=details,
            recoverable=True,
            **kwargs
        )


class VectorDBError(ExternalServiceException):
    """Raised when vector database operation fails."""
    
    def __init__(
        self,
        operation: str,
        db_type: str | None = None,
        reason: str | None = None,
        **kwargs
    ):
        details = {"operation": operation}
        if db_type:
            details["db_type"] = db_type
        if reason:
            details["reason"] = reason
            
        super().__init__(
            message=f"Vector DB operation '{operation}' failed" + (f": {reason}" if reason else ""),
            code="VECTOR_DB_ERROR",
            details=details,
            recoverable=True,
            **kwargs
        )


class GraphDBError(ExternalServiceException):
    """Raised when graph database operation fails."""
    
    def __init__(
        self,
        operation: str,
        reason: str | None = None,
        **kwargs
    ):
        super().__init__(
            message=f"Graph DB operation '{operation}' failed" + (f": {reason}" if reason else ""),
            code="GRAPH_DB_ERROR",
            details={"operation": operation, "reason": reason},
            recoverable=True,
            **kwargs
        )


class RateLimitError(ExternalServiceException):
    """Raised when rate limit is exceeded."""
    
    def __init__(
        self,
        service: str,
        retry_after: int | None = None,
        **kwargs
    ):
        details = {"service": service}
        if retry_after:
            details["retry_after_seconds"] = retry_after
            
        super().__init__(
            message=f"Rate limit exceeded for service '{service}'" + (f", retry after {retry_after}s" if retry_after else ""),
            code="RATE_LIMIT_ERROR",
            details=details,
            recoverable=True,
            **kwargs
        )


# =============================================================================
# Validation Exceptions
# =============================================================================

class ValidationException(YuxiException):
    """Base exception for validation errors."""
    
    def __init__(self, message: str, code: str | None = None, **kwargs):
        super().__init__(
            message=message,
            code=code or "VALIDATION_ERROR",
            recoverable=False,  # Validation errors không thể retry
            **kwargs
        )


class InvalidInputError(ValidationException):
    """Raised when input validation fails."""
    
    def __init__(
        self,
        field: str,
        value: Any,
        reason: str | None = None,
    ):
        details = {"field": field, "value": str(value)}
        if reason:
            details["reason"] = reason
            
        super().__init__(
            message=f"Invalid input for field '{field}'" + (f": {reason}" if reason else ""),
            code="INVALID_INPUT",
            details=details,
        )


class MissingParameterError(ValidationException):
    """Raised when a required parameter is missing."""

    def __init__(
        self,
        parameter: str,
        **kwargs
    ):
        super().__init__(
            message=f"Missing required parameter: '{parameter}'",
            code="MISSING_PARAMETER",
            details={"parameter": parameter},
            **kwargs
        )


class TypeMismatchError(ValidationException):
    """Raised when parameter type is incorrect."""
    
    def __init__(
        self,
        parameter: str,
        expected_type: str,
        actual_type: str,
    ):
        super().__init__(
            message=f"Type mismatch for parameter '{parameter}': expected {expected_type}, got {actual_type}",
            code="TYPE_MISMATCH",
            details={
                "parameter": parameter,
                "expected_type": expected_type,
                "actual_type": actual_type
            },
        )


# =============================================================================
# Utility Functions
# =============================================================================

def is_recoverable_error(exception: Exception) -> bool:
    """Check if an exception is recoverable (can be retried).
    
    Args:
        exception: The exception to check
        
    Returns:
        True if the exception is recoverable, False otherwise
    """
    if isinstance(exception, YuxiException):
        return exception.recoverable
    
    # Default: network/timeout errors are recoverable
    recoverable_types = (
        ConnectionError,
        TimeoutError,
        ConnectionResetError,
        ConnectionRefusedError,
    )
    return isinstance(exception, recoverable_types)


def get_error_code(exception: Exception) -> str:
    """Get error code from exception.
    
    Args:
        exception: The exception
        
    Returns:
        Error code string
    """
    if isinstance(exception, YuxiException):
        return exception.code
    return exception.__class__.__name__.upper()


__all__ = [
    # Base
    "YuxiException",
    # Agent
    "AgentException",
    "AgentNotFoundError",
    "AgentInitializationError",
    "AgentExecutionError",
    "ToolExecutionError",
    # Knowledge Base
    "KnowledgeBaseException",
    "KnowledgeBaseNotFoundError",
    "DocumentProcessingError",
    "QueryError",
    "EmbeddingError",
    # Database
    "DatabaseException",
    "ConnectionError",
    "QueryTimeoutError",
    "TransactionError",
    # External Services
    "ExternalServiceException",
    "LLMAPIError",
    "VectorDBError",
    "GraphDBError",
    "RateLimitError",
    # Validation
    "ValidationException",
    "InvalidInputError",
    "MissingParameterError",
    "TypeMismatchError",
    # Utilities
    "is_recoverable_error",
    "get_error_code",
    "ResourceNotFoundError",
]


# =============================================================================
# Generic Exceptions
# =============================================================================

class ResourceNotFoundError(YuxiException):
    """Raised when a requested resource is not found."""
    
    def __init__(
        self,
        resource_type: str,
        resource_id: str | None = None,
        **kwargs
    ):
        details = {"resource_type": resource_type}
        if resource_id:
            details["resource_id"] = resource_id
            
        super().__init__(
            message=f"{resource_type} not found" + (f": {resource_id}" if resource_id else ""),
            code="RESOURCE_NOT_FOUND",
            details=details,
            recoverable=False,
            **kwargs
        )
