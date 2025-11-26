# 🧠 Cách Agent Tự Động Chọn Tools

**Mục tiêu:** Giải thích cách agent tự động quyết định sử dụng tool nào khi có nhiều tools và knowledge bases

---

## 📋 Tổng Quan

Agent **KHÔNG** cần bạn chỉ định tool nào để dùng. Agent sử dụng **LLM (Large Language Model)** để tự động:
1. **Phân tích** câu hỏi của bạn
2. **Xem xét** danh sách tools có sẵn
3. **Quyết định** tool nào phù hợp nhất
4. **Gọi tool** và xử lý kết quả

---

## 🔍 Cơ Chế Hoạt Động

### 1. Agent Nhận Danh Sách Tools

Khi agent được khởi tạo, nó nhận danh sách tất cả tools có sẵn:

```python
# Ví dụ: InsuranceAdvisorAgent có các tools:
tools = [
    "Bảo_hiểm",           # Knowledge base về bảo hiểm
    "demo",                # Knowledge base demo
    "Knowledge_base",      # Knowledge base khác
    "query_knowledge_graph",  # Query knowledge graph
    "calculator",          # Máy tính
    "tavily_search",      # Tìm kiếm web
    "mysql_list_tables",  # MySQL tools
    ...
]
```

### 2. Mỗi Tool Có Mô Tả Chi Tiết

Mỗi tool có một **description** mô tả chức năng:

```python
# Ví dụ tool "Bảo_hiểm":
description = """
Công cụ đa chức năng sử dụng knowledge base Bảo hiểm.
Mô tả knowledge base: Không có mô tả.

Các thao tác được hỗ trợ:
1. 'search' - Truy xuất nội dung knowledge base: Truy vấn các đoạn tài liệu liên quan theo từ khóa
2. 'get_mindmap' - Lấy mindmap: Xem cấu trúc tổng thể và phân loại file của knowledge base

Gợi ý sử dụng:
- Khi cần truy vấn nội dung cụ thể, sử dụng operation='search'
- Khi muốn biết cấu trúc knowledge base, phân loại file, sử dụng operation='get_mindmap'
"""
```

### 3. LLM Phân Tích và Quyết Định

Khi bạn hỏi: **"Quyền lợi bảo hiểm xe máy là gì?"**

LLM sẽ:
1. **Đọc** câu hỏi: "bảo hiểm xe máy" → cần tìm trong knowledge base về bảo hiểm
2. **Xem** danh sách tools:
   - `Bảo_hiểm` - Knowledge base về bảo hiểm ✅ (phù hợp!)
   - `demo` - Knowledge base demo ❌ (không liên quan)
   - `calculator` - Máy tính ❌ (không cần tính toán)
   - `tavily_search` - Tìm kiếm web ❌ (có KB rồi, không cần web)
3. **Quyết định**: Dùng tool `Bảo_hiểm` với `operation='search'`
4. **Gọi tool**: `Bảo_hiểm(query_text="quyền lợi bảo hiểm xe máy", operation="search")`
5. **Nhận kết quả** và tổng hợp thành câu trả lời

---

## 🎯 Ví Dụ Cụ Thể

### Ví Dụ 1: Câu Hỏi Đơn Giản

**User:** "Xin chào"

**Agent reasoning:**
- Đây là câu chào hỏi, không cần tool
- Trả lời trực tiếp từ system prompt

**Kết quả:** Không gọi tool nào, trả lời trực tiếp

---

### Ví Dụ 2: Câu Hỏi Cần Knowledge Base

**User:** "Quyền lợi bảo hiểm xe máy là gì?"

**Agent reasoning:**
```
1. Câu hỏi về bảo hiểm → cần tìm trong KB
2. Có 3 KB: "Bảo_hiểm", "demo", "Knowledge_base"
3. Tên "Bảo_hiểm" phù hợp nhất với câu hỏi
4. Gọi: Bảo_hiểm(query_text="quyền lợi bảo hiểm xe máy", operation="search")
```

**Tool được chọn:** `Bảo_hiểm`

**Kết quả:** Agent query KB và trả lời dựa trên kết quả

---

