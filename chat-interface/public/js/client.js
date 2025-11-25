const socket = io();

let currentUsername = '';
let typingTimeout;
let chatMode = 'user'; // 'user' or 'agent'
let selectedAgentId = null;
let availableAgents = [];

// DOM Elements
const loginScreen = document.getElementById('login-screen');
const chatScreen = document.getElementById('chat-screen');
const loginForm = document.getElementById('login-form');
const usernameInput = document.getElementById('username-input');
const messageForm = document.getElementById('message-form');
const messageInput = document.getElementById('message-input');
const messagesContainer = document.getElementById('messages-container');
const usersList = document.getElementById('users-list');
const userCount = document.getElementById('user-count');
const typingIndicator = document.getElementById('typing-indicator');
const logoutBtn = document.getElementById('logout-btn');
const chatTitle = document.getElementById('chat-title');

// Agent controls
const userChatBtn = document.getElementById('user-chat-btn');
const agentChatBtn = document.getElementById('agent-chat-btn');
const agentSelectorContainer = document.getElementById('agent-selector-container');
const agentSelector = document.getElementById('agent-selector');

// Login Handler
loginForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const username = usernameInput.value.trim();

    if (username) {
        currentUsername = username;
        socket.emit('user-joined', username);

        loginScreen.classList.add('hidden');
        chatScreen.classList.remove('hidden');
        messageInput.focus();

        // Load available agents
        loadAgents();
    }
});

// Chat Mode Toggle
userChatBtn.addEventListener('click', () => {
    chatMode = 'user';
    userChatBtn.classList.add('active');
    agentChatBtn.classList.remove('active');
    agentSelectorContainer.classList.add('hidden');
    chatTitle.textContent = 'Phòng Chat Chung';
    typingIndicator.textContent = '';
});

agentChatBtn.addEventListener('click', () => {
    chatMode = 'agent';
    agentChatBtn.classList.add('active');
    userChatBtn.classList.remove('active');
    agentSelectorContainer.classList.remove('hidden');

    if (selectedAgentId && availableAgents.length > 0) {
        const agent = availableAgents.find(a => a.id === selectedAgentId);
        chatTitle.textContent = agent ? agent.name : 'Chat với AI Agent';
    } else {
        chatTitle.textContent = 'Chat với AI Agent';
    }
    typingIndicator.textContent = '';
});

// Agent Selector
agentSelector.addEventListener('change', (e) => {
    selectedAgentId = e.target.value;
    const agent = availableAgents.find(a => a.id === selectedAgentId);
    if (agent) {
        chatTitle.textContent = agent.name;
        addSystemMessage(`Đã chuyển sang agent: ${agent.name}`);
    }
});

// Message Handler
messageForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const message = messageInput.value.trim();

    if (!message) return;

    if (chatMode === 'user') {
        // User-to-user chat via Socket.IO
        socket.emit('send-message', { message });
        messageInput.value = '';
        socket.emit('stop-typing');
    } else {
        // Agent chat via HTTP API
        if (!selectedAgentId) {
            addSystemMessage('Vui lòng chọn một agent trước');
            return;
        }

        // Add user message to UI
        addAgentMessage({
            username: currentUsername,
            message: message,
            timestamp: new Date().toISOString(),
            isUser: true
        });

        messageInput.value = '';
        typingIndicator.textContent = 'AI đang suy nghĩ...';

        try {
            await sendMessageToAgent(selectedAgentId, message);
        } catch (error) {
            console.error('Error sending message to agent:', error);
            addSystemMessage('Lỗi: Không thể gửi tin nhắn đến agent');
        } finally {
            typingIndicator.textContent = '';
        }
    }
});

// Typing Indicator (only for user chat mode)
messageInput.addEventListener('input', () => {
    if (chatMode === 'user') {
        socket.emit('typing');

        clearTimeout(typingTimeout);
        typingTimeout = setTimeout(() => {
            socket.emit('stop-typing');
        }, 1000);
    }
});

// Logout Handler
logoutBtn.addEventListener('click', () => {
    socket.disconnect();
    location.reload();
});

// Socket Events (for user chat)
socket.on('user-connected', (data) => {
    updateUsersList(data.users);
    if (chatMode === 'user') {
        addSystemMessage(`${data.username} đã tham gia phòng chat`);
    }
});

socket.on('user-disconnected', (data) => {
    updateUsersList(data.users);
    if (chatMode === 'user') {
        addSystemMessage(`${data.username} đã rời khỏi phòng chat`);
    }
});

socket.on('receive-message', (data) => {
    if (chatMode === 'user') {
        addMessage(data);
        scrollToBottom();
    }
});

socket.on('user-typing', (data) => {
    if (chatMode === 'user') {
        typingIndicator.textContent = `${data.username} đang nhập...`;
    }
});

socket.on('user-stop-typing', () => {
    if (chatMode === 'user') {
        typingIndicator.textContent = '';
    }
});

// Agent Functions
async function loadAgents() {
    try {
        const response = await fetch('/api/agents');
        const data = await response.json();

        if (data.agents && data.agents.length > 0) {
            availableAgents = data.agents;

            // Populate agent selector
            agentSelector.innerHTML = '<option value="">Chọn một agent...</option>';
            data.agents.forEach(agent => {
                const option = document.createElement('option');
                option.value = agent.id;
                option.textContent = `${agent.name} - ${agent.description}`;
                agentSelector.appendChild(option);
            });

            // Select first agent by default
            if (data.agents.length > 0) {
                selectedAgentId = data.agents[0].id;
                agentSelector.value = selectedAgentId;
            }
        } else {
            agentSelector.innerHTML = '<option value="">Không có agent nào</option>';
            addSystemMessage('Cảnh báo: Không thể tải danh sách agents. Vui lòng kiểm tra Python backend.');
        }
    } catch (error) {
        console.error('Error loading agents:', error);
        agentSelector.innerHTML = '<option value="">Lỗi kết nối</option>';
        addSystemMessage('Lỗi: Không thể kết nối đến Python backend');
    }
}

