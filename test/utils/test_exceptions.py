"""
Unit tests for custom exception hierarchy.

Tests:
- Exception initialization
- Serialization to dict
- Error codes
- Recoverability flags
- String representations
"""

from __future__ import annotations

import pytest

from src.utils.exceptions import (
    # Base
    YuxiException,
    # Agent
    AgentException,
    AgentNotFoundError,
    AgentInitializationError,
    AgentExecutionError,
    ToolExecutionError,
    # Knowledge Base
    KnowledgeBaseException,
    KnowledgeBaseNotFoundError,
    DocumentProcessingError,
    QueryError,
    EmbeddingError,
    # Database
    DatabaseException,
    ConnectionError,
    QueryTimeoutError,
    TransactionError,
    # External Services
    ExternalServiceException,
    LLMAPIError,
    VectorDBError,
    GraphDBError,
    RateLimitError,
    # Validation
    ValidationException,
    InvalidInputError,
    MissingParameterError,
    TypeMismatchError,
    # Utilities
    is_recoverable_error,
    get_error_code,
)


class TestYuxiException:
    """Tests for base YuxiException class."""
    
    def test_basic_initialization(self):
        """Test basic exception initialization."""
        exc = YuxiException("Test error")
        assert exc.message == "Test error"
        assert exc.code == "YUXIEXCEPTION"
        assert exc.details == {}
        assert exc.recoverable is False
        assert exc.timestamp is not None
    
    def test_custom_code(self):
        """Test exception with custom error code."""
        exc = YuxiException("Test error", code="CUSTOM_CODE")
        assert exc.code == "CUSTOM_CODE"
    
    def test_with_details(self):
        """Test exception with details."""
        details = {"key": "value", "count": 42}
        exc = YuxiException("Test error", details=details)
        assert exc.details == details
    
    def test_recoverable_flag(self):
        """Test recoverable flag."""
        exc = YuxiException("Test error", recoverable=True)
        assert exc.recoverable is True
    
    def test_to_dict(self):
        """Test serialization to dictionary."""
        exc = YuxiException(
            "Test error",
            code="TEST_CODE",
            details={"key": "value"},
            recoverable=True
        )
        result = exc.to_dict()
        
        assert result["code"] == "TEST_CODE"
        assert result["message"] == "Test error"
        assert result["details"] == {"key": "value"}
        assert result["recoverable"] is True
        assert "timestamp" in result
    
    def test_str_representation(self):
        """Test string representation."""
        exc = YuxiException("Test error", code="TEST_CODE")
        assert str(exc) == "TEST_CODE: Test error"
    
    def test_str_with_details(self):
        """Test string representation with details."""
        exc = YuxiException(
            "Test error",
            code="TEST_CODE",
            details={"key": "value"}
        )
        assert "TEST_CODE: Test error" in str(exc)
        assert "details=" in str(exc)
    
    def test_repr(self):
        """Test repr representation."""
        exc = YuxiException("Test error", code="TEST_CODE")
        repr_str = repr(exc)
        assert "YuxiException" in repr_str
        assert "message='Test error'" in repr_str
        assert "code='TEST_CODE'" in repr_str


class TestAgentExceptions:
    """Tests for agent-related exceptions."""
    
    def test_agent_not_found_error(self):
        """Test AgentNotFoundError."""
        exc = AgentNotFoundError("TestAgent")
        assert exc.code == "AGENT_NOT_FOUND"
        assert "TestAgent" in exc.message
        assert exc.details["agent_id"] == "TestAgent"
        assert exc.recoverable is False
    
    def test_agent_initialization_error(self):
        """Test AgentInitializationError."""
        exc = AgentInitializationError("TestAgent", "Missing config")
        assert exc.code == "AGENT_INITIALIZATION_ERROR"
        assert "TestAgent" in exc.message
        assert "Missing config" in exc.message
        assert exc.details["agent_id"] == "TestAgent"
        assert exc.details["reason"] == "Missing config"
        assert exc.recoverable is True  # Có thể retry
    
    def test_agent_execution_error(self):
        """Test AgentExecutionError."""
        exc = AgentExecutionError("TestAgent", step="tool_call", reason="Timeout")
        assert exc.code == "AGENT_EXECUTION_ERROR"
        assert exc.details["agent_id"] == "TestAgent"
        assert exc.details["step"] == "tool_call"
        assert exc.details["reason"] == "Timeout"
        assert exc.recoverable is True
    
    def test_tool_execution_error(self):
        """Test ToolExecutionError."""
        exc = ToolExecutionError("search_tool", agent_id="TestAgent", reason="API error")
        assert exc.code == "TOOL_EXECUTION_ERROR"
        assert "search_tool" in exc.message
        assert exc.details["tool_name"] == "search_tool"
        assert exc.details["agent_id"] == "TestAgent"
        assert exc.recoverable is True


