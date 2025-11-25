# 🔐 Hướng Dẫn Tạo Token Cho Agent

> **Mục đích**: Tạo access token để backend công ty có thể gọi API chatbot của bạn

---

## 📋 Danh Sách Agents Có Sẵn

| Agent ID | Mô tả | Use Case |
|----------|-------|----------|
| `InsuranceAdvisorAgent` | Chuyên gia tư vấn bảo hiểm | Trả lời câu hỏi về bảo hiểm dựa trên tài liệu |
| `ChatbotAgent` | Chatbot tổng quát | Hội thoại chung, không chuyên môn |
| `MiniAgent` | Agent nhỏ gọn | Tác vụ đơn giản |
| `SqlReporterAgent` | Báo cáo SQL | Truy vấn và báo cáo dữ liệu |
| `DeepAgent` | Agent nâng cao | Phân tích phức tạp |

---

## 🚀 Cách Tạo Token

### 1. Token Cơ Bản (Hết hạn sau 1 năm)

```bash
docker exec api-dev python scripts/generate_agent_token.py InsuranceAdvisorAgent
```

### 2. Token Tùy Chỉnh Thời Hạn

```bash
# Token hết hạn sau 30 ngày
docker exec api-dev python scripts/generate_agent_token.py InsuranceAdvisorAgent --days 30

# Token hết hạn sau 2 năm
docker exec api-dev python scripts/generate_agent_token.py InsuranceAdvisorAgent --days 730
```

### 3. Xem Danh Sách Agents

```bash
docker exec api-dev python scripts/generate_agent_token.py --list
```

---

## 📝 Kết Quả

Sau khi chạy lệnh, bạn sẽ nhận được:

```
🔐 Tạo token cho agent: InsuranceAdvisorAgent
⏳ Thời hạn: 365 ngày

✅ Token đã được tạo thành công!

================================================================================
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZ2VudF9JbnN1cmFuY2VBZHZpc29yQWdlbnQiLCJ0eXBlIjoiYWdlbnRfdG9rZW4iLCJhbGxvd2VkX2FnZW50cyI6WyJJbnN1cmFuY2VBZHZpc29yQWdlbnQiXSwiZXhwIjoxNzY2NTMzOTY3fQ.O2HjRBVkiNW05rZJW8I53fw14bQXmdE5V3X5FGwmNI0
================================================================================
```

**Copy toàn bộ chuỗi token giữa 2 dấu `====`**

---

## 💻 Cách Sử Dụng Token

### Lưu Token Vào .env (Backend)

```bash
# File .env của backend công ty
INSURANCE_AGENT_TOKEN=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### Python Example

```python
import os
import requests

# Đọc token từ environment
TOKEN = os.getenv("INSURANCE_AGENT_TOKEN")

# Gọi API
response = requests.post(
    "http://your-server:5050/api/chat/agent/InsuranceAdvisorAgent",
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json"
    },
    json={
        "query": "Quyền lợi bảo hiểm du lịch là gì?",
        "config": {
            "thread_id": f"user-{user_id}-session-{session_id}"
        }
    }
)

# Xử lý streaming response
for line in response.iter_lines():
    if line:
        data = json.loads(line)
        print(data.get("response", ""))
```

### cURL Example

```bash
curl -X POST "http://your-server:5050/api/chat/agent/InsuranceAdvisorAgent" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Quyền lợi bảo hiểm là gì?",
    "config": {"thread_id": "test-123"}
  }'
```

---

## ⚠️ Lưu Ý Quan Trọng

### Bảo Mật

- ❌ **KHÔNG** commit token vào Git
- ✅ Lưu token trong `.env` hoặc secret manager
- ✅ Sử dụng HTTPS trong production
- ✅ Rotate token định kỳ (6 tháng - 1 năm)

### Phân Quyền

- Token của agent A **KHÔNG THỂ** dùng cho agent B
- Token user (từ login) có thể dùng cho **TẤT CẢ** agents
- Mỗi token chỉ truy cập được agent được cấp quyền

### Thread ID

- Mỗi user session cần `thread_id` riêng biệt
- Format khuyến nghị: `user-{user_id}-session-{session_id}`
- **KHÔNG** chia sẻ `thread_id` giữa nhiều users

---

## 🔄 Quản Lý Token

### Kiểm Tra Token Hết Hạn

Token có chứa thông tin expiration trong JWT payload. Decode để xem:

```python
import jwt
import json

token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
payload = jwt.decode(token, options={"verify_signature": False})

print(json.dumps(payload, indent=2))
# {
#   "sub": "agent_InsuranceAdvisorAgent",
#   "type": "agent_token",
#   "allowed_agents": ["InsuranceAdvisorAgent"],
#   "exp": 1766533967
# }
```

### Thu Hồi Token

Nếu token bị lộ:
1. Tạo token mới
2. Cập nhật token mới vào backend
3. Token cũ sẽ tự động hết hạn sau thời gian đã đặt

---

## 📚 Tài Liệu Liên Quan

- [API Authentication](./API_AUTHENTICATION.md) - Tài liệu API đầy đủ
- [Agent Documentation](../src/agents/insurance_advisor/README.md) - Hướng dẫn agent cụ thể
