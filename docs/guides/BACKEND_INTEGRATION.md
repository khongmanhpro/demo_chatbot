# 🔌 Hướng Dẫn Tích Hợp Backend với Agent API

**Mục tiêu:** Hướng dẫn backend gọi và sử dụng các agent trong Yuxi-Know

---

## 📋 Tổng Quan

Backend có thể gọi agent qua REST API với 2 loại token:
1. **Agent Token** - Chỉ truy cập được 1 agent cụ thể (an toàn hơn)
2. **User Token** - Truy cập được tất cả agents (từ đăng nhập)

---

## 🚀 Quick Start

### Bước 1: Tạo Agent Token

```bash
# Trong Docker container
docker exec -it api-dev uv run python scripts/generate_agent_token.py InsuranceAdvisorAgent

# Hoặc local
uv run python scripts/generate_agent_token.py InsuranceAdvisorAgent
```

Output sẽ là token, copy và lưu vào environment variable hoặc config.

### Bước 2: Gọi API Chat

```bash
curl -X POST "http://localhost:5050/api/chat/agent/InsuranceAdvisorAgent" \
  -H "Authorization: Bearer YOUR_TOKEN_HERE" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Quyền lợi bảo hiểm du lịch là gì?",
    "config": {
      "thread_id": "user-123-session-456"
    }
  }'
```

---

## 📝 Chi Tiết Tích Hợp

### 1. Tạo Token

#### Option A: Agent Token (Khuyến nghị cho production)

```bash
# Tạo token cho InsuranceAdvisorAgent (hết hạn sau 365 ngày)
python scripts/generate_agent_token.py InsuranceAdvisorAgent

# Tạo token với thời hạn tùy chỉnh (730 ngày = 2 năm)
python scripts/generate_agent_token.py InsuranceAdvisorAgent --days 730
```

**Ưu điểm:**
- Chỉ truy cập được 1 agent cụ thể
- An toàn hơn, giảm thiểu rủi ro
- Phù hợp cho microservices

#### Option B: User Token (Từ đăng nhập)

```bash
POST /api/auth/token
Content-Type: application/x-www-form-urlencoded

username=admin&password=your_password
```

**Ưu điểm:**
- Truy cập được tất cả agents
- Phù hợp cho admin dashboard

---

### 2. Gọi API Chat với Agent

#### Endpoint

```
POST /api/chat/agent/{agent_id}
```

#### Headers

```
Authorization: Bearer <your_token>
Content-Type: application/json
```

#### Request Body

```json
{
  "query": "Câu hỏi của bạn",
  "config": {
    "thread_id": "unique-session-id",  // Bắt buộc để lưu lịch sử
    "model": "siliconflow/deepseek-ai/DeepSeek-V3.2-Exp"  // Optional, override model
  },
  "meta": {  // Optional metadata
    "user_id": "user-123",
    "session_id": "session-456"
  },
  "image_content": "base64_encoded_image"  // Optional, cho multimodal
}
```

#### Response

**Format:** Server-Sent Events (SSE) stream

Mỗi chunk là một JSON line:

```json
{"request_id": "uuid", "status": "init", "meta": {...}, "msg": {...}}
{"request_id": "uuid", "status": "streaming", "response": "Chào bạn..."}
{"request_id": "uuid", "status": "streaming", "response": " Tôi có thể..."}
{"request_id": "uuid", "status": "done", "response": "..."}
```

**Status values:**
- `init` - Request đã được nhận
- `streaming` - Đang stream response
- `done` - Hoàn thành
- `error` - Có lỗi xảy ra

---

## 💻 Code Examples

### Python

```python
import requests
import json
import os

# Configuration
API_BASE_URL = os.getenv("YUXI_API_URL", "http://localhost:5050/api")
AGENT_ID = "InsuranceAdvisorAgent"
TOKEN = os.getenv("YUXI_AGENT_TOKEN")  # Lưu trong environment variable

def chat_with_agent(query: str, thread_id: str, user_id: str = None):
    """
    Gọi agent và nhận streaming response
    
    Args:
        query: Câu hỏi của người dùng
        thread_id: ID phiên hội thoại (unique per user session)
        user_id: ID người dùng (optional)
    
    Returns:
        Generator của response chunks
    """
    url = f"{API_BASE_URL}/chat/agent/{AGENT_ID}"
    
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json"
    }
    
    data = {
        "query": query,
        "config": {
            "thread_id": thread_id
        },
        "meta": {}
    }
    
    if user_id:
        data["meta"]["user_id"] = user_id
    
    # Gọi API với streaming
    response = requests.post(url, headers=headers, json=data, stream=True)
    
    if response.status_code != 200:
        raise Exception(f"API Error: {response.status_code} - {response.text}")
    
    # Parse streaming response
    full_response = ""
    for line in response.iter_lines():
        if line:
            try:
                chunk = json.loads(line.decode('utf-8'))
                status = chunk.get("status")
                content = chunk.get("response", "")
                
                if status == "streaming":
                    full_response += content
                    yield {"type": "chunk", "content": content}
                elif status == "done":
                    yield {"type": "done", "content": content}
                elif status == "error":
                    yield {"type": "error", "message": chunk.get("message", "Unknown error")}
            except json.JSONDecodeError:
                continue
    
    return full_response


# Sử dụng
if __name__ == "__main__":
    thread_id = "user-123-session-456"
    
    for chunk in chat_with_agent("Quyền lợi bảo hiểm du lịch là gì?", thread_id):
        if chunk["type"] == "chunk":
            print(chunk["content"], end="", flush=True)
        elif chunk["type"] == "done":
            print("\n\n✅ Hoàn thành!")
        elif chunk["type"] == "error":
            print(f"\n\n❌ Lỗi: {chunk['message']}")
```