class TestKnowledgeBaseExceptions:
    """Tests for knowledge base exceptions."""
    
    def test_kb_not_found_error(self):
        """Test KnowledgeBaseNotFoundError."""
        exc = KnowledgeBaseNotFoundError("kb_123")
        assert exc.code == "KB_NOT_FOUND"
        assert "kb_123" in exc.message
        assert exc.details["db_id"] == "kb_123"
        assert exc.recoverable is False
    
    def test_document_processing_error(self):
        """Test DocumentProcessingError."""
        exc = DocumentProcessingError("/path/to/doc.pdf", reason="Invalid format")
        assert exc.code == "DOCUMENT_PROCESSING_ERROR"
        assert "/path/to/doc.pdf" in exc.message
        assert exc.details["document_path"] == "/path/to/doc.pdf"
        assert exc.details["reason"] == "Invalid format"
        assert exc.recoverable is True
    
    def test_query_error(self):
        """Test QueryError."""
        exc = QueryError("kb_123", query="test query", reason="Timeout")
        assert exc.code == "QUERY_ERROR"
        assert "kb_123" in exc.message
        assert exc.details["db_id"] == "kb_123"
        assert exc.details["query"] == "test query"
        assert exc.recoverable is True
    
    def test_query_error_truncates_long_query(self):
        """Test that long queries are truncated."""
        long_query = "x" * 200
        exc = QueryError("kb_123", query=long_query)
        assert len(exc.details["query"]) == 100
    
    def test_embedding_error(self):
        """Test EmbeddingError."""
        exc = EmbeddingError(
            text="sample text",
            model="bge-m3",
            reason="API timeout"
        )
        assert exc.code == "EMBEDDING_ERROR"
        assert exc.details["text_preview"] == "sample text"
        assert exc.details["model"] == "bge-m3"
        assert exc.recoverable is True


class TestDatabaseExceptions:
    """Tests for database exceptions."""
    
    def test_connection_error(self):
        """Test ConnectionError."""
        exc = ConnectionError("postgres", reason="Connection refused")
        assert exc.code == "DB_CONNECTION_ERROR"
        assert "postgres" in exc.message
        assert exc.details["database"] == "postgres"
        assert exc.details["reason"] == "Connection refused"
        assert exc.recoverable is True
    
    def test_query_timeout_error(self):
        """Test QueryTimeoutError."""
        exc = QueryTimeoutError(query="SELECT * FROM users", timeout=30.0)
        assert exc.code == "DB_QUERY_TIMEOUT"
        assert "30" in exc.message
        assert exc.details["timeout_seconds"] == 30.0
        assert exc.recoverable is True
    
    def test_transaction_error(self):
        """Test TransactionError."""
        exc = TransactionError(operation="commit", reason="Deadlock")
        assert exc.code == "DB_TRANSACTION_ERROR"
        assert "commit" in exc.message
        assert exc.details["operation"] == "commit"
        assert exc.recoverable is True


class TestExternalServiceExceptions:
    """Tests for external service exceptions."""
    
    def test_llm_api_error(self):
        """Test LLMAPIError."""
        exc = LLMAPIError(
            provider="openai",
            model="gpt-4",
            reason="Rate limit",
            status_code=429
        )
        assert exc.code == "LLM_API_ERROR"
        assert "openai" in exc.message
        assert exc.details["provider"] == "openai"
        assert exc.details["model"] == "gpt-4"
        assert exc.details["status_code"] == 429
        assert exc.recoverable is True
    
    def test_vector_db_error(self):
        """Test VectorDBError."""
        exc = VectorDBError("search", db_type="milvus", reason="Connection lost")
        assert exc.code == "VECTOR_DB_ERROR"
        assert "search" in exc.message
        assert exc.details["operation"] == "search"
        assert exc.details["db_type"] == "milvus"
        assert exc.recoverable is True
    
    def test_graph_db_error(self):
        """Test GraphDBError."""
        exc = GraphDBError("query", reason="Syntax error")
        assert exc.code == "GRAPH_DB_ERROR"
        assert exc.details["operation"] == "query"
        assert exc.recoverable is True
    
    def test_rate_limit_error(self):
        """Test RateLimitError."""
        exc = RateLimitError("api_service", retry_after=60)
        assert exc.code == "RATE_LIMIT_ERROR"
        assert "api_service" in exc.message
        assert exc.details["service"] == "api_service"
        assert exc.details["retry_after_seconds"] == 60
        assert exc.recoverable is True


