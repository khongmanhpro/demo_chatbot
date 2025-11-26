#!/usr/bin/env python3
"""
Script để test agent token
Sử dụng: python scripts/test_agent_token.py <token>
"""

import sys
import requests
import json
from pathlib import Path

# Thêm root directory vào path
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from server.utils.auth_utils import AuthUtils


def test_token(token: str):
    """Test agent token"""
    print("=" * 60)
    print("🔍 KIỂM TRA TOKEN")
    print("=" * 60)
    
    # Decode token để xem thông tin
    try:
        payload = AuthUtils.verify_access_token(token)
        print("\n✅ Token hợp lệ!")
        print(f"   Sub: {payload.get('sub')}")
        print(f"   Type: {payload.get('type', 'user_token')}")
        print(f"   Allowed Agents: {payload.get('allowed_agents', [])}")
        print(f"   Exp: {payload.get('exp')}")
    except ValueError as e:
        print(f"\n❌ Token không hợp lệ: {e}")
        return False
    
    # Test API call
    print("\n" + "=" * 60)
    print("🧪 TEST API CALL")
    print("=" * 60)
    
    agent_id = "InsuranceAdvisorAgent"
    url = f"http://localhost:5050/api/chat/agent/{agent_id}"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    data = {
        "query": "Xin chào",
        "config": {
            "thread_id": "test-token-123"
        }
    }
    
    print(f"\n📤 Request:")
    print(f"   URL: {url}")
    print(f"   Method: POST")
    print(f"   Query: {data['query']}")
    
    try:
        response = requests.post(url, headers=headers, json=data, stream=True, timeout=30)
        
        print(f"\n📥 Response:")
        print(f"   Status Code: {response.status_code}")
        
        if response.status_code == 200:
            print("   ✅ Success! Streaming response:")
            print("   " + "-" * 56)
            
            chunk_count = 0
            for line in response.iter_lines():
                if line:
                    try:
                        chunk = json.loads(line.decode('utf-8'))
                        status = chunk.get("status")
                        content = chunk.get("response", "")
                        
                        if status == "streaming" and content:
                            print(content, end="", flush=True)
                            chunk_count += 1
                        elif status == "done":
                            print("\n   " + "-" * 56)
                            print("   ✅ Hoàn thành!")
                            break
                        elif status == "error":
                            print(f"\n   ❌ Lỗi: {chunk.get('message', 'Unknown')}")
                            break
                    except json.JSONDecodeError:
                        continue
            
            if chunk_count == 0:
                print("   (Không có streaming chunks)")
            
        else:
            print(f"   ❌ Error!")
            try:
                error_data = response.json()
                print(f"   Detail: {error_data.get('detail', 'Unknown error')}")
            except:
                print(f"   Response: {response.text[:200]}")
            
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Request failed: {e}")
        return False
    
    print("\n" + "=" * 60)
    return response.status_code == 200


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/test_agent_token.py <token>")
        print("\nExample:")
        print('  python scripts/test_agent_token.py "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."')
        sys.exit(1)
    
    token = sys.argv[1]
    success = test_token(token)
    sys.exit(0 if success else 1)