### Node.js / TypeScript

```typescript
import axios from 'axios';

const API_BASE_URL = process.env.YUXI_API_URL || 'http://localhost:5050/api';
const AGENT_ID = 'InsuranceAdvisorAgent';
const TOKEN = process.env.YUXI_AGENT_TOKEN;

interface ChatChunk {
  request_id: string;
  status: 'init' | 'streaming' | 'done' | 'error';
  response?: string;
  message?: string;
}

async function* chatWithAgent(
  query: string,
  threadId: string,
  userId?: string
): AsyncGenerator<ChatChunk, void, unknown> {
  const url = `${API_BASE_URL}/chat/agent/${AGENT_ID}`;
  
  const headers = {
    Authorization: `Bearer ${TOKEN}`,
    'Content-Type': 'application/json',
  };
  
  const data = {
    query,
    config: {
      thread_id: threadId,
    },
    meta: userId ? { user_id: userId } : {},
  };
  
  const response = await axios.post(url, data, {
    headers,
    responseType: 'stream',
  });
  
  let buffer = '';
  
  for await (const chunk of response.data) {
    buffer += chunk.toString();
    const lines = buffer.split('\n');
    buffer = lines.pop() || ''; // Giữ lại phần chưa hoàn chỉnh
    
    for (const line of lines) {
      if (line.trim()) {
        try {
          const parsed: ChatChunk = JSON.parse(line);
          yield parsed;
        } catch (e) {
          console.error('Parse error:', e);
        }
      }
    }
  }
}

// Sử dụng
async function main() {
  const threadId = 'user-123-session-456';
  
  for await (const chunk of chatWithAgent(
    'Quyền lợi bảo hiểm du lịch là gì?',
    threadId
  )) {
    if (chunk.status === 'streaming' && chunk.response) {
      process.stdout.write(chunk.response);
    } else if (chunk.status === 'done') {
      console.log('\n\n✅ Hoàn thành!');
    } else if (chunk.status === 'error') {
      console.error('\n\n❌ Lỗi:', chunk.message);
    }
  }
}

main().catch(console.error);
```

### Go

```go
package main

import (
    "bufio"
    "encoding/json"
    "fmt"
    "io"
    "net/http"
    "os"
    "strings"
)

const (
    APIBaseURL = "http://localhost:5050/api"
    AgentID    = "InsuranceAdvisorAgent"
)

type ChatRequest struct {
    Query  string                 `json:"query"`
    Config map[string]interface{} `json:"config"`
    Meta   map[string]interface{} `json:"meta,omitempty"`
}

type ChatChunk struct {
    RequestID string `json:"request_id"`
    Status    string `json:"status"`
    Response  string `json:"response,omitempty"`
    Message   string `json:"message,omitempty"`
}

func chatWithAgent(query, threadID, token string) error {
    url := fmt.Sprintf("%s/chat/agent/%s", APIBaseURL, AgentID)
    
    reqBody := ChatRequest{
        Query: query,
        Config: map[string]interface{}{
            "thread_id": threadID,
        },
    }
    
    jsonData, err := json.Marshal(reqBody)
    if err != nil {
        return err
    }
    
    req, err := http.NewRequest("POST", url, strings.NewReader(string(jsonData)))
    if err != nil {
        return err
    }
    
    req.Header.Set("Authorization", fmt.Sprintf("Bearer %s", token))
    req.Header.Set("Content-Type", "application/json")
    
    client := &http.Client{}
    resp, err := client.Do(req)
    if err != nil {
        return err
    }
    defer resp.Body.Close()
    
    if resp.StatusCode != http.StatusOK {
        body, _ := io.ReadAll(resp.Body)
        return fmt.Errorf("API error: %d - %s", resp.StatusCode, string(body))
    }
    
    scanner := bufio.NewScanner(resp.Body)
    for scanner.Scan() {
        line := scanner.Text()
        if line == "" {
            continue
        }
        
        var chunk ChatChunk
        if err := json.Unmarshal([]byte(line), &chunk); err != nil {
            continue
        }
        
        switch chunk.Status {
        case "streaming":
            fmt.Print(chunk.Response)
        case "done":
            fmt.Println("\n\n✅ Hoàn thành!")
        case "error":
            fmt.Printf("\n\n❌ Lỗi: %s\n", chunk.Message)
        }
    }
    
    return scanner.Err()
}

func main() {
    token := os.Getenv("YUXI_AGENT_TOKEN")
    if token == "" {
        fmt.Println("Error: YUXI_AGENT_TOKEN not set")
        os.Exit(1)
    }
    
    threadID := "user-123-session-456"
    query := "Quyền lợi bảo hiểm du lịch là gì?"
    
    if err := chatWithAgent(query, threadID, token); err != nil {
        fmt.Printf("Error: %v\n", err)
        os.Exit(1)
    }
}
```

