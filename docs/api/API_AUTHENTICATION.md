# Agent-Based API Authentication Documentation

## Overview
This API uses JWT token-based authentication with agent-specific access control. Each agent has its own token that grants permission to use only that specific agent.

## Authentication Flow

```
Client → API (with Bearer token) → Verify token → Check agent permission → Process request
```

## Generating Agent Tokens

### Using the Script

```bash
# Generate token for InsuranceAdvisorAgent (expires in 365 days)
python scripts/generate_agent_token.py InsuranceAdvisorAgent

# Generate token with custom expiration (730 days = 2 years)
python scripts/generate_agent_token.py InsuranceAdvisorAgent --days 730

# List available agents
python scripts/generate_agent_token.py --list
```

### Available Agents

- `InsuranceAdvisorAgent` - Chuyên gia tư vấn bảo hiểm
- `ChatbotAgent` - Agent chatbot tổng quát
- `MiniAgent` - Agent nhỏ gọn
- `SqlReporterAgent` - Agent báo cáo SQL
- `DeepAgent` - Agent nâng cao

## API Usage

### Base URL
```
http://your-server:5050/api
```

### Authentication Header
All API requests (except public endpoints) require the `Authorization` header:

```
Authorization: Bearer <your_token>
```

### Public Endpoints (No Auth Required)
- `GET /api` - Health check
- `GET /api/system/health` - System health status
- `GET /api/system/info` - System information
- `POST /api/auth/token` - Login
- `POST /api/auth/initialize` - Initialize system
- `GET /api/auth/check-first-run` - Check if first run

### Protected Endpoints (Auth Required)

#### 1. Get Available Agents
```bash
GET /api/chat/agent
Authorization: Bearer <token>
```

**Response:**
```json
{
  "agents": [
    {
      "id": "InsuranceAdvisorAgent",
      "name": "Chuyên gia Tư vấn Bảo hiểm",
      "description": "...",
      "examples": [...],
      "capabilities": [...]
    }
  ]
}
```

#### 2. Chat with Agent
```bash
POST /api/chat/agent/{agent_id}
Authorization: Bearer <token>
Content-Type: application/json

{
  "query": "Your question here",
  "config": {
    "thread_id": "unique-session-id"
  }
}
```

**Important Notes:**
- Agent token can ONLY access the agent it was generated for
- User tokens (from login) can access ALL agents
- `thread_id` should be unique per user session for conversation history

**Response:** Server-Sent Events (SSE) stream with messages

#### 3. Get Conversation History
```bash
GET /api/chat/agent/{agent_id}/history?thread_id={thread_id}
Authorization: Bearer <token>
```

## Example Usage

### cURL Example
```bash
# 1. Generate token
TOKEN=$(python scripts/generate_agent_token.py InsuranceAdvisorAgent | grep -A 1 "=" | tail -1 | head -1)

# 2. Call API
curl -X POST "http://localhost:5050/api/chat/agent/InsuranceAdvisorAgent" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Quyền lợi bảo hiểm du lịch là gì?",
    "config": {
      "thread_id": "user-123-session-456"
    }
  }'
```

### Python Example
```python
import requests

# Your generated token
TOKEN = "eyJhbG..."

# API endpoint
url = "http://localhost:5050/api/chat/agent/InsuranceAdvisorAgent"

# Headers
headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json"
}

# Request body
data = {
    "query": "Quyền lợi bảo hiểm du lịch là gì?",
    "config": {
        "thread_id": "user-123-session-456"
    }
}

# Make request
response = requests.post(url, headers=headers, json=data, stream=True)

# Process streaming response
for line in response.iter_lines():
    if line:
        print(line.decode('utf-8'))
```

### JavaScript Example
```javascript
const TOKEN = "eyJhbG...";
const API_URL = "http://localhost:5050/api/chat/agent/InsuranceAdvisorAgent";

fetch(API_URL, {
  method: "POST",
  headers: {
    "Authorization": `Bearer ${TOKEN}`,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({
    query: "Quyền lợi bảo hiểm du lịch là gì?",
    config: {
      thread_id: "user-123-session-456"
    }
  })
})
.then(response => response.body)
.then(async (body) => {
  const reader = body.getReader();
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    console.log(new TextDecoder().decode(value));
  }
});
```

## Error Responses

### 401 Unauthorized
```json
{
  "detail": "Vui lòng đăng nhập trước. Path: /api/chat/agent/..."
}
```
**Cause:** Missing or invalid Authorization header

### 403 Forbidden
```json
{
  "detail": "Token không có quyền truy cập agent InsuranceAdvisorAgent"
}
```
**Cause:** Agent token trying to access different agent

### 404 Not Found
```json
{
  "detail": "Agent XYZ không tồn tại"
}
```
**Cause:** Invalid agent_id

## Best Practices

1. **Token Storage**
   - Store tokens securely (environment variables, secret managers)
   - Never commit tokens to version control
   - Rotate tokens periodically

2. **Thread Management**
   - Use unique `thread_id` per user session
   - Don't share `thread_id` between users
   - Use format: `user-{user_id}-session-{session_id}`

3. **Error Handling**
   - Always handle 401/403 errors
   - Implement token refresh logic if needed
   - Log authentication failures for monitoring

4. **Rate Limiting**
   - Implement rate limiting on client side
   - Monitor API usage per token

## Security Notes

- Tokens are signed with HS256 algorithm
- Default expiration: 365 days
- User tokens have more permissions than agent tokens
- All API traffic should use HTTPS in production
