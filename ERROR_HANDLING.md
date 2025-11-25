# Error Handling Guide

This document describes the error handling infrastructure implemented in the Yuxi-Know project.

## 1. Exception Hierarchy

We use a structured exception hierarchy rooted at `YuxiException`. All custom exceptions are defined in `src/utils/exceptions.py`.

### Base Exception
`YuxiException` provides:
- `message`: Human-readable error message
- `code`: Machine-readable error code (e.g., `AGENT_NOT_FOUND`)
- `details`: Dictionary of additional context
- `recoverable`: Boolean indicating if the operation can be retried
- `status_code`: HTTP status code (optional)

### Domain Exceptions
- **AgentException**: `AgentNotFoundError`, `AgentExecutionError`, `ToolExecutionError`
- **KnowledgeBaseException**: `KnowledgeBaseNotFoundError`, `DocumentProcessingError`, `QueryError`
- **DatabaseException**: `ConnectionError`, `QueryTimeoutError`, `TransactionError`
- **ExternalServiceException**: `LLMAPIError`, `RateLimitError`
- **ValidationException**: `InvalidInputError`, `MissingParameterError`

### Usage Example
```python
from src.utils.exceptions import AgentNotFoundError

raise AgentNotFoundError(
    agent_id="agent_123",
    details={"user_id": "user_456"}
)
```

## 2. Retry Logic

We provide decorators for automatic retries in `src/utils/retry.py`.

### Decorators
- `@retry_with_backoff`: For synchronous functions
- `@retry_async`: For asynchronous functions

### Strategies
- `ExponentialBackoff`: Wait time increases exponentially (with jitter)
- `LinearBackoff`: Wait time increases linearly
- `FixedDelay`: Constant wait time

### Usage Example
```python
from src.utils.retry import retry_async, ExponentialBackoff
from src.utils.exceptions import ConnectionError

@retry_async(
    max_attempts=3,
    strategy=ExponentialBackoff(base=1.0, max_wait=10.0),
    retry_on=(ConnectionError,)
)
async def connect_to_db():
    # ...
```

## 3. API Error Handling

Global error handlers are registered in `server/main.py` and defined in `server/utils/error_handlers.py`.

### Standardized Response
All errors return a consistent JSON format:
```json
{
  "success": false,
  "error": {
    "code": "AGENT_NOT_FOUND",
    "message": "Agent 'agent_123' not found",
    "details": {
      "agent_id": "agent_123"
    },
    "timestamp": "2023-11-25T10:00:00Z",
    "request_id": "req-abc-123",
    "recoverable": false
  },
  "status_code": 404
}
```

### HTTP Status Codes
- `ValidationException` -> 400
- `*NotFoundError` -> 404
- `RateLimitError` -> 429
- `ExternalServiceException` -> 502
- Others -> 500

## 4. Best Practices

1.  **Use Specific Exceptions**: Always raise the most specific exception available (e.g., `AgentNotFoundError` instead of `AgentException`).
2.  **Include Details**: Pass relevant context in the `details` dictionary.
3.  **Mark Recoverability**: Set `recoverable=True` only if a retry might succeed (e.g., network timeout).
4.  **Let Exceptions Bubble**: In API routes, avoid catching exceptions unless you can handle them. Let the global handler format the response.
5.  **Use Retry for I/O**: Wrap external service calls and DB connections with retry logic.
