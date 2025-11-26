# Phân tích các biến môi trường trong .env

Tài liệu này giải thích cách các biến trong file `.env` được sử dụng trong dự án Yuxi-Know.

## Cách load biến môi trường

### 1. Entry Point
File `src/__init__.py` là nơi đầu tiên load `.env`:
```python
from dotenv import load_dotenv
load_dotenv(".env", override=True)
```

### 2. Docker Compose
File `docker-compose.yml` cũng load `.env`:
```yaml
env_file:
  - .env
environment:
  - NEO4J_URI=${NEO4J_URI:-bolt://graph:7687}
  # ... các biến khác
```

---

## Phân tích từng nhóm biến

### 📁 **Thư mục và Paths**

#### `MODEL_DIR=./models`
- **Mục đích**: Thư mục chứa các model local (RapidOCR, embedding models, etc.)
- **Sử dụng tại**:
  - `src/config/app.py:205` - Config class đọc để set model directory
  - `src/plugins/rapid_ocr_processor.py:28` - RapidOCR processor tìm model files
- **Docker**: Mount vào container tại `/models` (dòng 19 docker-compose.yml)

#### `SAVE_DIR=./saves`
- **Mục đích**: Thư mục lưu trữ dữ liệu (logs, configs, checkpoints)
- **Sử dụng tại**:
  - `src/config/app.py:126` - Config class set save directory
  - `src/utils/logging_config.py:7` - Tạo log files tại `{SAVE_DIR}/logs/`
  - `src/knowledge/graph.py:27` - Lưu graph database info

---

### 🤖 **Model Provider API Keys**

#### `SILICONFLOW_API_KEY`
- **Mục đích**: API key cho SiliconFlow (model provider chính)
- **Sử dụng tại**:
  - `src/config/static/models.py:76` - Định nghĩa provider config
  - `src/models/chat.py` - Load chat models từ SiliconFlow
  - `src/models/embed.py` - Load embedding models
  - `src/models/rerank.py` - Load reranker models
  - `src/agents/chatbot/tools.py:23` - Gọi API SiliconFlow
- **Quan trọng**: ⚠️ **BẮT BUỘC** - Ít nhất cần 1 model provider

#### `OPENAI_API_KEY` & `OPENAI_API_BASE`
- **Mục đích**: API key cho OpenAI (tùy chọn)
- **Sử dụng tại**:
  - `src/config/static/models.py:52` - Định nghĩa OpenAI provider
  - `src/models/chat.py:92-93` - Load OpenAI chat models
- **Lưu ý**: `OPENAI_API_BASE` cho phép dùng custom endpoint (ví dụ: proxy)

#### `TAVILY_API_KEY`
- **Mục đích**: API key cho Tavily web search service
- **Sử dụng tại**:
  - `src/utils/web_search.py:10` - Khởi tạo TavilyClient
  - `src/config/app.py:227` - Bật tính năng web search
  - `src/agents/deep_agent/graph.py:20` - Deep agent sử dụng web search
- **Tính năng**: Cho phép agent tìm kiếm thông tin trên web

#### Các API keys khác (tùy chọn)
- `ZHIPUAI_API_KEY` - Zhipu AI models
- `DASHSCOPE_API_KEY` - Alibaba Cloud models
- `DEEPSEEK_API_KEY` - DeepSeek models
- `ARK_API_KEY` - Ark models
- `TOGETHER_API_KEY` - Together AI models

---

### 🗄️ **Database Services**

#### Neo4j (Knowledge Graph)

##### `NEO4J_URI=bolt://31.97.222.53:7777`
- **Mục đích**: Địa chỉ kết nối Neo4j server
- **Sử dụng tại**:
  - `src/knowledge/graph.py:37` - Kết nối đến Neo4j database
  - `src/knowledge/implementations/lightrag.py:74` - LightRAG sử dụng Neo4j
- **Format**: `bolt://host:port` hoặc `bolt://host:port/database`

##### `NEO4J_USERNAME=neo4j`
- **Mục đích**: Username để authenticate với Neo4j
- **Sử dụng tại**: `src/knowledge/graph.py:38`

##### `NEO4J_PASSWORD=Khongmanh@2001@`
- **Mục đích**: Password để authenticate với Neo4j
- **Sử dụng tại**: `src/knowledge/graph.py:39`
- **⚠️ Bảo mật**: Không commit password vào git!

#### Milvus (Vector Database)

##### `MILVUS_URI=http://milvus:19530`
- **Mục đích**: Địa chỉ Milvus vector database
- **Sử dụng tại**:
  - `src/knowledge/implementations/milvus.py:44` - MilvusKB class
  - `src/knowledge/implementations/lightrag.py:54` - LightRAG sử dụng Milvus
- **Docker**: Service name `milvus` trong docker-compose

##### `MILVUS_TOKEN=`
- **Mục đích**: Authentication token cho Milvus (nếu có)
- **Sử dụng tại**: `src/knowledge/implementations/milvus.py:43`

#### MinIO (Object Storage)

##### `MINIO_URI=http://milvus-minio:9000`
- **Mục đích**: Địa chỉ MinIO object storage
- **Sử dụng tại**: `src/storage/minio/client.py:40`
- **Chức năng**: Lưu trữ files (PDFs, images, documents)

##### `MINIO_ACCESS_KEY=minioadmin`
##### `MINIO_SECRET_KEY=minioadmin`
- **Mục đích**: Credentials để truy cập MinIO
- **Sử dụng tại**: `src/storage/minio/client.py:41-42`

