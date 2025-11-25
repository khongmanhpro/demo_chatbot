# Implementation Guide - Hướng dẫn Triển khai

## 📋 Tổng quan

Tài liệu này hướng dẫn cách triển khai các improvements trong roadmap một cách đúng đắn và an toàn.

---

## 🎯 Phase 1: Stability & Error Handling

### 1.1 Error Handling Implementation

#### Bước 1: Tạo Exception Classes

```python
# src/utils/exceptions.py

class YuxiException(Exception):
    """Base exception cho Yuxi-Know"""
    
    def __init__(self, message: str, error_code: str = None, details: dict = None):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.details = details or {}
    
    def to_dict(self) -> dict:
        return {
            "error": self.message,
            "error_code": self.error_code,
            "details": self.details,
        }


class AgentException(YuxiException):
    """Exception liên quan đến agents"""
    pass


class KnowledgeBaseException(YuxiException):
    """Exception liên quan đến knowledge base"""
    pass


class DocumentProcessingException(YuxiException):
    """Exception liên quan đến document processing"""
    pass


class DatabaseException(YuxiException):
    """Exception liên quan đến database"""
    pass
```

#### Bước 2: Standardize Error Responses

```python
# server/utils/error_handler.py

from fastapi import Request, status
from fastapi.responses import JSONResponse
from src.utils.exceptions import YuxiException

async def yuxi_exception_handler(request: Request, exc: YuxiException):
    """Handle YuxiException"""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=exc.to_dict(),
    )


# Trong main.py
app.add_exception_handler(YuxiException, yuxi_exception_handler)
```

#### Bước 3: Implement Retry Logic

```python
# src/utils/retry.py

import asyncio
from functools import wraps
from typing import TypeVar, Callable

T = TypeVar('T')

def retry_with_backoff(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
):
    """Retry decorator với exponential backoff"""
    
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            delay = initial_delay
            last_exception = None
            
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        await asyncio.sleep(delay)
                        delay = min(delay * exponential_base, max_delay)
                    else:
                        raise
            
            raise last_exception
        
        return wrapper
    return decorator
```

---

### 1.2 Database Stability Implementation

#### Bước 1: Improve SQLite Connection Management

```python
# src/storage/db/manager.py

class DBManager:
    def __init__(self):
        # Enable WAL mode for better concurrency
        self.engine = create_engine(
            f"sqlite:///{self.db_path}",
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,  # Verify connections before using
            connect_args={
                "check_same_thread": False,
                "timeout": 20.0,
            },
        )
        
        # Enable WAL mode
        with self.engine.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA cache_size=-64000")  # 64MB cache
            conn.commit()
```

#### Bước 2: Create Database Adapter

```python
# src/storage/db/adapter.py

from abc import ABC, abstractmethod

class DatabaseAdapter(ABC):
    """Abstract database adapter"""
    
    @abstractmethod
    async def execute_query(self, query: str, params: dict = None):
        pass
    
    @abstractmethod
    async def execute_transaction(self, operations: list):
        pass


class SQLiteAdapter(DatabaseAdapter):
    """SQLite implementation"""
    pass


class PostgreSQLAdapter(DatabaseAdapter):
    """PostgreSQL implementation"""
    pass


class DatabaseFactory:
    """Factory để tạo database adapter"""
    
    @staticmethod
    def create_adapter(db_type: str) -> DatabaseAdapter:
        if db_type == "sqlite":
            return SQLiteAdapter()
        elif db_type == "postgresql":
            return PostgreSQLAdapter()
        else:
            raise ValueError(f"Unsupported database type: {db_type}")
```

---

### 1.3 Context Window Middleware Improvements

#### Bước 1: Improve Token Estimation

```python
# src/agents/common/middlewares/context_window_middleware.py

try:
    import tiktoken
    HAS_TIKTOKEN = True
except ImportError:
    HAS_TIKTOKEN = False

def estimate_tokens(text: str | list, model: str = "gpt-4") -> int:
    """Ước tính tokens chính xác hơn"""
    if HAS_TIKTOKEN:
        try:
            encoding = tiktoken.encoding_for_model(model)
            if isinstance(text, str):
                return len(encoding.encode(text))
            elif isinstance(text, list):
                total = 0
                for item in text:
                    if isinstance(item, dict) and item.get("type") == "text":
                        total += len(encoding.encode(str(item.get("text", ""))))
                    elif item.get("type") == "image_url":
                        total += 85  # Image tokens
                return total
        except Exception:
            pass
    
    # Fallback to conservative estimation
    return int(len(str(text)) / 3.0)
```

#### Bước 2: Add Comprehensive Tests

```python
# test/unit/test_context_window_middleware.py

import pytest
from src.agents.common.middlewares.context_window_middleware import (
    truncate_messages,
    estimate_tokens,
)

class TestContextWindowMiddleware:
    def test_truncate_messages_preserves_tool_pairs(self):
        """Test đảm bảo ToolMessage luôn đi sau AIMessage"""
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "call_1"}]},
            {"role": "tool", "content": "result", "tool_call_id": "call_1"},
        ]
        
        result = truncate_messages(messages, max_tokens=100)
        
        # Verify tool message follows AI message
        ai_idx = next(i for i, m in enumerate(result) if m.get("role") == "assistant")
        tool_idx = next(i for i, m in enumerate(result) if m.get("role") == "tool")
        assert tool_idx > ai_idx
```