class TestValidationExceptions:
    """Tests for validation exceptions."""
    
    def test_invalid_input_error(self):
        """Test InvalidInputError."""
        exc = InvalidInputError("email", "invalid@", reason="Invalid format")
        assert exc.code == "INVALID_INPUT"
        assert "email" in exc.message
        assert exc.details["field"] == "email"
        assert exc.details["value"] == "invalid@"
        assert exc.recoverable is False  # Validation errors không retry được
    
    def test_missing_parameter_error(self):
        """Test MissingParameterError."""
        exc = MissingParameterError("api_key")
        assert exc.code == "MISSING_PARAMETER"
        assert "api_key" in exc.message
        assert exc.details["parameter"] == "api_key"
        assert exc.recoverable is False
    
    def test_type_mismatch_error(self):
        """Test TypeMismatchError."""
        exc = TypeMismatchError("count", "int", "str")
        assert exc.code == "TYPE_MISMATCH"
        assert "count" in exc.message
        assert exc.details["parameter"] == "count"
        assert exc.details["expected_type"] == "int"
        assert exc.details["actual_type"] == "str"
        assert exc.recoverable is False


class TestUtilityFunctions:
    """Tests for utility functions."""
    
    def test_is_recoverable_error_with_yuxi_exception(self):
        """Test is_recoverable_error with YuxiException."""
        recoverable_exc = AgentExecutionError("test")
        assert is_recoverable_error(recoverable_exc) is True
        
        non_recoverable_exc = AgentNotFoundError("test")
        assert is_recoverable_error(non_recoverable_exc) is False
    
    def test_is_recoverable_error_with_builtin_exceptions(self):
        """Test is_recoverable_error with built-in exceptions."""
        # Recoverable
        assert is_recoverable_error(ConnectionError()) is True
        assert is_recoverable_error(TimeoutError()) is True
        
        # Non-recoverable
        assert is_recoverable_error(ValueError()) is False
        assert is_recoverable_error(TypeError()) is False
    
    def test_get_error_code_with_yuxi_exception(self):
        """Test get_error_code with YuxiException."""
        exc = AgentNotFoundError("test")
        assert get_error_code(exc) == "AGENT_NOT_FOUND"
    
    def test_get_error_code_with_generic_exception(self):
        """Test get_error_code with generic exception."""
        exc = ValueError("test")
        assert get_error_code(exc) == "VALUEERROR"


class TestExceptionHierarchy:
    """Tests for exception inheritance."""
    
    def test_agent_exception_is_yuxi_exception(self):
        """Test that AgentException inherits from YuxiException."""
        exc = AgentException("test")
        assert isinstance(exc, YuxiException)
        assert isinstance(exc, AgentException)
    
    def test_specific_exceptions_inherit_from_base(self):
        """Test that specific exceptions inherit from their base."""
        exc = AgentNotFoundError("test")
        assert isinstance(exc, AgentException)
        assert isinstance(exc, YuxiException)
        assert isinstance(exc, Exception)
    
    def test_can_catch_by_base_class(self):
        """Test that exceptions can be caught by base class."""
        try:
            raise AgentNotFoundError("test")
        except AgentException:
            pass  # Should catch
        except Exception:
            pytest.fail("Should have been caught by AgentException")
    
    def test_can_catch_by_yuxi_exception(self):
        """Test that all custom exceptions can be caught by YuxiException."""
        exceptions = [
            AgentNotFoundError("test"),
            KnowledgeBaseNotFoundError("test"),
            ConnectionError("test"),
            LLMAPIError("test"),
            InvalidInputError("field", "value"),
        ]
        
        for exc in exceptions:
            try:
                raise exc
            except YuxiException:
                pass  # Should catch all
            except Exception:
                pytest.fail(f"Should have been caught by YuxiException: {exc}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
