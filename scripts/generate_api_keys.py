#!/usr/bin/env python3
"""
Script tạo API keys cho các agents và lưu vào .env
"""
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.utils.auth_utils import AuthUtils


def generate_agent_keys():
    """Tạo API keys cho tất cả agents"""
    
    # Danh sách agents cần tạo key
    agents = [
        {
            "id": "InsuranceAdvisorAgent",  # Updated to match actual Agent ID
            "name": "Insurance Advisor Agent",
            "expires_days": 365
        },
        # Thêm agents khác ở đây nếu cần
        # {
        #     "id": "customer_service",
        #     "name": "Customer Service Agent",
        #     "expires_days": 365
        # },
    ]
    
    print("\n" + "="*70)
    print("🔑 GENERATING API KEYS FOR AGENTS")
    print("="*70 + "\n")
    
    env_lines = []
    
    for agent in agents:
        agent_id = agent["id"]
        agent_name = agent["name"]
        expires_days = agent["expires_days"]
        
        # Tạo token
        token = AuthUtils.create_agent_token(agent_id, expires_days=expires_days)
        
        # Tạo env variable name (uppercase, replace - with _)
        env_var_name = f"AGENT_API_KEY_{agent_id.upper().replace('-', '_')}"
        
        print(f"✅ {agent_name}")
        print(f"   Agent ID: {agent_id}")
        print(f"   Env Variable: {env_var_name}")
        print(f"   Expires: {expires_days} days")
        print(f"   Token: {token[:50]}...")
        print()
        
        # Lưu vào list
        env_lines.append(f"\n# {agent_name} API Key (expires in {expires_days} days)")
        env_lines.append(f"{env_var_name}={token}")
    
    # Đọc .env hiện tại
    env_file = ".env"
    existing_content = ""
    
    if os.path.exists(env_file):
        with open(env_file, 'r') as f:
            existing_content = f.read()
    
    # Kiểm tra xem đã có section API Keys chưa
    if "# === AGENT API KEYS ===" in existing_content:
        # Xóa section cũ
        lines = existing_content.split('\n')
        new_lines = []
        skip = False
        
        for line in lines:
            if line.strip() == "# === AGENT API KEYS ===":
                skip = True
            elif skip and line.strip().startswith("#") and "===" in line:
                skip = False
                continue
            elif not skip:
                new_lines.append(line)
        
        existing_content = '\n'.join(new_lines).rstrip()
    
    # Thêm section mới
    new_content = existing_content + "\n\n# === AGENT API KEYS ===\n"
    new_content += "# Auto-generated API keys for agents\n"
    new_content += "# DO NOT commit these keys to Git!\n"
    new_content += '\n'.join(env_lines)
    new_content += "\n# === END AGENT API KEYS ===\n"
    
    # Ghi vào file
    with open(env_file, 'w') as f:
        f.write(new_content)
    
    print("="*70)
    print(f"✅ API keys đã được lưu vào {env_file}")
    print("="*70)
    print("\n⚠️  QUAN TRỌNG:")
    print("   - Thêm .env vào .gitignore để không commit keys")
    print("   - Restart server để áp dụng: docker compose restart api-dev")
    print("="*70 + "\n")


if __name__ == "__main__":
    generate_agent_keys()
