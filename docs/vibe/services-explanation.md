# Giải thích các Services trong Yuxi-Know

Tài liệu này giải thích chi tiết nhiệm vụ của từng service trong dự án Yuxi-Know.

---

## 🎯 **api-dev** - Backend API Service

### Nhiệm vụ chính
**Core service** - Xử lý tất cả logic nghiệp vụ và cung cấp REST API cho frontend.

### Chức năng cụ thể

#### 1. **API Endpoints** (Port 5050)
Cung cấp các API routes:

- **`/api/auth/*`** - Xác thực người dùng (login, token, permissions)
- **`/api/chat/*`** - Chat với agents, lịch sử hội thoại
- **`/api/knowledge/*`** - Quản lý knowledge base (tạo, upload files, search)
- **`/api/graph/*`** - Quản lý knowledge graph (Neo4j operations)
- **`/api/dashboard/*`** - Thống kê, analytics
- **`/api/mindmap/*`** - Tạo và quản lý mind maps
- **`/api/system/*`** - Cấu hình hệ thống, health check
- **`/api/tasks/*`** - Background tasks

#### 2. **Agent System**
- Xử lý chat với các agents (ChatbotAgent, DeepAgent, MiniAgent, Reporter)
- Quản lý conversation history
- Tool calling và MCP (Model Context Protocol) integration
- Streaming responses

#### 3. **Knowledge Base Management**
- Upload và xử lý documents (PDF, Word, images)
- Chunking và embedding documents
- Vector search trong Milvus/Chroma
- Knowledge graph operations với Neo4j

#### 4. **Document Processing**
- Parse documents (MinerU, PaddleX, RapidOCR)
- Convert to Markdown
- Extract images và upload lên MinIO

#### 5. **Model Management**
- Kết nối với các LLM providers (SiliconFlow, OpenAI, etc.)
- Embedding models
- Reranker models
- Web search (Tavily)

### Công nghệ
- **Framework**: FastAPI + Python 3.12+
- **Command**: `uvicorn server.main:app --host 0.0.0.0 --port 5050 --reload`
- **Hot Reload**: Tự động reload khi code thay đổi

### Dependencies
- Phụ thuộc vào: `milvus`, `minio` (phải healthy trước khi start)
- Kết nối đến: Neo4j (external), Milvus, MinIO

---

## 🌐 **web-dev** - Frontend Web Service

### Nhiệm vụ chính
**User Interface** - Giao diện web cho người dùng tương tác với hệ thống.

### Chức năng cụ thể

#### 1. **Web Application** (Port 5173)
- Vue.js 3 SPA (Single Page Application)
- Ant Design Vue components
- Responsive UI

#### 2. **Các trang chính**
- **Login/Register** - Xác thực người dùng
- **Dashboard** - Tổng quan hệ thống, thống kê
- **Chat Interface** - Chat với agents
- **Knowledge Base** - Quản lý knowledge bases, upload files
- **Knowledge Graph** - Visualize và query graph
- **Settings** - Cấu hình models, agents
- **Mind Map** - Tạo và xem mind maps

#### 3. **API Integration**
- Gọi API từ `api-dev` service
- Real-time updates (WebSocket/SSE cho streaming)
- File upload/download

### Công nghệ
- **Framework**: Vue.js 3 + Vite
- **UI Library**: Ant Design Vue
- **State Management**: Pinia
- **Command**: `pnpm run server` (Vite dev server)
- **Hot Reload**: Tự động reload khi code thay đổi

### Dependencies
- Phụ thuộc vào: `api` service (phải start trước)

---

## 🔍 **milvus** - Vector Database

### Nhiệm vụ chính
**Vector Storage** - Lưu trữ và tìm kiếm embeddings của documents.

### Chức năng cụ thể

#### 1. **Vector Storage**
- Lưu trữ embeddings (vectors) của text chunks
- Mỗi knowledge base có một collection riêng
- Hỗ trợ multiple dimensions (1024, 1536, etc.)

#### 2. **Similarity Search**
- Tìm kiếm documents tương tự dựa trên vector similarity
- Sử dụng cosine similarity
- Index: IVF_FLAT với nlist=1024

#### 3. **Metadata Storage**
- Lưu metadata của mỗi chunk:
  - `id`: Unique identifier
  - `content`: Text content
  - `source`: File source
  - `chunk_id`, `file_id`, `chunk_index`
  - `embedding`: Vector representation

### Công nghệ
- **Database**: Milvus v2.5.6 (standalone mode)
- **Port**: 19530 (gRPC), 9091 (HTTP health check)
- **Storage**: Sử dụng MinIO để lưu vector data

### Dependencies
- Phụ thuộc vào: `etcd` (metadata), `minio` (object storage)
- Được sử dụng bởi: `api-dev` để lưu/search vectors

### Use Cases
- RAG (Retrieval Augmented Generation) - Tìm documents liên quan để context cho LLM
- Semantic search - Tìm kiếm theo ý nghĩa, không chỉ keyword
- Knowledge base queries

---

## 💾 **milvus-minio** - Object Storage

### Nhiệm vụ chính
**File Storage** - Lưu trữ files (PDFs, images, documents) và vector data của Milvus.

### Chức năng cụ thể

#### 1. **File Storage cho Milvus**
- Lưu trữ vector data và indexes của Milvus
- Persistent storage cho vector database

#### 2. **Application File Storage**
Lưu trữ các loại files:

- **`kb-images`** bucket:
  - Hình ảnh từ documents (PDF images, screenshots)
  - Public access để hiển thị trong web

- **`generated-images`** bucket:
  - Images được generate bởi agents
  - Public access

