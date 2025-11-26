# Hướng dẫn thêm dữ liệu vào Knowledge Base

Tài liệu này giải thích cách thêm dữ liệu vào knowledge base để chatbot có thể sử dụng để trả lời câu hỏi.

---

## 📋 Tổng quan quy trình

```
1. Tạo Knowledge Base
   ↓
2. Upload Files/Documents
   ↓
3. Xử lý và Index (tự động)
   ├─> Parse document (PDF, Word, etc.)
   ├─> Extract images → Upload to MinIO
   ├─> Convert to Markdown
   ├─> Split into chunks
   ├─> Generate embeddings
   └─> Store in Vector DB (Milvus/Chroma)
   ↓
4. Chatbot tự động sử dụng khi chat
```

---

## Bước 1: Tạo Knowledge Base

### Trong Web UI (đang thấy trong hình)

1. **Chọn loại Knowledge Base:**
   - **ChromaDB**: Nhẹ, đơn giản, phù hợp cho dữ liệu nhỏ
   - **Milvus**: Mạnh mẽ, production-ready, phù hợp cho dữ liệu lớn
   - **LightRAG**: Có knowledge graph, tự động tạo entities và relationships

2. **Điền thông tin:**
   - **Tên cơ sở kiến thức**: Tên mô tả (ví dụ: "Tài liệu công ty")
   - **Mô hình nhúng**: Chọn embedding model (ví dụ: `siliconflow/BAAI/bge-m3`)
   - **Ngôn ngữ**: Chọn ngôn ngữ của documents
   - **Mô tả**: Mô tả chi tiết để agent biết khi nào sử dụng KB này

3. **Lưu ý về mô tả:**
   > "Trong quy trình làm việc của tác nhân, mô tả này đóng vai trò là mô tả công cụ. Tác nhân sẽ chọn công cụ phù hợp dựa trên tiêu đề và mô tả trong cơ sở kiến thức."

   **Ví dụ mô tả tốt:**
   ```
   Knowledge base chứa tài liệu về sản phẩm công ty, bao gồm:
   - Thông số kỹ thuật sản phẩm
   - Hướng dẫn sử dụng
   - FAQ về sản phẩm
   - Chính sách bảo hành
   
   Sử dụng khi người dùng hỏi về:
   - Thông tin sản phẩm
   - Cách sử dụng
   - Giải đáp thắc mắc
   ```

4. **Click "Tạo"** để tạo knowledge base

---

## Bước 2: Upload Files vào Knowledge Base

### Các file formats được hỗ trợ:

**Văn bản & Documents:**
- `.txt` - Text files
- `.md` - Markdown files
- `.doc`, `.docx` - Word documents
- `.pdf` - PDF files
- `.html`, `.htm` - HTML files

**Dữ liệu:**
- `.json` - JSON files
- `.csv` - CSV files
- `.xls`, `.xlsx` - Excel files

**Hình ảnh:**
- `.jpg`, `.jpeg`, `.png`, `.bmp`, `.tiff`, `.tif`
- Hình ảnh sẽ được OCR (nếu bật) để extract text

**Khác:**
- `.zip` - Upload nhiều files cùng lúc

### Cách upload:

#### Qua Web UI:
1. Vào trang Knowledge Base
2. Chọn knowledge base vừa tạo
3. Click "Upload File" hoặc "Upload Folder"
4. Chọn file(s) cần upload
5. Chọn OCR method (nếu cần):
   - `disable` - Không OCR
   - `onnx_rapid_ocr` - RapidOCR (CPU, nhanh)
   - `mineru_ocr` - MinerU (GPU, chính xác hơn)
   - `paddlex_ocr` - PaddleX (GPU, tốt cho bảng)
6. Click "Upload"