#### MySQL (Tùy chọn - External)

##### `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_PORT`
- **Mục đích**: Kết nối đến external MySQL database
- **Sử dụng tại**: `src/agents/common/toolkits/mysql/tools.py:29-33`
- **Tính năng**: Agent có thể query MySQL database như một tool

---

### 🔧 **Document Processing Services**

#### `MINERU_OCR_URI=http://mineru:30000` (Đã tắt)
- **Mục đích**: Địa chỉ MinerU OCR service
- **Sử dụng tại**: `src/plugins/mineru_parser.py`
- **Status**: ⚠️ Đã bị comment trong docker-compose.yml

#### `PADDLEX_URI=http://paddlex:8080` (Đã tắt)
- **Mục đích**: Địa chỉ PaddleX OCR service
- **Sử dụng tại**: `src/plugins/paddlex_parser.py`
- **Status**: ⚠️ Đã bị comment trong docker-compose.yml

#### `MINERU_API_KEY=` (Tùy chọn)
- **Mục đích**: API key cho MinerU cloud service
- **Sử dụng tại**: `src/plugins/mineru_official_parser.py`
- **Lưu ý**: Dùng khi không có local MinerU service

---

### ⚙️ **System Configuration**

#### `HOST_IP=`
- **Mục đích**: IP của host machine (dùng trong Docker)
- **Sử dụng tại**: `docker-compose.yml:30`
- **Tùy chọn**: Thường không cần thiết

#### `YUXI_SUPER_ADMIN_NAME=` (Tùy chọn)
#### `YUXI_SUPER_ADMIN_PASSWORD=` (Tùy chọn)
- **Mục đích**: Tạo super admin account khi khởi động
- **Sử dụng tại**: `server/utils/user_utils.py` hoặc migration scripts
- **Lưu ý**: Có thể tạo qua Web UI

---

## Luồng sử dụng biến môi trường

### 1. Khởi động ứng dụng
```
src/__init__.py
  └─> load_dotenv(".env")
      └─> src/config/app.py
          └─> Config._handle_environment()
              ├─> Đọc MODEL_DIR
              ├─> Kiểm tra API keys
              └─> Set enable_web_search nếu có TAVILY_API_KEY
```

### 2. Kết nối databases
```
Application Start
  ├─> src/knowledge/graph.py
  │   └─> GraphDatabase.start()
  │       └─> Đọc NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD
  │
  ├─> src/knowledge/implementations/milvus.py
  │   └─> MilvusKB.__init__()
  │       └─> Đọc MILVUS_URI, MILVUS_TOKEN
  │
  └─> src/storage/minio/client.py
      └─> MinIOClient.__init__()
          └─> Đọc MINIO_URI, MINIO_ACCESS_KEY, MINIO_SECRET_KEY
```

### 3. Load models
```
Model Request
  └─> src/models/chat.py
      └─> load_chat_model()
          └─> Đọc API keys từ os.environ
              ├─> SILICONFLOW_API_KEY
              ├─> OPENAI_API_KEY
              └─> ... các providers khác
```

---

## Cách kiểm tra biến đang được sử dụng

### 1. Tìm trong code
```bash
# Tìm tất cả nơi sử dụng một biến
grep -r "NEO4J_URI" src/

# Tìm cách load biến
grep -r "os.getenv\|os.environ" src/
```

### 2. Kiểm tra logs
```bash
# Xem logs khi khởi động
docker logs api-dev | grep -i "neo4j\|milvus\|minio"
```

### 3. Test kết nối
```bash
# Test Neo4j
python3 test_neo4j_connection.py

# Test MySQL (nếu có)
python3 test/test_mysql_connection.py
```

---

## Checklist cấu hình

### ✅ Bắt buộc
- [ ] `SILICONFLOW_API_KEY` hoặc ít nhất 1 model provider API key
- [ ] `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD` (nếu dùng knowledge graph)
- [ ] `MILVUS_URI` (nếu dùng Milvus)
- [ ] `MINIO_URI`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY` (nếu dùng MinIO)

### ⚙️ Tùy chọn nhưng khuyến nghị
- [ ] `TAVILY_API_KEY` (để bật web search)
- [ ] `MODEL_DIR` (nếu có local models)
- [ ] `SAVE_DIR` (custom save directory)

### 🔒 Bảo mật
- [ ] Không commit `.env` vào git (đã có trong `.gitignore`)
- [ ] Sử dụng strong passwords cho databases
- [ ] Rotate API keys định kỳ

---

## Troubleshooting

### Lỗi: "No model provider available"
- **Nguyên nhân**: Không có API key nào được cấu hình
- **Giải pháp**: Thêm ít nhất 1 API key (ví dụ: `SILICONFLOW_API_KEY`)

### Lỗi: "Failed to connect to Neo4j"
- **Nguyên nhân**: 
  - `NEO4J_URI` không đúng
  - Username/password sai
  - Firewall chặn port
- **Giải pháp**: Kiểm tra lại cấu hình và test kết nối

### Lỗi: "TAVILY_API_KEY environment variable is not set"
- **Nguyên nhân**: Web search được gọi nhưng không có API key
- **Giải pháp**: Thêm `TAVILY_API_KEY` hoặc tắt web search trong config

---

*Tài liệu này được tạo tự động dựa trên phân tích codebase. Cập nhật: 2025-11-23*




