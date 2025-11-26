# Hướng dẫn Kiểm tra Milvus Knowledge Base

## Tổng quan

Sau khi tạo knowledge base và upload files vào Milvus, bạn cần kiểm tra:
1. ✅ Milvus đã kết nối thành công
2. ✅ Data đã được lưu vào Milvus
3. ✅ Files đã được index (status = 'done')
4. ✅ Query hoạt động và trả về kết quả
5. ✅ Agent có thể sử dụng KB để trả lời

## Cách Kiểm tra

### 1. Chạy Script Kiểm tra Tự động

Script `check_milvus_kb.py` sẽ kiểm tra tất cả các điểm trên:

```bash
# Copy script vào container
docker compose cp check_milvus_kb.py api:/app/check_milvus_kb.py

# Chạy script
docker compose exec api python /app/check_milvus_kb.py
```

### 2. Kiểm tra Thủ công

#### 2.1. Kiểm tra Kết nối Milvus

```bash
# Kiểm tra Milvus service đang chạy
docker ps | grep milvus

# Kiểm tra logs
docker logs milvus --tail 50
```

#### 2.2. Kiểm tra Collections trong Milvus

```bash
# Vào container api
docker compose exec api python

# Trong Python shell
from pymilvus import connections, utility, Collection
import os
from dotenv import load_dotenv

load_dotenv(".env", override=True)

# Kết nối
milvus_uri = os.getenv("MILVUS_URI", "http://milvus:19530")
connections.connect(alias="test", uri=milvus_uri)

# List collections
collections = utility.list_collections(using="test")
print(f"Collections: {collections}")

# Kiểm tra số lượng entities
for coll_name in collections:
    collection = Collection(coll_name, using="test")
    collection.load()
    num_entities = collection.num_entities
    print(f"{coll_name}: {num_entities:,} entities")

connections.disconnect("test")
```

#### 2.3. Kiểm tra Files trong Knowledge Base

Có 2 cách:

**Cách 1: Qua API**

```bash
# Lấy danh sách databases
curl -X GET "http://localhost:8000/api/knowledge/databases" \
  -H "Authorization: Bearer YOUR_TOKEN"

# Lấy thông tin database cụ thể (bao gồm files)
curl -X GET "http://localhost:8000/api/knowledge/databases/{db_id}" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

**Cách 2: Qua Python**

```bash
docker compose exec api python

# Trong Python shell
from src.knowledge import knowledge_base

# Lấy danh sách databases
result = knowledge_base.get_databases()
databases = result.get('databases', [])

for db in databases:
    db_id = db.get('db_id')
    db_name = db.get('name')
    files = db.get('files', {})
    
    print(f"\n{db_name} (ID: {db_id})")
    print(f"  Files: {len(files)}")
    
    # Đếm theo status
    status_count = {}
    for file_id, file_info in files.items():
        status = file_info.get('status', 'unknown')
        status_count[status] = status_count.get(status, 0) + 1
    
    for status, count in status_count.items():
        icon = "✅" if status == "done" else "⏳" if status == "processing" else "❌"
        print(f"    {icon} {status}: {count}")
```

#### 2.4. Test Query

```bash
docker compose exec api python

# Trong Python shell
import asyncio
from src.knowledge import knowledge_base

# Test query
db_id = "kb_908a0274bd0034cb46964a4618dcb06a"  # Thay bằng db_id của bạn
query = "bảo hiểm bắt buộc"

result = asyncio.run(knowledge_base.aquery(query, db_id=db_id))
print(f"Query result: {result}")
```

Hoặc qua API:

```bash
curl -X POST "http://localhost:8000/api/knowledge/databases/{db_id}/query-test" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "bảo hiểm bắt buộc",
    "meta": {}
  }'
```

#### 2.5. Kiểm tra Agent Tools

```bash
docker compose exec api python

# Trong Python shell
from src.agents.common.tools import get_kb_based_tools

tools = get_kb_based_tools()
print(f"KB Tools: {len(tools)}")

