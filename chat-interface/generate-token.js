const jwt = require('jsonwebtoken');

// Cấu hình giống Python backend
const JWT_SECRET_KEY = 'yuxi_know_secure_key';
const JWT_ALGORITHM = 'HS256';

// Tạo AGENT TOKEN - không cần user trong database
// Agent token có type: "agent_token" và allowed_agents list
const payload = {
    sub: 'agent_InsuranceAdvisorAgent',  // agent_{agent_id}
    type: 'agent_token',  // Quan trọng: đánh dấu đây là agent token
    allowed_agents: ['InsuranceAdvisorAgent'],  // Danh sách agents được phép
    exp: Math.floor(Date.now() / 1000) + (365 * 24 * 60 * 60) // 1 năm
};

const token = jwt.sign(payload, JWT_SECRET_KEY, { algorithm: JWT_ALGORITHM });

console.log('Generated Agent Token (không cần user trong database):');
console.log(token);
console.log('\nCopy token này vào server.js DEMO_USER_TOKEN');
console.log('\nPayload:', JSON.stringify(payload, null, 2));