async function sendMessageToAgent(agentId, query) {
    try {
        const response = await fetch(`/api/chat/${agentId}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                query: query,
                config: {},
                meta: {}
            })
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let aiMessageContent = '';

        while (true) {
            const { done, value } = await reader.read();

            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop(); // Keep incomplete line in buffer

            for (const line of lines) {
                if (!line.trim()) continue;

                try {
                    const data = JSON.parse(line);

                    if (data.status === 'loading' && data.response) {
                        aiMessageContent += data.response;
                        updateAgentMessage(aiMessageContent);
                    } else if (data.status === 'finished') {
                        console.log('Agent response finished');
                    } else if (data.status === 'error') {
                        addSystemMessage(`Lỗi từ agent: ${data.message || 'Unknown error'}`);
                    }
                } catch (e) {
                    console.error('Error parsing JSON:', e, line);
                }
            }
        }

        if (aiMessageContent) {
            finalizeAgentMessage(aiMessageContent);
        }

    } catch (error) {
        console.error('Error in sendMessageToAgent:', error);
        throw error;
    }
}

let currentAgentMessageDiv = null;

function updateAgentMessage(content) {
    if (!currentAgentMessageDiv) {
        currentAgentMessageDiv = createAgentMessageDiv(content);
        messagesContainer.appendChild(currentAgentMessageDiv);
    } else {
        const textDiv = currentAgentMessageDiv.querySelector('.message-text');
        if (textDiv) {
            textDiv.textContent = content;
        }
    }
    scrollToBottom();
}

function finalizeAgentMessage(content) {
    currentAgentMessageDiv = null;
}

function createAgentMessageDiv(content) {
    const agent = availableAgents.find(a => a.id === selectedAgentId);
    const agentName = agent ? agent.name : 'AI Agent';

    const messageDiv = document.createElement('div');
    messageDiv.className = 'message';

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.textContent = '🤖';
    avatar.style.background = 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';

    const header = document.createElement('div');
    header.className = 'message-header';

    const username = document.createElement('span');
    username.className = 'message-username';
    username.textContent = agentName;

    const time = document.createElement('span');
    time.className = 'message-time';
    time.textContent = formatTime(new Date().toISOString());

    const text = document.createElement('div');
    text.className = 'message-text';
    text.textContent = content;

    header.appendChild(username);
    header.appendChild(time);
    contentDiv.appendChild(header);
    contentDiv.appendChild(text);

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(contentDiv);

    return messageDiv;
}

function addAgentMessage(data) {
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message';

    if (data.isUser) {
        messageDiv.classList.add('own');
    }

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';

    if (data.isUser) {
        avatar.textContent = data.username.charAt(0).toUpperCase();
    } else {
        avatar.textContent = '🤖';
        avatar.style.background = 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)';
    }

    const content = document.createElement('div');
    content.className = 'message-content';

    const header = document.createElement('div');
    header.className = 'message-header';

    const username = document.createElement('span');
    username.className = 'message-username';
    username.textContent = data.username;

    const time = document.createElement('span');
    time.className = 'message-time';
    time.textContent = formatTime(data.timestamp);

    const text = document.createElement('div');
    text.className = 'message-text';
    text.textContent = data.message;

    header.appendChild(username);
    header.appendChild(time);
    content.appendChild(header);
    content.appendChild(text);

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);

    messagesContainer.appendChild(messageDiv);
    scrollToBottom();
}

// Helper Functions
function updateUsersList(users) {
    userCount.textContent = users.length;
    usersList.innerHTML = '';

    users.forEach(username => {
        const userItem = document.createElement('div');
        userItem.className = 'user-item';

        const avatar = document.createElement('div');
        avatar.className = 'user-avatar';
        avatar.textContent = username.charAt(0).toUpperCase();

        const userInfo = document.createElement('div');
        userInfo.className = 'user-info';

        const userName = document.createElement('div');
        userName.className = 'user-name';
        userName.textContent = username;

        const status = document.createElement('div');
        status.className = 'user-status';

        userInfo.appendChild(userName);
        userItem.appendChild(avatar);
        userItem.appendChild(userInfo);
        userItem.appendChild(status);

        usersList.appendChild(userItem);
    });
}

function addMessage(data) {
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message';

    if (data.username === currentUsername) {
        messageDiv.classList.add('own');
    }

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.textContent = data.username.charAt(0).toUpperCase();

    const content = document.createElement('div');
    content.className = 'message-content';

    const header = document.createElement('div');
    header.className = 'message-header';

    const username = document.createElement('span');
    username.className = 'message-username';
    username.textContent = data.username;

    const time = document.createElement('span');
    time.className = 'message-time';
    time.textContent = formatTime(data.timestamp);

    const text = document.createElement('div');
    text.className = 'message-text';
    text.textContent = data.message;

    header.appendChild(username);
    header.appendChild(time);
    content.appendChild(header);
    content.appendChild(text);

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);

    messagesContainer.appendChild(messageDiv);
}

function addSystemMessage(message) {
    const systemMsg = document.createElement('div');
    systemMsg.className = 'system-message';
    systemMsg.textContent = message;
    messagesContainer.appendChild(systemMsg);
    scrollToBottom();
}

function formatTime(timestamp) {
    const date = new Date(timestamp);
    const hours = date.getHours().toString().padStart(2, '0');
    const minutes = date.getMinutes().toString().padStart(2, '0');
    return `${hours}:${minutes}`;
}

function scrollToBottom() {
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Auto-focus on username input
usernameInput.focus();
