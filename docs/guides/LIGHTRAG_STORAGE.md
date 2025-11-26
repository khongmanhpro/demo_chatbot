# LightRAG Storage - Nơi Lưu Trữ Dữ Liệu

## Tổng Quan

Khi bạn đẩy dữ liệu lên LightRAG knowledge base trong dự án này, dữ liệu được lưu trữ ở **3 nơi chính**:

1. **Neo4j** - Knowledge Graph (entities và relationships)
2. **Milvus** - Vector Embeddings (chunks, entities, relationships)
3. **Local JSON Files** - Metadata và Key-Value Storage

## 1. Neo4j - Knowledge Graph Storage

### Vị trí
- **Database**: Neo4j instance (mặc định: `bolt://localhost:7687`)
- **Database Name**: `neo4j` (shared với global graph database)

### Cấu trúc
- **Label**: Mỗi node được đánh dấu bằng `db_id` của knowledge base
  - Ví dụ: `kb_18468869d38bf0383d0236018b3cc9cf`
- **Node Types**: 
  - Entities với các labels như: `concept`, `person`, `organization`, `event`, `location`, `artifact`, etc.
  - Documents với label `Document`
  - Definitions với label `Definition`
- **Relationships**: Các mối quan hệ giữa entities

### Ví dụ Query
```cypher
// Xem tất cả nodes của một knowledge base
MATCH (n:`kb_18468869d38bf0383d0236018b3cc9cf`)
RETURN labels(n), count(n) AS count
ORDER BY count DESC

// Xem sample nodes
MATCH (n:`kb_18468869d38bf0383d0236018b3cc9cf`)
RETURN labels(n), properties(n) AS props
LIMIT 10
```

### Lưu ý
- LightRAG data trong Neo4j **KHÔNG** sử dụng label `Entity` và relationship type `RELATION`
- Data được phân biệt bằng label `db_id` (ví dụ: `kb_18468869d38bf0383d0236018b3cc9cf`)
- Để query qua `GraphDatabase` class, cần data có label `Entity` và relationship `RELATION` (format khác)

## 2. Milvus - Vector Storage

### Vị trí
- **URI**: `http://milvus:19530` (trong Docker) hoặc từ env `MILVUS_URI`
- **Collections**: Mỗi knowledge base tạo 3 collections:

### Collections
1. **`{db_id}_chunks`**
   - Lưu vector embeddings của text chunks
   - Metadata: chunk_id, content, doc_id, etc.

2. **`{db_id}_relationships`**
   - Lưu vector embeddings của relationships
   - Metadata: relationship type, source, target, etc.

3. **`{db_id}_entities`**
   - Lưu vector embeddings của entities
   - Metadata: entity name, type, properties, etc.

### Ví dụ
Với `db_id = "kb_18468869d38bf0383d0236018b3cc9cf"`, sẽ có:
- `kb_18468869d38bf0383d0236018b3cc9cf_chunks`
- `kb_18468869d38bf0383d0236018b3cc9cf_relationships`
- `kb_18468869d38bf0383d0236018b3cc9cf_entities`

## 3. Local JSON Files - Key-Value Storage

### Vị trí
```
saves/knowledge_base_data/lightrag_data/{db_id}/{db_id}/
```

### Files
1. **`kv_store_text_chunks.json`**
   - Metadata của text chunks
   - Key: chunk_id, Value: chunk metadata

2. **`kv_store_entity_chunks.json`**
   - Entity chunks metadata
   - Key: entity_id, Value: entity chunk data

3. **`kv_store_relation_chunks.json`**
   - Relation chunks metadata
   - Key: relation_id, Value: relation chunk data

4. **`kv_store_full_docs.json`**
   - Full document metadata
   - Key: doc_id, Value: document info

5. **`kv_store_full_entities.json`**
   - Full entities data
   - Key: entity_id, Value: complete entity info

6. **`kv_store_full_relations.json`**
   - Full relations data
   - Key: relation_id, Value: complete relation info

7. **`kv_store_doc_status.json`**
   - Document processing status
   - Key: doc_id, Value: status info

8. **`kv_store_llm_response_cache.json`**
   - LLM response cache
   - Key: prompt hash, Value: cached response

### Upload Files
Files được upload sẽ được lưu tại:
```
saves/knowledge_base_data/lightrag_data/{db_id}/uploads/
```

## Cấu Hình LightRAG

Trong code (`src/knowledge/implementations/lightrag.py`), LightRAG được cấu hình:

```python
rag = LightRAG(
    working_dir=working_dir,
    workspace=db_id,
    llm_model_func=self._get_llm_func(llm_info),
    embedding_func=self._get_embedding_func(embed_info),
    vector_storage="MilvusVectorDBStorage",      # → Milvus
    kv_storage="JsonKVStorage",                   # → Local JSON files
    graph_storage="Neo4JStorage",                 # → Neo4j
    doc_status_storage="JsonDocStatusStorage",    # → Local JSON files
    ...
)
```

## Kiểm Tra Data

### 1. Kiểm tra Neo4j
```bash
# Sử dụng script
docker exec api-dev uv run python scripts/check_neo4j_data.py

# Hoặc query trực tiếp trong Neo4j Browser (http://localhost:7474)
MATCH (n:`kb_18468869d38bf0383d0236018b3cc9cf`)
RETURN labels(n), count(n) AS count
ORDER BY count DESC
```

### 2. Kiểm tra Milvus Collections
```python
from pymilvus import connections, utility

connections.connect(alias="test", uri="http://milvus:19530")
collections = utility.list_collections()
print(collections)  # Sẽ thấy các collections {db_id}_chunks, {db_id}_relationships, {db_id}_entities
```

### 3. Kiểm tra Local Files
```bash
# Xem cấu trúc thư mục
ls -la saves/knowledge_base_data/lightrag_data/{db_id}/{db_id}/

# Xem nội dung một file (ví dụ: text chunks)
cat saves/knowledge_base_data/lightrag_data/{db_id}/{db_id}/kv_store_text_chunks.json | head -50
```

## Xóa Data

Khi xóa một LightRAG knowledge base:

1. **Neo4j**: Xóa tất cả nodes có label `{db_id}`
   ```cypher
   MATCH (n:`{db_id}`)
   DETACH DELETE n
   ```

2. **Milvus**: Drop 3 collections
   - `{db_id}_chunks`
   - `{db_id}_relationships`
   - `{db_id}_entities`

3. **Local Files**: Xóa thư mục `saves/knowledge_base_data/lightrag_data/{db_id}/`

## Tóm Tắt

| Storage Type | Location | Purpose | Format |
|--------------|----------|---------|--------|
| **Neo4j** | Neo4j database | Knowledge graph (entities & relationships) | Nodes với label `{db_id}` |
| **Milvus** | Milvus server | Vector embeddings | 3 collections: `{db_id}_chunks`, `{db_id}_relationships`, `{db_id}_entities` |
| **JSON Files** | Local disk | Metadata & KV storage | 8 JSON files trong `{db_id}/{db_id}/` |
| **Upload Files** | Local disk | Original uploaded files | Files trong `{db_id}/uploads/` |

## Lưu Ý Quan Trọng

⚠️ **LightRAG data trong Neo4j KHÔNG tương thích với `GraphDatabase` class**

- `GraphDatabase` tìm nodes với label `Entity` và relationships `RELATION`
- LightRAG tạo nodes với label `{db_id}` và các entity types khác nhau
- Để query LightRAG graph, sử dụng LightRAG API hoặc query Neo4j trực tiếp với label `{db_id}`