---

## 🎯 Phase 2: Developer Experience

### 2.1 Type Safety Implementation

#### Bước 1: Add Pydantic Models

```python
# server/schemas/knowledge.py

from pydantic import BaseModel, Field, validator

class CreateDatabaseRequest(BaseModel):
    """Request model cho tạo database"""
    name: str = Field(..., min_length=1, max_length=100, description="Tên database")
    kb_type: str = Field(..., pattern="^(milvus|chroma|lightrag)$", description="Loại KB")
    description: str | None = Field(None, max_length=500, description="Mô tả")
    
    @validator('name')
    def validate_name(cls, v):
        if not v.strip():
            raise ValueError("Tên không được rỗng")
        return v.strip()


class DatabaseResponse(BaseModel):
    """Response model cho database"""
    db_id: str
    name: str
    kb_type: str
    created_at: str
    file_count: int = 0
```

#### Bước 2: Use Type Guards

```python
# src/utils/type_guards.py

from typing import TypeGuard

def is_valid_user_id(user_id: str) -> TypeGuard[str]:
    """Type guard để validate user ID"""
    return bool(user_id and len(user_id) > 0 and user_id.isalnum())
```

---

### 2.2 Structured Logging Implementation

#### Bước 1: Setup Structured Logging

```python
# src/utils/logging_config.py

import logging
import json
from datetime import datetime

class StructuredFormatter(logging.Formatter):
    """Formatter cho structured logging"""
    
    def format(self, record):
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add extra fields
        if hasattr(record, "extra"):
            log_data.update(record.extra)
        
        # Add exception info
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data, ensure_ascii=False)


def setup_structured_logger(name: str, level: str = "INFO"):
    """Setup structured logger"""
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())
    logger.addHandler(handler)
    
    return logger
```

#### Bước 2: Add Correlation IDs

```python
# server/middleware/correlation.py

import uuid
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

class CorrelationMiddleware(BaseHTTPMiddleware):
    """Middleware để thêm correlation ID"""
    
    async def dispatch(self, request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request.state.correlation_id = correlation_id
        
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        
        return response
```

---

## 🎯 Phase 3: Scalability

### 3.1 Caching Implementation

#### Bước 1: Setup Redis

```python
# src/utils/cache.py

import redis.asyncio as redis
from typing import Any
import json
from functools import wraps

class CacheManager:
    """Cache manager với Redis"""
    
    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis = redis.from_url(redis_url)
    
    async def get(self, key: str) -> Any | None:
        """Get value from cache"""
        value = await self.redis.get(key)
        if value:
            return json.loads(value)
        return None
    
    async def set(self, key: str, value: Any, ttl: int = 3600):
        """Set value in cache"""
        await self.redis.setex(
            key,
            ttl,
            json.dumps(value, ensure_ascii=False)
        )
    
    async def delete(self, key: str):
        """Delete key from cache"""
        await self.redis.delete(key)


def cache(ttl: int = 3600, key_prefix: str = ""):
    """Cache decorator"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cache_manager = CacheManager()
            
            # Generate cache key
            cache_key = f"{key_prefix}:{func.__name__}:{str(args)}:{str(kwargs)}"
            
            # Try to get from cache
            cached_value = await cache_manager.get(cache_key)
            if cached_value is not None:
                return cached_value
            
            # Execute function
            result = await func(*args, **kwargs)
            
            # Store in cache
            await cache_manager.set(cache_key, result, ttl)
            
            return result
        return wrapper
    return decorator
```

---

## ✅ Testing Strategy

### Unit Tests

```python
# test/unit/test_knowledge_base.py

import pytest
from src.knowledge.manager import KnowledgeBaseManager

@pytest.mark.asyncio
class TestKnowledgeBaseManager:
    async def test_create_database(self):
        manager = KnowledgeBaseManager()
        result = await manager.create_database("test_db", "milvus")
        assert result["db_id"] is not None
```

### Integration Tests

```python
# test/integration/test_agent_flow.py

@pytest.mark.asyncio
async def test_agent_chat_flow():
    """Test complete agent chat flow"""
    # Setup
    agent = ChatbotAgent()
    
    # Execute
    response = await agent.invoke_messages(["Hello"])
    
    # Verify
    assert response is not None
```

---

## 📝 Checklist Implementation

Khi implement mỗi feature:

- [ ] Tạo issue trên GitHub
- [ ] Tạo feature branch
- [ ] Write tests first (TDD)
- [ ] Implement feature
- [ ] Update documentation
- [ ] Code review
- [ ] Merge to main
- [ ] Deploy to staging
- [ ] Monitor và verify
- [ ] Deploy to production

---

**Last Updated:** 2025-01-24