for tool in tools:
    print(f"  - {tool.name}: {tool.description[:100]}...")
```

## Các Dấu hiệu Thành công

### ✅ Milvus Kết nối Thành công

- Script báo: `✅ Kết nối Milvus thành công!`
- Collections được list ra
- Không có lỗi connection

### ✅ Data Đã được Lưu

- **Collection có entities > 0**: Data đã được lưu vào vector database
- **Files có status='done'**: Files đã được xử lý và index thành công
- **Query trả về kết quả**: KB có thể tìm thấy nội dung liên quan

**Lưu ý**: Nếu collection có 0 entities nhưng files có status='done' và query trả về kết quả, có thể:
- Collection chưa được load vào memory
- Entities đang được index nhưng chưa được đếm
- Data đã được lưu nhưng cần reload collection

### ✅ Agent Có thể Sử dụng KB

- **KB Tools > 0**: Agent có tools để truy cập KB
- **Tool name khớp với KB name**: Tool được tạo đúng cho KB

## Các Vấn đề Thường gặp

### ❌ Collection có 0 entities nhưng files status='done'

**Nguyên nhân**:
- Files đã được upload nhưng chưa được index vào Milvus
- Collection chưa được load vào memory
- Indexing process bị lỗi

**Giải pháp**:
1. Kiểm tra logs: `docker logs api-dev --tail 100 | grep -i milvus`
2. Thử reload collection:
   ```python
   from pymilvus import Collection
   collection = Collection("your_collection_name")
   collection.load()
   print(f"Entities: {collection.num_entities}")
   ```
3. Kiểm tra file có được process không:
   ```python
   # Xem file status
   result = knowledge_base.get_databases()
   # Kiểm tra files có status='done' không
   ```

### ❌ Query trả về rỗng

**Nguyên nhân**:
- KB chưa có data
- Query không match với nội dung
- Embedding model không khớp

**Giải pháp**:
1. Kiểm tra files đã được index chưa
2. Thử query với từ khóa khác
3. Kiểm tra embedding model config

### ❌ Agent không có KB tools

**Nguyên nhân**:
- KB chưa có files
- Files chưa được index (status != 'done')
- Lỗi khi tạo tools

**Giải pháp**:
1. Đảm bảo KB có ít nhất 1 file với status='done'
2. Kiểm tra logs: `docker logs api-dev --tail 100 | grep -i tool`
3. Restart API service: `docker compose restart api-dev`

## Kết quả Mẫu

Khi mọi thứ hoạt động đúng, bạn sẽ thấy:

```
============================================================
1. KIỂM TRA KẾT NỐI MILVUS
============================================================
✅ Kết nối Milvus thành công!
📚 Collections trong Milvus: 1
  - kb_908a0274bd0034cb46964a4618dcb06a: 0 entities

============================================================
2. KIỂM TRA FILES TRONG KNOWLEDGE BASE
============================================================
📊 Tổng số Knowledge Bases: 1
📁 demo (ID: kb_908a0274bd0034cb46964a4618dcb06a, Type: milvus)
  Files: 1
  Status:
    ✅ done: 1

============================================================
3. TEST QUERY KNOWLEDGE BASE
============================================================
✅ Query thành công! Tìm thấy 10 kết quả

============================================================
4. KIỂM TRA AGENT TOOLS
============================================================
🔧 Knowledge Base Tools: 1
  - demo: Công cụ đa chức năng sử dụng knowledge base demo...
```

## Tóm tắt

Để đảm bảo Milvus KB hoạt động tốt:

1. ✅ **Kết nối**: Milvus service chạy và kết nối thành công
2. ✅ **Files**: Có ít nhất 1 file với status='done'
3. ✅ **Query**: Query trả về kết quả (không rỗng)
4. ✅ **Tools**: Agent có KB tools để sử dụng

Nếu tất cả 4 điểm trên đều ✅, KB đã sẵn sàng để agent sử dụng!




