"""
Global Error Handlers for FastAPI

Provides:
- Standardized error response format
- Global exception handlers
- Correlation ID tracking
- Error logging integration
"""

from __future__ import annotations

import traceback
import uuid
from datetime import datetime
from typing import Any

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from src.utils import logger
from src.utils.exceptions import (
    YuxiException,
    ValidationException,
    AgentException,
    KnowledgeBaseException,
    DatabaseException,
    ExternalServiceException,
    get_error_code,
)


class ErrorResponse:
    """Standardized error response format."""
    
    @staticmethod
    def create(
        error_code: str,
        message: str,
        details: dict[str, Any] | None = None,
        request_id: str | None = None,
        recoverable: bool = False,
        status_code: int = 500,
    ) -> dict[str, Any]:
        """Create standardized error response.
        
        Args:
            error_code: Machine-readable error code
            message: Human-readable error message
            details: Additional error context
            request_id: Request correlation ID
            recoverable: Whether error is recoverable
            status_code: HTTP status code
            
        Returns:
            Standardized error response dict
        """
        return {
            "success": False,
            "error": {
                "code": error_code,
                "message": message,
                "details": details or {},
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "request_id": request_id,
                "recoverable": recoverable,
            },
            "status_code": status_code,
        }
    
    @staticmethod
    def from_exception(
        exception: Exception,
        request_id: str | None = None,
        include_traceback: bool = False,
    ) -> dict[str, Any]:
        """Create error response from exception.
        
        Args:
            exception: The exception
            request_id: Request correlation ID
            include_traceback: Whether to include traceback (dev only)
            
        Returns:
            Error response dict
        """
        # Handle YuxiException
        if isinstance(exception, YuxiException):
            response = ErrorResponse.create(
                error_code=exception.code,
                message=exception.message,
                details=exception.details,
                request_id=request_id,
                recoverable=exception.recoverable,
                status_code=ErrorResponse._get_status_code(exception),
            )
        else:
            # Handle generic exceptions
            response = ErrorResponse.create(
                error_code=get_error_code(exception),
                message=str(exception),
                details={},
                request_id=request_id,
                recoverable=False,
                status_code=500,
            )
        
        # Add traceback in development
        if include_traceback:
            response["error"]["traceback"] = traceback.format_exc()
        
        return response
    
    @staticmethod
    def _get_status_code(exception: YuxiException) -> int:
        """Get appropriate HTTP status code for exception."""
        # Check if exception has explicit status code
        if getattr(exception, "status_code", None):
            return exception.status_code
            
        # Validation errors -> 400

        if isinstance(exception, ValidationException):
            return status.HTTP_400_BAD_REQUEST
        
        # Not found errors -> 404
        if "NOT_FOUND" in exception.code:
            return status.HTTP_404_NOT_FOUND
        
        # Rate limit errors -> 429
        if "RATE_LIMIT" in exception.code:
            return status.HTTP_429_TOO_MANY_REQUESTS
        
        # Agent/KB/Database errors -> 500
        if isinstance(exception, (AgentException, KnowledgeBaseException, DatabaseException)):
            return status.HTTP_500_INTERNAL_SERVER_ERROR
        
        # External service errors -> 502
        if isinstance(exception, ExternalServiceException):
            return status.HTTP_502_BAD_GATEWAY
        
        # Default -> 500
        return status.HTTP_500_INTERNAL_SERVER_ERROR


class CorrelationIDMiddleware(BaseHTTPMiddleware):
    """Middleware to add correlation ID to requests."""
    
    async def dispatch(self, request: Request, call_next):
        """Add correlation ID to request and response."""
        # Get or generate correlation ID
        request_id = request.headers.get("X-Request-ID")
        if not request_id:
            request_id = str(uuid.uuid4())
        
        # Store in request state
        request.state.request_id = request_id
        
        # Process request
        response = await call_next(request)
        
        # Add to response headers
        response.headers["X-Request-ID"] = request_id
        
        return response


# Global exception handlers

async def yuxi_exception_handler(request: Request, exc: YuxiException) -> JSONResponse:
    """Handle YuxiException.
    
    Args:
        request: FastAPI request
        exc: YuxiException instance
        
    Returns:
        JSON error response
    """
    request_id = getattr(request.state, "request_id", None)
    
    # Log error
    logger.error(
        f"YuxiException: {exc.code}",
        extra={
            "request_id": request_id,
            "error_code": exc.code,
            "message": exc.message,
            "details": exc.details,
            "recoverable": exc.recoverable,
            "path": request.url.path,
            "method": request.method,
        }
    )
    
    # Create response
    error_response = ErrorResponse.from_exception(exc, request_id=request_id)
    status_code = error_response.pop("status_code")
    
    return JSONResponse(
        status_code=status_code,
        content=error_response,
    )


async def validation_exception_handler(request: Request, exc: ValidationException) -> JSONResponse:
    """Handle ValidationException (400 Bad Request).
    
    Args:
        request: FastAPI request
        exc: ValidationException instance
        
    Returns:
        JSON error response
    """
    request_id = getattr(request.state, "request_id", None)
    
    logger.warning(
        f"Validation error: {exc.message}",
        extra={
            "request_id": request_id,
            "error_code": exc.code,
            "details": exc.details,
            "path": request.url.path,
        }
    )
    
    error_response = ErrorResponse.from_exception(exc, request_id=request_id)
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_response,
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle generic exceptions.
    
    Args:
        request: FastAPI request
        exc: Exception instance
        
    Returns:
        JSON error response
    """
    request_id = getattr(request.state, "request_id", None)
    
    # Log error with traceback
    logger.error(
        f"Unhandled exception: {type(exc).__name__}",
        extra={
            "request_id": request_id,
            "error": str(exc),
            "path": request.url.path,
            "method": request.method,
        },
        exc_info=True,
    )
    
    # Create generic error response
    error_response = ErrorResponse.create(
        error_code="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred",
        details={"error_type": type(exc).__name__},
        request_id=request_id,
        recoverable=False,
        status_code=500,
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response,
    )


from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Handle FastAPI/Starlette HTTP exceptions."""
    request_id = getattr(request.state, "request_id", None)
    
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse.create(
            error_code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
            request_id=request_id,
            status_code=exc.status_code,
        ),
    )

async def request_validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Handle FastAPI request validation errors."""
    request_id = getattr(request.state, "request_id", None)
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=ErrorResponse.create(
            error_code="VALIDATION_ERROR",
            message="Request validation failed",
            details={"errors": exc.errors()},
            request_id=request_id,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        ),
    )

def register_error_handlers(app):
    """Register all error handlers with FastAPI app."""
    # Add correlation ID middleware
    app.add_middleware(CorrelationIDMiddleware)
    
    # Register exception handlers
    app.add_exception_handler(YuxiException, yuxi_exception_handler)
    app.add_exception_handler(ValidationException, validation_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, request_validation_exception_handler)
    app.add_exception_handler(Exception, generic_exception_handler)
    
    logger.info("Error handlers registered successfully")



__all__ = [
    "ErrorResponse",
    "CorrelationIDMiddleware",
    "yuxi_exception_handler",
    "validation_exception_handler",
    "generic_exception_handler",
    "register_error_handlers",
]
