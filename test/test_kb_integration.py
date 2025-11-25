#!/usr/bin/env python3
"""
KB Integration Test Script
Kiểm tra xem Insurance Advisor agent có đang sử dụng đúng KB không
"""

import sys
import os
import asyncio
sys.path.insert(0, os.getcwd())

from src.agents import agent_manager
from src.knowledge import knowledge_base
from src.agents.common.tools import get_buildin_tools
from src.utils import logger

import logging
logging.basicConfig(level=logging.INFO)

async def test_kb_integration():
    """Test KB integration với Insurance Advisor"""
    print("=" * 80)
    print("🔍 KIỂM TRA KNOWLEDGE BASE INTEGRATION")
    print("=" * 80)
    
    # 1. Kiểm tra KB nào đang có
    print("\n📚 Step 1: Liệt kê các Knowledge Base hiện có")
    print("-" * 80)
    
    retrievers = knowledge_base.get_retrievers()
    if not retrievers:
        print("❌ KHÔNG có Knowledge Base nào được khởi tạo!")
        print("   Vui lòng kiểm tra:")
        print("   1. Docker containers đang chạy (Milvus, ChromaDB)")
        print("   2. KB data đã được ingest chưa")
        return False
    
    print(f"✅ Tìm thấy {len(retrievers)} Knowledge Base(s):")
    for kb_id, kb_info in retrievers.items():
        print(f"   - ID: {kb_id}")
        print(f"     Name: {kb_info.get('name', 'N/A')}")
        print(f"     Type: {kb_info.get('type', 'N/A')}")
        print(f"     Description: {kb_info.get('description', 'N/A')[:80]}...")
    
    # 2. Kiểm tra tools có được tạo cho KB không
    print("\n🛠️  Step 2: Kiểm tra KB Tools")
    print("-" * 80)
    
    all_tools = get_buildin_tools()
    kb_tools = [t for t in all_tools if hasattr(t, 'metadata') and 
                t.metadata and 'knowledgebase' in t.metadata.get('tag', [])]
    
    if not kb_tools:
        print("❌ KHÔNG có KB tool nào được tạo!")
        return False
    
    print(f"✅ Tìm thấy {len(kb_tools)} KB tool(s):")
    for tool in kb_tools:
        print(f"   - Tool Name: {tool.name}")
        print(f"     Description: {tool.description[:100]}...")
    
    # 3. Kiểm tra Insurance Advisor có những tools nào
    print("\n👔 Step 3: Kiểm tra Insurance Advisor Agent")
    print("-" * 80)
    
    try:
        insurance_agent = agent_manager.get_agent("InsuranceAdvisorAgent")
        if not insurance_agent:
            print("❌ Không tìm thấy InsuranceAdvisorAgent!")
            return False
        
        print(f"✅ Tìm thấy agent: {insurance_agent.name}")
        
        # Lấy tools của agent
        if hasattr(insurance_agent, 'get_tools'):
            agent_tools = insurance_agent.get_tools()
            print(f"   Agent có {len(agent_tools)} tool(s)")
            
            # Check xem có KB tools không
            agent_kb_tools = [t for t in agent_tools if hasattr(t, 'metadata') and 
                            t.metadata and 'knowledgebase' in t.metadata.get('tag', [])]
            
            if not agent_kb_tools:
                print("   ⚠️  WARNING: Agent KHÔNG có KB tool nào!")
                print("   Danh sách tools của agent:")
                for t in agent_tools:
                    print(f"     - {t.name}")
            else:
                print(f"   ✅ Agent có {len(agent_kb_tools)} KB tool(s):")
                for t in agent_kb_tools:
                    print(f"     - {t.name}")
        
    except Exception as e:
        print(f"❌ Lỗi khi kiểm tra agent: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 4. Test thử query vào KB
    print("\n🔎 Step 4: Test Query vào Knowledge Base")
    print("-" * 80)
    
    test_queries = [
        "bảo hiểm nhân thọ",
        "quyền lợi",
        "bồi thường"
    ]
    
    for kb_id, kb_info in list(retrievers.items())[:1]:  # Chỉ test KB đầu tiên
        retriever = kb_info.get('retriever')
        if not retriever:
            continue
        
        print(f"\n📖 Testing KB: {kb_info.get('name')}")
        
        for query in test_queries:
            try:
                print(f"   Query: '{query}'")
                
                # Try async first
                if asyncio.iscoroutinefunction(retriever):
                    result = await retriever(query)
                else:
                    result = retriever(query)
                
                if isinstance(result, list):
                    print(f"   ✅ Trả về {len(result)} kết quả")
                    if result and len(result) > 0:
                        # Show first result
                        first = result[0]
                        if hasattr(first, 'page_content'):
                            content = first.page_content[:150]
                        elif isinstance(first, dict):
                            content = str(first)[:150]
                        else:
                            content = str(first)[:150]
                        print(f"      Preview: {content}...")
                elif isinstance(result, str):
                    print(f"   ✅ Trả về string: {result[:150]}...")
                else:
                    print(f"   ⚠️  Trả về type khác: {type(result)}")
                
            except Exception as e:
                print(f"   ❌ Query thất bại: {e}")
    
    # 5. Summary
    print("\n" + "=" * 80)
    print("📊 TÓM TẮT")
    print("=" * 80)
    print(f"✅ Knowledge Bases: {len(retrievers)}")
    print(f"✅ KB Tools: {len(kb_tools)}")
    print(f"✅ Agent KB Tools: {len(agent_kb_tools) if 'agent_kb_tools' in locals() else 'N/A'}")
    
    if len(retrievers) > 0 and len(kb_tools) > 0 and len(agent_kb_tools) > 0:
        print("\n🎉 KẾT LUẬN: KB Integration hoạt động ĐÚNG!")
        print("   Agent có thể truy cập KB để trả lời câu hỏi.")
        return True
    else:
        print("\n⚠️  KẾT LUẬN: KB Integration CÓ VẤN ĐỀ!")
        print("   Cần kiểm tra lại cấu hình.")
        return False

if __name__ == "__main__":
    result = asyncio.run(test_kb_integration())
    sys.exit(0 if result else 1)
