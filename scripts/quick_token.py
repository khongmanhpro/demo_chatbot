import json
import hmac
import hashlib
import base64
import time
import os

# Cấu hình
SECRET_KEY = "yuxi_know_secure_key"  # Default key
AGENT_ID = "InsuranceAdvisorAgent"   # Correct ID

def base64url_encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=')

def create_jwt():
    # Header
    header = {
        "alg": "HS256",
        "typ": "JWT"
    }
    
    # Payload
    now = int(time.time())
    payload = {
        "sub": f"agent_{AGENT_ID}",
        "type": "agent_token",
        "allowed_agents": [AGENT_ID],
        "exp": now + 31536000  # 365 days
    }
    
    # Encode
    encoded_header = base64url_encode(json.dumps(header).encode('utf-8')).decode('utf-8')
    encoded_payload = base64url_encode(json.dumps(payload).encode('utf-8')).decode('utf-8')
    
    # Signature
    signing_input = f"{encoded_header}.{encoded_payload}".encode('utf-8')
    signature = hmac.new(SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
    encoded_signature = base64url_encode(signature).decode('utf-8')
    
    return f"{encoded_header}.{encoded_payload}.{encoded_signature}"

if __name__ == "__main__":
    try:
        # Thử đọc secret từ .env nếu có (để chắc chắn)
        with open('.env', 'r') as f:
            for line in f:
                if line.startswith('JWT_SECRET_KEY='):
                    SECRET_KEY = line.strip().split('=')[1]
                    break
    except:
        pass
        
    print(create_jwt())
