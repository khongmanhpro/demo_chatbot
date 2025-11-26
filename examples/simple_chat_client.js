#!/usr/bin/env node
/**
 * Simple Chat Client for Insurance Advisor Agent
 * Usage: node simple_chat_client.js "Câu hỏi của bạn"
 */

const https = require('https');

const API_URL = 'http://localhost:5050/api/chat/agent/InsuranceAdvisorAgent';
const TOKEN = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwiZXhwIjoxNzY0NzY5ODkzfQ.vKJgBOSZ4Gc7ZnqcbtEXD8CH5a7BhKw-3Alko7VwWcg';

async function chat(query) {
  const url = new URL(API_URL);
  
  const options = {
    hostname: url.hostname,
    port: url.port || 80,
    path: url.pathname,
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${TOKEN}`,
      'Content-Type': 'application/json',
    },
  };

  const data = JSON.stringify({
    query: query,
    config: { thread_id: `cli-${Date.now()}` },
    meta: {},
    image_content: null,
  });

  return new Promise((resolve, reject) => {
    const req = (url.protocol === 'https:' ? https : require('http')).request(options, (res) => {
      console.log('\n📤 Câu hỏi:', query);
      console.log('📥 Trả lời:\n');
      
      let fullResponse = '';
      
      res.on('data', (chunk) => {
        const lines = chunk.toString().split('\n').filter(l => l.trim());
        
        for (const line of lines) {
          try {
            const parsed = JSON.parse(line);
            
            if (parsed.status === 'loading' && parsed.response) {
              process.stdout.write(parsed.response);
              fullResponse += parsed.response;
            } else if (parsed.status === 'finished') {
              console.log('\n\n✅ Hoàn thành!');
              console.log(`⏱️  Thời gian: ${parsed.meta?.time_cost?.toFixed(2)}s`);
            }
          } catch (e) {
            // Ignore parse errors
          }
        }
      });

      res.on('end', () => resolve(fullResponse));
    });

    req.on('error', reject);
    req.write(data);
    req.end();
  });
}

// Main
const query = process.argv[2] || 'Bảo hiểm TNDS là gì?';
chat(query).catch(console.error);

