#!/usr/bin/env python3
"""
Script để tạo token cho các agents

Usage:
    python scripts/generate_agent_token.py InsuranceAdvisorAgent
    python scripts/generate_agent_token.py InsuranceAdvisorAgent --days 730
"""

import argparse
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from server.utils.auth_utils import AuthUtils


# Danh sách agents có sẵn
AVAILABLE_AGENTS = [
    "InsuranceAdvisorAgent",
    "ChatbotAgent",
    "MiniAgent",
    "SqlReporterAgent",
    "DeepAgent"
]


def main():
    parser = argparse.ArgumentParser(
        description="Tạo token cho agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Tạo token cho InsuranceAdvisorAgent (hết hạn sau 365 ngày)
  python scripts/generate_agent_token.py InsuranceAdvisorAgent
  
  # Tạo token hết hạn sau 730 ngày (2 năm)
  python scripts/generate_agent_token.py InsuranceAdvisorAgent --days 730
  
  # Xem danh sách agents có sẵn
  python scripts/generate_agent_token.py --list
        """
    )
    
    parser.add_argument(
        "agent_id",
        nargs="?",
        help="ID của agent cần tạo token"
    )
    
    parser.add_argument(
        "--days",
        type=int,
        default=365,
        help="Số ngày token có hiệu lực (mặc định: 365 ngày)"
    )
    
    parser.add_argument(
        "--list",
        action="store_true",
        help="Hiển thị danh sách agents có sẵn"
    )
    
    args = parser.parse_args()
    
    # List agents
    if args.list:
        print("📋 Danh sách agents có sẵn:")
        print()
        for i, agent in enumerate(AVAILABLE_AGENTS, 1):
            print(f"  {i}. {agent}")
        print()
        print("Sử dụng: python scripts/generate_agent_token.py <agent_id>")
        return
    
    # Validate agent_id
    if not args.agent_id:
        parser.print_help()
        sys.exit(1)
    
    agent_id = args.agent_id
    
    if agent_id not in AVAILABLE_AGENTS:
        print(f"❌ Agent '{agent_id}' không tồn tại!")
        print()
        print("Danh sách agents có sẵn:")
        for agent in AVAILABLE_AGENTS:
            print(f"  - {agent}")
        sys.exit(1)
    
    # Generate token
    print(f"🔐 Tạo token cho agent: {agent_id}")
    print(f"⏳ Thời hạn: {args.days} ngày")
    print()
    
    token = AuthUtils.create_agent_token(agent_id, expires_days=args.days)
    
    print("✅ Token đã được tạo thành công!")
    print()
    print("=" * 80)
    print(token)
    print("=" * 80)
    print()
    print("📝 Hướng dẫn sử dụng:")
    print()
    print("  1. Lưu token này vào hệ thống backend của bạn")
    print("  2. Khi gọi API, thêm header:")
    print()
    print(f"     Authorization: Bearer {token[:50]}...")
    print()
    print("  3. Example với curl:")
    print()
    print(f'     curl -X POST "http://localhost:5050/api/chat/agent/{agent_id}" \\')
    print(f'       -H "Authorization: Bearer {token}" \\')
    print('       -H "Content-Type: application/json" \\')
    print('       -d \'{"query": "Your question", "config": {"thread_id": "test-123"}}\'')
    print()


if __name__ == "__main__":
    main()