- **`avatar`** bucket:
  - User avatars
  - Public access

- **Other buckets**:
  - Uploaded documents
  - Processed files

#### 3. **S3-Compatible API**
- MinIO cung cấp S3-compatible API
- Có thể thay thế bằng AWS S3, Azure Blob, etc.

### Công nghệ
- **Storage**: MinIO (S3-compatible object storage)
- **Port**: 9000 (API), 9001 (Console UI)
- **Access**: minioadmin/minioadmin (default)

### Dependencies
- Được sử dụng bởi: `milvus` (vector storage), `api-dev` (file uploads)

### Use Cases
- Upload documents lên knowledge base
- Lưu images từ PDFs
- Store generated content
- Backup và persistent storage

---

## 🔧 **milvus-etcd-dev** - Metadata Store

### Nhiệm vụ chính
**Metadata Storage** - Lưu trữ metadata và coordination cho Milvus.

### Chức năng cụ thể

#### 1. **Milvus Metadata**
- Lưu trữ metadata của Milvus collections
- Schema definitions
- Index configurations
- Collection states

#### 2. **Service Discovery**
- Service registration và discovery
- Coordination giữa các Milvus components

#### 3. **Configuration Storage**
- Milvus configuration
- Cluster state (nếu dùng distributed mode)

### Công nghệ
- **Database**: etcd v3.5.5 (distributed key-value store)
- **Port**: 2379 (internal, không expose ra ngoài)
- **Storage**: Persistent trong `./docker/volumes/milvus/etcd`

### Dependencies
- Được sử dụng bởi: `milvus` (bắt buộc)
- Không được truy cập trực tiếp bởi application

### Lưu ý
- **Internal service** - Chỉ Milvus sử dụng
- Không cần cấu hình thêm
- Quan trọng cho Milvus hoạt động đúng

---

## 🔄 Luồng hoạt động giữa các Services

### 1. **User uploads document**

```
User (Browser)
  ↓
web-dev (Frontend)
  ↓ POST /api/knowledge/{kb_type}/database/{db_id}/file
api-dev (Backend)
  ↓
  ├─> Parse document (MinerU/PaddleX/RapidOCR)
  ├─> Convert to Markdown
  ├─> Extract images
  │   └─> Upload images to milvus-minio
  ├─> Split into chunks
  ├─> Generate embeddings
  │   └─> Call LLM API (SiliconFlow/OpenAI)
  ├─> Store vectors
  │   └─> milvus (vector storage)
  │       └─> milvus-etcd-dev (metadata)
  │       └─> milvus-minio (vector data)
  └─> Store knowledge graph
      └─> Neo4j (external server)
```

### 2. **User chats with agent**

```
User (Browser)
  ↓
web-dev (Frontend)
  ↓ POST /api/chat/agent/{agent_id}
api-dev (Backend)
  ↓
  ├─> Get conversation history
  ├─> Process user message
  ├─> Agent decides to use tools
  │   ├─> Knowledge search
  │   │   └─> Query milvus (vector search)
  │   │       └─> Get relevant documents
  │   ├─> Web search (if enabled)
  │   │   └─> Call Tavily API
  │   └─> Knowledge graph query
  │       └─> Query Neo4j
  ├─> Generate response with LLM
  │   └─> Call LLM API (SiliconFlow/OpenAI)
  └─> Stream response back
      └─> web-dev displays in real-time
```

### 3. **Vector search flow**

```
User query: "What is machine learning?"
  ↓
api-dev receives query
  ↓
Generate embedding for query
  └─> Call embedding model API
  ↓
Search in milvus
  ├─> milvus-etcd-dev: Get collection metadata
  ├─> milvus: Vector similarity search
  │   └─> milvus-minio: Read vector data
  └─> Return top-k similar chunks
  ↓
api-dev formats results
  ↓
Return to user
```

---

## 📊 Tóm tắt Services

| Service | Port | Nhiệm vụ | Dependencies | Used By |
|---------|------|----------|--------------|---------|
| **api-dev** | 5050 | Backend API, Business Logic | milvus, minio | web-dev, users |
| **web-dev** | 5173 | Frontend UI | api | users |
| **milvus** | 19530 | Vector Database | etcd, minio | api-dev |
| **milvus-minio** | 9000/9001 | Object Storage | - | milvus, api-dev |
| **milvus-etcd-dev** | 2379 | Metadata Store | - | milvus |

---

## 🔍 Kiểm tra Services

### Health Checks

```bash
# API Health
curl http://localhost:5050/api/system/health

# Web UI
curl http://localhost:5173

# Milvus Health
curl http://localhost:9091/healthz

# MinIO Health
curl http://localhost:9000/minio/health/live
```

### Logs

```bash
# API logs
docker logs api-dev -f

# Web logs
docker logs web-dev -f

# Milvus logs
docker logs milvus -f

# MinIO logs
docker logs milvus-minio -f
```

---

## 💡 Lưu ý quan trọng

1. **Service Order**: 
   - etcd và minio phải start trước
   - milvus phụ thuộc vào etcd và minio
   - api-dev phụ thuộc vào milvus và minio
   - web-dev phụ thuộc vào api-dev

2. **Data Persistence**:
   - Tất cả data được lưu trong `./docker/volumes/`
   - Xóa volumes sẽ mất data!

3. **Network**:
   - Tất cả services trong cùng network `app-network`
   - Có thể giao tiếp qua service names (milvus, minio, etc.)

4. **External Services**:
   - Neo4j: External server (31.97.222.53:7777)
   - LLM APIs: External (SiliconFlow, OpenAI, etc.)

---

*Tài liệu được tạo: 2025-11-23*




