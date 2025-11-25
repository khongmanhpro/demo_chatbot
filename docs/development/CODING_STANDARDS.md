# Coding Standards - Tiêu chuẩn Code

## 📋 Tổng quan

Tài liệu này định nghĩa các tiêu chuẩn coding cho dự án Yuxi-Know, đảm bảo code nhất quán, dễ đọc, và dễ maintain.

---

## 🐍 Python Standards

### Type Hints

**Bắt buộc:** Tất cả functions phải có type hints

```python
# ✅ Đúng
async def process_document(file_id: str, db_id: str) -> dict[str, Any]:
    """Xử lý document"""
    pass

# ❌ Sai
async def process_document(file_id, db_id):
    pass
```

### Docstrings

**Bắt buộc:** Tất cả functions, classes phải có docstrings bằng tiếng Việt

```python
# ✅ Đúng
def get_user_by_id(user_id: str) -> User | None:
    """
    Lấy thông tin user theo ID
    
    Args:
        user_id: ID của user cần lấy
    
    Returns:
        User object nếu tìm thấy, None nếu không tìm thấy
    
    Raises:
        DatabaseException: Nếu có lỗi khi truy vấn database
    """
    pass
```

### Error Handling

**Bắt buộc:** Tất cả exceptions phải được handle đúng cách

```python
# ✅ Đúng
try:
    result = await process_data(data)
except ValueError as e:
    logger.error(f"Invalid data: {e}")
    raise ProcessingException(f"Không thể xử lý data: {e}") from e
except Exception as e:
    logger.error(f"Unexpected error: {e}", exc_info=True)
    raise ProcessingException("Lỗi không xác định khi xử lý data") from e

# ❌ Sai
result = await process_data(data)  # Không handle exception
```

### Async/Await

**Bắt buộc:** Sử dụng async/await cho tất cả I/O operations

```python
# ✅ Đúng
async def fetch_data(url: str) -> dict:
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            return await response.json()

# ❌ Sai
def fetch_data(url: str) -> dict:
    response = requests.get(url)
    return response.json()
```

### Logging

**Bắt buộc:** Sử dụng structured logging

```python
# ✅ Đúng
logger.info(
    "Processing document",
    extra={
        "file_id": file_id,
        "db_id": db_id,
        "file_size": file_size,
    }
)

# ❌ Sai
logger.info(f"Processing document {file_id} for db {db_id}")
```

---

## 🎨 Code Organization

### Module Structure

```
src/
├── agents/          # Agent implementations
├── knowledge/       # Knowledge base logic
├── storage/         # Database và storage
├── models/          # LLM models
├── plugins/         # Document processors
└── utils/           # Utilities
```

### Import Order

1. Standard library imports
2. Third-party imports
3. Local application imports

```python
# ✅ Đúng
import asyncio
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.storage.db.manager import get_db
from src.utils import logger

# ❌ Sai
from src.utils import logger
import asyncio
from fastapi import APIRouter
```

### Naming Conventions

- **Functions:** `snake_case`
- **Classes:** `PascalCase`
- **Constants:** `UPPER_SNAKE_CASE`
- **Private:** `_leading_underscore`

```python
# ✅ Đúng
MAX_RETRIES = 3

class DocumentProcessor:
    def __init__(self):
        self._internal_cache = {}
    
    async def process_file(self, file_id: str) -> dict:
        pass

# ❌ Sai
maxRetries = 3

class document_processor:
    def __init__(self):
        self.internalCache = {}
```

---

## 🧪 Testing Standards

### Test Structure

```python
# ✅ Đúng
import pytest
from src.knowledge.manager import KnowledgeBaseManager

class TestKnowledgeBaseManager:
    """Test suite cho KnowledgeBaseManager"""
    
    @pytest.fixture
    async def manager(self):
        """Setup manager instance"""
        manager = KnowledgeBaseManager()
        yield manager
        # Cleanup
    
    async def test_create_database_success(self, manager):
        """Test tạo database thành công"""
        result = await manager.create_database("test_db", "milvus")
        assert result["db_id"] is not None
    
    async def test_create_database_duplicate(self, manager):
        """Test tạo database trùng tên"""
        await manager.create_database("test_db", "milvus")
        with pytest.raises(DuplicateDatabaseError):
            await manager.create_database("test_db", "milvus")
```

