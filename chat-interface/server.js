const express = require('express');
const http = require('http');
const socketIo = require('socket.io');
const path = require('path');
const axios = require('axios');

// Cấu hình Python API URL
// Python server chạy trên port 5050 (xem server/main.py)
const PYTHON_API_URL = process.env.PYTHON_API_URL || 'http://localhost:5050';

// Agent token - không cần user trong database
// Token type: "agent_token" cho phép truy cập tất cả agents
// Payload: { sub: 'agent_InsuranceAdvisorAgent', type: 'agent_token', allowed_agents: [...] }
const DEMO_USER_TOKEN = process.env.DEMO_USER_TOKEN || 'eyJhbGciOiAiSFMyNTYiLCAidHlwIjogIkpXVCJ9.eyJzdWIiOiAiYWdlbnRfSW5zdXJhbmNlQWR2aXNvckFnZW50IiwgInR5cGUiOiAiYWdlbnRfdG9rZW4iLCAiYWxsb3dlZF9hZ2VudHMiOiBbIkluc3VyYW5jZUFkdmlzb3JBZ2VudCJdLCAiZXhwIjogMTc5NTY1NjY4Nn0.V7Vs5BwH7L8gyl1eVrerTvf9e0nN--FZIC05z5Bo0g8';



const app = express();
const server = http.createServer(app);
const io = socketIo(server);

const PORT = process.env.PORT || 3000;

// Phục vụ các file tĩnh từ thư mục public
app.use(express.static(path.join(__dirname, 'public')));

// Middleware để parse JSON
app.use(express.json());

// Route chính
app.get('/', (req, res) => {
  res.sendFile(path.join(__dirname, 'views', 'index.html'));
});

// =============================================================================
// API Proxy Endpoints - Gọi Python FastAPI Backend
// =============================================================================

// Lấy danh sách agents
app.get('/api/agents', async (req, res) => {
  try {
    const response = await axios.get(`${PYTHON_API_URL}/api/chat/agent`, {
      headers: {
        'Authorization': `Bearer ${DEMO_USER_TOKEN}`
      }
    });
    res.json(response.data);
  } catch (error) {
    console.error('Lỗi khi lấy danh sách agents:', error.message);
    res.status(500).json({
      error: 'Không thể kết nối đến Python backend',
      message: error.message,
      details: error.response?.data || null
    });
  }
});

// Chat với agent cụ thể
app.post('/api/chat/:agentId', async (req, res) => {
  const { agentId } = req.params;
  const { query, config, meta } = req.body;

  try {
    // Gọi Python API với streaming
    const response = await axios.post(
      `${PYTHON_API_URL}/api/chat/agent/${agentId}`,
      { query, config: { ...config, thread_id: config?.thread_id || `thread_${Date.now()}` }, meta: meta || {} },
      {
        responseType: 'stream',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${DEMO_USER_TOKEN}`
        }
      }
    );

    // Set headers cho streaming response
    res.setHeader('Content-Type', 'application/json');
    res.setHeader('Transfer-Encoding', 'chunked');

    // Pipe streaming response từ Python API đến client
    response.data.pipe(res);

  } catch (error) {
    console.error(`Lỗi khi chat với agent ${agentId}:`, error.message);

    if (!res.headersSent) {
      res.status(500).json({
        error: 'Không thể kết nối đến agent',
        message: error.message,
        details: error.response?.data || null
      });
    }
  }
});

// =============================================================================
// Socket.IO - Chat thông thường giữa người dùng
// =============================================================================


// Lưu trữ người dùng đang online
const users = new Map();

// Xử lý kết nối Socket.IO
io.on('connection', (socket) => {
  console.log('Người dùng mới kết nối:', socket.id);

  // Xử lý khi người dùng tham gia
  socket.on('user-joined', (username) => {
    users.set(socket.id, username);

    // Thông báo cho tất cả người dùng
    io.emit('user-connected', {
      username: username,
      userId: socket.id,
      users: Array.from(users.values())
    });

    console.log(`${username} đã tham gia chat`);
  });

  // Xử lý tin nhắn mới
  socket.on('send-message', (data) => {
    const username = users.get(socket.id) || 'Ẩn danh';

    io.emit('receive-message', {
      username: username,
      message: data.message,
      timestamp: new Date().toISOString(),
      userId: socket.id
    });
  });

  // Xử lý typing indicator
  socket.on('typing', () => {
    const username = users.get(socket.id);
    socket.broadcast.emit('user-typing', { username });
  });

  socket.on('stop-typing', () => {
    socket.broadcast.emit('user-stop-typing');
  });

  // Xử lý ngắt kết nối
  socket.on('disconnect', () => {
    const username = users.get(socket.id);
    users.delete(socket.id);

    if (username) {
      io.emit('user-disconnected', {
        username: username,
        users: Array.from(users.values())
      });
      console.log(`${username} đã rời khỏi chat`);
    }
  });
});

server.listen(PORT, () => {
  console.log(`Server đang chạy tại http://localhost:${PORT}`);
});