#### Qua API:
```bash
# 1. Upload file
POST /api/knowledge/files/upload?db_id={db_id}
Content-Type: multipart/form-data
Body: file (binary)

# Response:
{
  "file_path": "/path/to/file",
  "content_hash": "abc123...",
  "db_id": "kb_123"
}

# 2. Xử lý và index file
POST /api/knowledge/databases/{db_id}/documents
{
  "items": ["/path/to/file"],
  "params": {
    "chunk_size": 1000,
    "chunk_overlap": 200,
    "enable_ocr": "disable",
    "use_qa_split": false
  }
}
```

#### Qua Script (Batch upload):
```bash
# Sử dụng script batch_upload.py
python scripts/batch_upload.py upload \
  --db-id kb_123 \
  --files /path/to/files/*.pdf \
  --chunk-size 1000 \
  --chunk-overlap 200
```

---

## Bước 3: Quy trình xử lý tự động

Sau khi upload, hệ thống tự động xử lý:

### 3.1. Parse Document
```
PDF/Word/Image → Extract text → Markdown
```
- **PDF**: Sử dụng PyMuPDF hoặc MinerU
- **Word**: Sử dụng python-docx
- **Images**: OCR (RapidOCR/MinerU/PaddleX)
- **HTML**: Parse và extract text

### 3.2. Extract Images
- Tìm images trong documents
- Upload lên MinIO (`kb-images` bucket)
- Thay thế image links trong markdown

### 3.3. Split into Chunks
```
Long document → Split into smaller chunks
```
- **Chunk size**: Mặc định 1000 characters
- **Chunk overlap**: Mặc định 200 characters (để không mất context)
- **QA Split**: Tùy chọn, split theo Q&A format

### 3.4. Generate Embeddings
```
Text chunks → Embedding model → Vectors (1024 dimensions)
```
- Sử dụng embedding model đã chọn (ví dụ: `bge-m3`)
- Mỗi chunk → 1 vector embedding
- Vector được lưu trong Milvus/Chroma

### 3.5. Store in Vector Database

**Với Milvus/Chroma:**
- Lưu vectors trong vector database
- Metadata: content, source, chunk_id, file_id, etc.

**Với LightRAG:**
- Lưu vectors trong Milvus
- Tự động extract entities và relationships
- Lưu knowledge graph vào Neo4j

### 3.6. Status Tracking
- File status: `queued` → `processing` → `done` / `failed`
- Có thể xem progress trong Task Center

---

## Bước 4: Chatbot tự động sử dụng Knowledge Base

### Cách agent sử dụng KB:

#### 1. **Agent nhận câu hỏi từ user**
```
User: "Sản phẩm này có những tính năng gì?"
```

#### 2. **Agent quyết định sử dụng tool**
Agent tự động tạo tool cho mỗi knowledge base:
- Tool name: Tên của KB (ví dụ: "Tài_liệu_công_ty")
- Tool description: Mô tả của KB
- Agent sẽ chọn tool phù hợp dựa trên:
  - Tên KB
  - Mô tả KB
  - Câu hỏi của user

#### 3. **Agent gọi tool để search**
```python
# Agent gọi tool
result = knowledge_base_tool(
    query_text="tính năng sản phẩm",
    operation="search"
)
```

#### 4. **Vector Search trong KB**
```
Query → Generate embedding → Search in Milvus → Get top-k similar chunks
```

#### 5. **Agent nhận kết quả và trả lời**
- Agent nhận được các chunks liên quan
- Sử dụng LLM để tổng hợp và trả lời
- Trả lời dựa trên context từ KB

---

## 📊 Ví dụ cụ thể

### Scenario: Thêm tài liệu sản phẩm

**Bước 1: Tạo KB**
- Tên: "Sản phẩm ABC"
- Loại: Milvus
- Embedding: `siliconflow/BAAI/bge-m3`
- Mô tả: "Chứa thông tin về sản phẩm ABC, bao gồm tính năng, thông số, hướng dẫn sử dụng"