### Test Coverage

- **Minimum:** 70% coverage
- **Critical paths:** 100% coverage
- **New features:** Must have tests

---

## 🔒 Security Standards

### Input Validation

**Bắt buộc:** Validate tất cả user inputs

```python
# ✅ Đúng
from pydantic import BaseModel, Field, validator

class CreateDatabaseRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    kb_type: str = Field(..., pattern="^(milvus|chroma|lightrag)$")
    
    @validator('name')
    def validate_name(cls, v):
        if not v.strip():
            raise ValueError("Tên không được rỗng")
        return v.strip()

# ❌ Sai
def create_database(name: str, kb_type: str):
    # Không validate input
    pass
```

### SQL Injection Prevention

**Bắt buộc:** Sử dụng parameterized queries

```python
# ✅ Đúng
cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))

# ❌ Sai
cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")
```

### Secrets Management

**Bắt buộc:** Không hardcode secrets trong code

```python
# ✅ Đúng
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    raise ValueError("OPENAI_API_KEY not set")

# ❌ Sai
api_key = "sk-1234567890abcdef"
```

---

## 📝 Documentation Standards

### Code Comments

- **Why, not what:** Comments giải thích tại sao, không phải làm gì
- **Tiếng Việt:** Tất cả comments bằng tiếng Việt
- **Keep updated:** Comments phải được update khi code thay đổi

```python
# ✅ Đúng
# Sử dụng WAL mode để cải thiện concurrency cho SQLite
# Reference: https://www.sqlite.org/wal.html
conn.execute("PRAGMA journal_mode=WAL")

# ❌ Sai
# Set WAL mode
conn.execute("PRAGMA journal_mode=WAL")
```

### API Documentation

**Bắt buộc:** Tất cả API endpoints phải có documentation

```python
# ✅ Đúng
@router.post("/databases/{db_id}/files")
async def upload_file(
    db_id: str,
    file: UploadFile,
    current_user: User = Depends(get_required_user),
):
    """
    Upload file vào knowledge base
    
    Args:
        db_id: ID của knowledge base
        file: File cần upload
        current_user: User hiện tại (tự động inject)
    
    Returns:
        File metadata với file_id
    
    Raises:
        404: Knowledge base không tồn tại
        403: Không có quyền upload
        400: File không hợp lệ
    """
    pass
```

---

## 🚀 Performance Standards

### Database Queries

- **Avoid N+1 queries:** Sử dụng eager loading
- **Use indexes:** Đảm bảo queries sử dụng indexes
- **Limit results:** Không query quá nhiều records

```python
# ✅ Đúng
# Sử dụng join để tránh N+1 queries
query = session.query(User).join(Conversation).filter(
    Conversation.user_id == user_id
).limit(100)

# ❌ Sai
users = session.query(User).all()
for user in users:
    conversations = session.query(Conversation).filter(
        Conversation.user_id == user.id
    ).all()  # N+1 query problem
```

### Caching

- **Cache expensive operations:** LLM calls, database queries
- **Set TTL:** Không cache vĩnh viễn
- **Invalidate properly:** Clear cache khi data thay đổi

```python
# ✅ Đúng
@cache(ttl=3600)  # Cache 1 giờ
async def get_embeddings(text: str) -> list[float]:
    # Expensive operation
    pass

# ❌ Sai
# Không cache, gọi lại mỗi lần
async def get_embeddings(text: str) -> list[float]:
    pass
```

---

## ✅ Checklist trước khi commit

- [ ] Code passes linting (`make lint`)
- [ ] Code passes formatting (`make format`)
- [ ] All tests pass (`make test`)
- [ ] Type hints đầy đủ
- [ ] Docstrings đầy đủ
- [ ] Error handling đầy đủ
- [ ] Logging structured
- [ ] No hardcoded secrets
- [ ] Input validation
- [ ] Documentation updated

---

## 📚 References

- [PEP 8](https://peps.python.org/pep-0008/)
- [PEP 484](https://peps.python.org/pep-0484/) (Type Hints)
- [PEP 257](https://peps.python.org/pep-0257/) (Docstrings)
- [FastAPI Best Practices](https://fastapi.tiangolo.com/tutorial/)
- [Python Async Best Practices](https://docs.python.org/3/library/asyncio-dev.html)