---

## 🔑 Quản Lý Token

### Lưu Token An Toàn

**Environment Variables (Khuyến nghị):**

```bash
# .env file
YUXI_API_URL=http://localhost:5050/api
YUXI_AGENT_TOKEN=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**Secret Manager (Production):**

- AWS Secrets Manager
- HashiCorp Vault
- Azure Key Vault
- Google Secret Manager

### Rotate Token

```bash
# Tạo token mới
python scripts/generate_agent_token.py InsuranceAdvisorAgent --days 365

# Update trong config/secret manager
# Restart service để load token mới
```

---

## 📊 Quản Lý Conversation

### Thread ID Format

Khuyến nghị format:
```
{user_type}-{user_id}-session-{session_id}
```

Ví dụ:
- `user-12345-session-67890`
- `customer-abc123-session-xyz789`
- `admin-1-session-20250124`

### Lấy Lịch Sử Hội Thoại

```bash
GET /api/chat/agent/{agent_id}/history?thread_id={thread_id}
Authorization: Bearer <token>
```

Response:
```json
{
  "messages": [
    {
      "role": "user",
      "content": "Câu hỏi của người dùng",
      "created_at": "2025-01-24T10:00:00Z"
    },
    {
      "role": "assistant",
      "content": "Câu trả lời của agent",
      "created_at": "2025-01-24T10:00:01Z"
    }
  ]
}
```

---

## ⚠️ Error Handling

### Common Errors

#### 401 Unauthorized
```json
{
  "detail": "Vui lòng đăng nhập trước. Path: /api/chat/agent/..."
}
```
**Giải pháp:** Kiểm tra token có hợp lệ không

#### 403 Forbidden
```json
{
  "detail": "Token không có quyền truy cập agent InsuranceAdvisorAgent"
}
```
**Giải pháp:** Agent token chỉ truy cập được agent đã tạo token

#### 404 Not Found
```json
{
  "detail": "Agent XYZ không tồn tại"
}
```
**Giải pháp:** Kiểm tra agent_id có đúng không

### Retry Logic

```python
import time
from requests.exceptions import RequestException

def chat_with_retry(query: str, thread_id: str, max_retries: int = 3):
    for attempt in range(max_retries):
        try:
            return chat_with_agent(query, thread_id)
        except RequestException as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # Exponential backoff
                time.sleep(wait_time)
                continue
            raise
```

---

## 🎯 Best Practices

### 1. Thread Management

- ✅ Sử dụng unique `thread_id` cho mỗi user session
- ✅ Không share `thread_id` giữa các users
- ✅ Tạo `thread_id` mới khi user bắt đầu conversation mới

### 2. Error Handling

- ✅ Luôn handle 401/403 errors
- ✅ Implement retry logic với exponential backoff
- ✅ Log errors để monitoring

### 3. Performance

- ✅ Sử dụng streaming để giảm latency
- ✅ Implement timeout cho requests
- ✅ Cache responses nếu phù hợp

### 4. Security

- ✅ Không commit token vào git
- ✅ Sử dụng HTTPS trong production
- ✅ Rotate tokens định kỳ
- ✅ Monitor token usage

---

## 📚 API Reference

### Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| `GET` | `/api/chat/agent` | Lấy danh sách agents |
| `GET` | `/api/chat/agent/{agent_id}` | Lấy thông tin chi tiết agent |
| `POST` | `/api/chat/agent/{agent_id}` | Chat với agent (streaming) |
| `GET` | `/api/chat/agent/{agent_id}/history` | Lấy lịch sử hội thoại |

### Available Agents

- `InsuranceAdvisorAgent` - Chuyên gia tư vấn bảo hiểm
- `ChatbotAgent` - Agent chatbot tổng quát
- `MiniAgent` - Agent nhỏ gọn
- `SqlReporterAgent` - Agent báo cáo SQL
- `DeepAgent` - Agent nâng cao

---

## 🔍 Debugging

### Kiểm Tra Token

```bash
# Decode JWT token (không verify signature)
echo "YOUR_TOKEN" | cut -d. -f2 | base64 -d | jq
```

### Test Connection

```bash
# Health check
curl http://localhost:5050/api/system/health

# List agents (cần token)
curl -X GET "http://localhost:5050/api/chat/agent" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Logs

```bash
# Xem logs API
docker logs api-dev --tail 100 -f
```

---

## 📞 Support

Nếu gặp vấn đề:
1. Kiểm tra logs: `docker logs api-dev`
2. Verify token: Test với curl
3. Check network: Ping API server
4. Review documentation: `docs/api/API_AUTHENTICATION.md`

---

**Last Updated:** 2025-01-24