**Bước 2: Upload files**
- `san_pham_abc.pdf` - Tài liệu sản phẩm
- `huong_dan_su_dung.docx` - Hướng dẫn
- `faq.txt` - Câu hỏi thường gặp

**Bước 3: Hệ thống xử lý**
- Parse PDF → Extract text
- Split thành ~50 chunks
- Generate 50 embeddings
- Store trong Milvus

**Bước 4: User chat**
```
User: "Sản phẩm ABC có tính năng gì?"

Agent:
1. Nhận câu hỏi
2. Thấy có tool "Sản_phẩm_ABC" phù hợp
3. Gọi tool với query "tính năng sản phẩm ABC"
4. Vector search tìm chunks liên quan
5. Nhận được 3 chunks về tính năng
6. Tổng hợp và trả lời:
   "Sản phẩm ABC có các tính năng sau:
   - Tính năng 1: ...
   - Tính năng 2: ...
   ..."
```

---

## 🔧 Cấu hình xử lý

### Chunking Parameters

```json
{
  "chunk_size": 1000,        // Kích thước mỗi chunk (characters)
  "chunk_overlap": 200,      // Overlap giữa các chunks
  "use_qa_split": false,     // Split theo Q&A format
  "qa_separator": "\n\n\n"   // Separator cho Q&A
}
```

**Khuyến nghị:**
- **Chunk size**: 500-2000 (tùy độ dài documents)
- **Chunk overlap**: 10-20% của chunk_size
- **QA split**: Bật nếu documents có format Q&A

### OCR Settings

- **disable**: Không OCR (PDF có text layer)
- **onnx_rapid_ocr**: CPU-based, nhanh, phù hợp cho text đơn giản
- **mineru_ocr**: GPU-based, chính xác, phù hợp cho PDF phức tạp
- **paddlex_ocr**: GPU-based, tốt cho bảng và structured documents

---

## ✅ Checklist

### Trước khi upload:
- [ ] Knowledge base đã được tạo
- [ ] Embedding model đã được chọn và hoạt động
- [ ] Files đã sẵn sàng (đúng format)

### Sau khi upload:
- [ ] Files đã upload thành công
- [ ] Processing task đã được tạo
- [ ] Kiểm tra status trong Task Center
- [ ] Đợi processing hoàn tất (status = "done")

### Test:
- [ ] Query test trong Knowledge Base page
- [ ] Chat với agent và hỏi về nội dung đã upload
- [ ] Kiểm tra agent có sử dụng KB đúng không

---

## 🐛 Troubleshooting

### File không được index
- Kiểm tra logs: `docker logs api-dev -f`
- Kiểm tra task status trong Task Center
- Xem error message trong task details

### Agent không sử dụng KB
- Kiểm tra mô tả KB có rõ ràng không
- Kiểm tra KB có files đã được index không
- Test query trực tiếp: `POST /api/knowledge/databases/{db_id}/query`

### Kết quả không chính xác
- Tăng chunk_size nếu chunks quá nhỏ
- Điều chỉnh chunk_overlap
- Kiểm tra embedding model có phù hợp với ngôn ngữ không
- Thử bật reranker (nếu dùng Milvus/Chroma)

---

## 📝 Best Practices

1. **Mô tả KB rõ ràng:**
   - Mô tả nội dung KB chứa gì
   - Mô tả khi nào nên sử dụng KB này
   - Ví dụ câu hỏi phù hợp

2. **Chunking hợp lý:**
   - Không quá nhỏ (mất context)
   - Không quá lớn (khó tìm chính xác)
   - Overlap đủ để không mất thông tin

3. **File organization:**
   - Tách KB theo chủ đề
   - Đặt tên files rõ ràng
   - Tránh duplicate content

4. **Testing:**
   - Test query sau khi upload
   - Test với agent để đảm bảo hoạt động đúng
   - Monitor quality của responses

---

*Tài liệu được tạo: 2025-11-23*