### Ví Dụ 3: Câu Hỏi Cần Tính Toán

**User:** "Tính 123 + 456"

**Agent reasoning:**
```
1. Câu hỏi yêu cầu tính toán
2. Có tool "calculator" phù hợp
3. Gọi: calculator(a=123, b=456, operation="add")
```

**Tool được chọn:** `calculator`

---

### Ví Dụ 4: Câu Hỏi Cần Nhiều Tools

**User:** "So sánh quyền lợi bảo hiểm xe máy và bảo hiểm ô tô"

**Agent reasoning:**
```
1. Cần thông tin về cả 2 loại bảo hiểm
2. Có thể query KB nhiều lần:
   - Lần 1: Bảo_hiểm(query_text="quyền lợi bảo hiểm xe máy")
   - Lần 2: Bảo_hiểm(query_text="quyền lợi bảo hiểm ô tô")
3. Sau đó so sánh và tổng hợp
```

**Tools được chọn:** `Bảo_hiểm` (gọi 2 lần)

---

### Ví Dụ 5: Câu Hỏi Cần Knowledge Graph

**User:** "Các loại bảo hiểm nào liên quan đến xe cơ giới?"

**Agent reasoning:**
```
1. Câu hỏi về quan hệ giữa các entities
2. Knowledge graph phù hợp hơn KB thông thường
3. Gọi: query_knowledge_graph(query="xe cơ giới bảo hiểm")
```

**Tool được chọn:** `query_knowledge_graph`

---

## 🧩 Cơ Chế Chọn Tool

### 1. Tool Description Matching

LLM so khớp câu hỏi với description của tools:

```
Câu hỏi: "bảo hiểm xe máy"
         ↓
Tool descriptions:
- "Bảo_hiểm": Knowledge base về bảo hiểm ✅ Match!
- "demo": Knowledge base demo ❌ Không match
- "calculator": Máy tính ❌ Không match
```

### 2. System Prompt Hướng Dẫn

System prompt của agent hướng dẫn cách sử dụng tools:

```python
system_prompt = """
2. Đối với câu hỏi về bảo hiểm hoặc tài liệu:
   - Sử dụng công cụ 'Knowledge_base' để tìm kiếm thông tin trong tài liệu
   - Trả lời dựa trên kết quả tìm kiếm từ công cụ
"""
```

### 3. LangGraph Agent Framework

LangGraph sử dụng **ReAct pattern** (Reasoning + Acting):

```
1. Think: Agent suy nghĩ cần làm gì
2. Act: Agent gọi tool phù hợp
3. Observe: Agent nhận kết quả từ tool
4. Think: Agent suy nghĩ tiếp dựa trên kết quả
5. Act: Có thể gọi tool khác hoặc trả lời
```

---

## 📊 Luồng Xử Lý Chi Tiết

### Khi Có Nhiều Knowledge Bases

Giả sử bạn có 3 knowledge bases:
- `Bảo_hiểm` - Tài liệu về bảo hiểm
- `demo` - Tài liệu demo
- `Knowledge_base` - Tài liệu khác

**User hỏi:** "Quyền lợi bảo hiểm xe máy là gì?"

**Agent xử lý:**

```
Step 1: Agent nhận câu hỏi
        ↓
Step 2: LLM phân tích:
        - Từ khóa: "bảo hiểm xe máy"
        - Cần tìm trong KB về bảo hiểm
        ↓
Step 3: LLM xem danh sách tools:
        - Bảo_hiểm: "Knowledge base về bảo hiểm" ✅
        - demo: "Knowledge base demo" ❌
        - Knowledge_base: "Knowledge base khác" ❌
        ↓
Step 4: LLM quyết định gọi:
        Bảo_hiểm(query_text="quyền lợi bảo hiểm xe máy", operation="search")
        ↓
Step 5: Tool trả về kết quả:
        [
          {content: "Quyền lợi bảo hiểm xe máy bao gồm...", ...},
          {content: "Bảo hiểm TNDS xe máy...", ...}
        ]
        ↓
Step 6: LLM tổng hợp kết quả thành câu trả lời
        ↓
Step 7: Trả về cho user
```

