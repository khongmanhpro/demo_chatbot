#!/usr/bin/env python3
"""
Script để liệt kê tất cả Agent IDs có sẵn trong hệ thống
Sử dụng: python scripts/list_agents.py
"""

import sys
from pathlib import Path

# Thêm root directory vào path
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))


def list_agents_from_code():
    """Liệt kê agents từ code (hardcoded list)"""
    AVAILABLE_AGENTS = [
        "InsuranceAdvisorAgent",
        "ChatbotAgent",
        "MiniAgent",
        "SqlReporterAgent",
        "DeepAgent"
    ]
    
    print("=" * 60)
    print("📋 DANH SÁCH AGENT IDs (Từ Code)")
    print("=" * 60)
    
    for idx, agent_id in enumerate(AVAILABLE_AGENTS, 1):
        print(f"{idx}. {agent_id}")
    
    print("=" * 60)
    return AVAILABLE_AGENTS


def list_agents_from_runtime():
    """Liệt kê agents từ runtime (qua AgentManager)"""
    try:
        from src.agents import agent_manager
        
        print("\n" + "=" * 60)
        print("📋 DANH SÁCH AGENT IDs (Từ Runtime)")
        print("=" * 60)
        
        agents = agent_manager.get_agents()
        
        if not agents:
            print("⚠️  Không tìm thấy agent nào trong runtime")
            return []
        
        agent_ids = []
        for idx, agent in enumerate(agents, 1):
            agent_id = agent.__class__.__name__
            agent_ids.append(agent_id)
            print(f"{idx}. {agent_id}")
            print(f"   Name: {getattr(agent, 'name', 'N/A')}")
            print(f"   Description: {getattr(agent, 'description', 'N/A')}")
            print()
        
        print("=" * 60)
        return agent_ids
        
    except Exception as e:
        print(f"⚠️  Không thể lấy agents từ runtime: {e}")
        return []


def list_agents_from_api():
    """Hướng dẫn cách lấy agents qua API"""
    print("\n" + "=" * 60)
    print("📋 CÁCH LẤY AGENT IDs QUA API")
    print("=" * 60)
    print("""
1. Qua FastAPI Docs (http://localhost:5050/docs):
   - Tìm endpoint: GET /api/chat/agent
   - Click "Try it out"
   - Click "Execute"
   - Response sẽ chứa danh sách agents với field "id"

2. Qua curl:
   curl -X GET "http://localhost:5050/api/chat/agent" \\
     -H "Authorization: Bearer <your_token>"

3. Response format:
   {
     "agents": [
       {
         "id": "InsuranceAdvisorAgent",
         "name": "Chuyên gia Tư vấn Bảo hiểm",
         "description": "...",
         ...
       }
     ]
   }
    """)
    print("=" * 60)


def main():
    """Main function"""
    print("\n" + "=" * 60)
    print("🔍 TÌM KIẾM AGENT IDs")
    print("=" * 60)
    
    # Cách 1: Từ code
    code_agents = list_agents_from_code()
    
    # Cách 2: Từ runtime
    runtime_agents = list_agents_from_runtime()
    
    # Cách 3: Hướng dẫn qua API
    list_agents_from_api()
    
    # Tổng kết
    print("\n" + "=" * 60)
    print("📊 TỔNG KẾT")
    print("=" * 60)
    
    if runtime_agents:
        print(f"✅ Tìm thấy {len(runtime_agents)} agents trong runtime:")
        for agent_id in runtime_agents:
            print(f"   - {agent_id}")
    else:
        print(f"📝 Danh sách agents từ code ({len(code_agents)} agents):")
        for agent_id in code_agents:
            print(f"   - {agent_id}")
    
    print("\n💡 Agent ID được sử dụng để:")
    print("   - Tạo agent token: python scripts/generate_agent_token.py <agent_id>")
    print("   - Gọi API chat: POST /api/chat/agent/{agent_id}")
    print("   - Xem thông tin agent: GET /api/chat/agent/{agent_id}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()