---

## 🎨 Ví Dụ Thực Tế

### Scenario 1: Agent Chọn Đúng KB

**Tools có sẵn:**
- `Bảo_hiểm` - KB về bảo hiểm
- `demo` - KB demo
- `Knowledge_base` - KB khác

**User:** "Thủ tục bồi thường bảo hiểm như thế nào?"

**Agent chọn:** `Bảo_hiểm` ✅

**Lý do:** Tên và description của tool khớp với câu hỏi

---

### Scenario 2: Agent Query Nhiều KB

**User:** "So sánh bảo hiểm xe máy và bảo hiểm nhân thọ"

**Agent có thể:**
1. Query `Bảo_hiểm` với "bảo hiểm xe máy"
2. Query `Bảo_hiểm` với "bảo hiểm nhân thọ"
3. So sánh và tổng hợp

---

### Scenario 3: Agent Kết Hợp Nhiều Tools

**User:** "Tính phí bảo hiểm xe máy nếu giá trị xe là 50 triệu"

**Agent có thể:**
1. Query `Bảo_hiểm` để tìm công thức tính phí
2. Dùng `calculator` để tính toán
3. Trả lời kết quả

---

## 🔧 Cách Agent Biết Tool Nào Phù Hợp?

### 1. Semantic Matching

LLM sử dụng **semantic understanding** để match:

```
Câu hỏi: "bảo hiểm xe máy"
         ↓ (semantic similarity)
Tool: "Bảo_hiểm" - Knowledge base về bảo hiểm
         ✅ High similarity → Chọn tool này
```

### 2. Tool Metadata

Mỗi tool có metadata mô tả:

```python
tool.metadata = {
    "name": "Bảo_hiểm",
    "description": "bảo hiểm",  # Keywords
    "kb_type": "lightrag",
    "tag": ["knowledgebase"]
}
```

LLM sử dụng metadata này để quyết định.

### 3. Context từ System Prompt

System prompt hướng dẫn agent:

```python
"2. Đối với câu hỏi về bảo hiểm hoặc tài liệu:
   - Sử dụng công cụ 'Knowledge_base' để tìm kiếm"
```

---

## 💡 Best Practices

### 1. Đặt Tên KB Rõ Ràng

✅ **Tốt:**
- `Bảo_hiểm` - Rõ ràng về nội dung
- `Bảo_hiểm_xe_máy` - Cụ thể hơn

❌ **Không tốt:**
- `KB1`, `KB2` - Không mô tả nội dung
- `test` - Quá chung chung

### 2. Mô Tả KB Chi Tiết

✅ **Tốt:**
```python
description = "Knowledge base về bảo hiểm xe máy, bao gồm quyền lợi, thủ tục, và quy định"
```

❌ **Không tốt:**
```python
description = "KB"  # Quá ngắn, không có thông tin
```

### 3. Sử Dụng Tags

Tags giúp agent phân loại tools:

```python
metadata = {
    "tag": ["knowledgebase", "insurance", "vehicle"]
}
```

---

## 🎯 Kết Luận

**Agent tự động chọn tool dựa trên:**

1. ✅ **Semantic matching** - So khớp ngữ nghĩa giữa câu hỏi và tool description
2. ✅ **System prompt** - Hướng dẫn từ system prompt
3. ✅ **Tool metadata** - Thông tin mô tả của tool
4. ✅ **LLM reasoning** - Khả năng suy luận của LLM

**Bạn KHÔNG cần:**
- ❌ Chỉ định tool nào để dùng
- ❌ Chọn knowledge base cụ thể
- ❌ Quyết định operation (search/get_mindmap)

**Agent sẽ tự động:**
- ✅ Chọn tool phù hợp nhất
- ✅ Query đúng knowledge base
- ✅ Sử dụng đúng operation
- ✅ Kết hợp nhiều tools nếu cần

---

## 📚 Tài Liệu Tham Khảo

- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [LangChain Tools](https://python.langchain.com/docs/modules/tools/)
- [ReAct Pattern](https://arxiv.org/abs/2210.03629)

---

**Last Updated:** 2025-01-24



