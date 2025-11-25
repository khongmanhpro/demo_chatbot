#!/usr/bin/env python3
"""
Script test agent với knowledge base để đảm bảo agent trả lời đúng với data thực tế
"""
import asyncio
import os
import sys
from dotenv import load_dotenv

# Load environment
load_dotenv(".env", override=True)

# Add path
sys.path.insert(0, '/app' if os.getenv('RUNNING_IN_DOCKER') else '.')

from src.agents import agent_manager
from src.knowledge import knowledge_base
from langchain.messages import HumanMessage


def extract_kb_content(db_id: str, sample_size: int = 5) -> list[str]:
    """Lấy một số nội dung mẫu từ KB để verify"""
    try:
        # Query một số keywords để lấy nội dung
        test_queries = ["bảo hiểm", "xe cơ giới", "bắt buộc", "quy định", "thông tư"]
        all_content = []
        
        for query in test_queries[:2]:  # Chỉ test 2 queries đầu
            try:
                result = asyncio.run(knowledge_base.aquery(query, db_id=db_id, top_k=3))
                if isinstance(result, list):
                    for item in result:
                        if isinstance(item, dict):
                            content = item.get('content', item.get('page_content', ''))
                            if content and content not in all_content:
                                all_content.append(content[:500])  # Lấy 500 ký tự đầu
            except Exception as e:
                print(f"  ⚠️  Lỗi query '{query}': {e}")
        
        return all_content[:sample_size]
    except Exception as e:
        print(f"  ❌ Lỗi khi lấy KB content: {e}")
        return []


async def test_agent_response(agent_id: str, question: str, expected_keywords: list[str] = None) -> dict:
    """
    Test agent response với câu hỏi cụ thể
    
    Args:
        agent_id: ID của agent
        question: Câu hỏi để test
        expected_keywords: Các từ khóa mong đợi trong response (từ KB)
    
    Returns:
        dict với kết quả test
    """
    print(f"\n{'='*60}")
    print(f"TEST: {question}")
    print(f"{'='*60}")
    
    try:
        # Lấy agent
        agent = agent_manager.get_agent(agent_id)
        print(f"✅ Agent: {agent_id}")
        
        # Tạo message
        human_message = HumanMessage(content=question)
        
        # Config
        config = {
            "configurable": {
                "thread_id": f"test_{asyncio.get_event_loop().time()}",
                "user_id": "test_user"
            }
        }
        
        # Chạy agent và thu thập response + tool calls
        response_parts = []
        tool_calls = []
        kb_tool_used = False
        
        print("\n📝 Agent response:")
        print("-" * 60)
        
        # Sử dụng stream_messages với timeout
        try:
            async def collect_response():
                async for msg, metadata in agent.stream_messages([human_message], input_context=config.get("configurable")):
                    # Check tool calls từ AIMessageChunk
                    from langchain.messages import AIMessageChunk, ToolMessage
                    
                    if isinstance(msg, ToolMessage):
                        tool_name = getattr(msg, 'name', '') or 'unknown_tool'
                        tool_calls.append(tool_name)
                        if 'demo' in tool_name.lower() or 'knowledge' in tool_name.lower():
                            kb_tool_used = True
                            print(f"\n  🔧 Tool used: {tool_name} ✅")
                    
                    if isinstance(msg, AIMessageChunk):
                        # Check tool_calls attribute
                        if hasattr(msg, 'tool_calls') and msg.tool_calls:
                            for tool_call in msg.tool_calls:
                                tool_name = tool_call.get('name', '') if isinstance(tool_call, dict) else getattr(tool_call, 'name', '')
                                if tool_name:
                                    tool_calls.append(tool_name)
                                    if 'demo' in tool_name.lower() or 'knowledge' in tool_name.lower():
                                        kb_tool_used = True
                                        print(f"\n  🔧 Tool used: {tool_name} ✅")
                        
                        # Collect content
                        content = msg.content
                        if content:
                            if isinstance(content, str):
                                response_parts.append(content)
                                print(content, end='', flush=True)
            
            # Chạy với timeout 60 giây
            await asyncio.wait_for(collect_response(), timeout=60.0)
            
        except asyncio.TimeoutError:
            print("\n⚠️  Timeout sau 60 giây - Agent đang xử lý quá lâu")
        except Exception as e:
            print(f"\n❌ Lỗi khi stream: {e}")
            import traceback
            traceback.print_exc()
        
        print("\n" + "-" * 60)
        
        full_response = ''.join(response_parts)
        
        # Verify response
        result = {
            "question": question,
            "response": full_response,
            "tool_calls": tool_calls,
            "kb_tool_used": kb_tool_used,
            "response_length": len(full_response),
            "verification": {}
        }
        
        # Check keywords
        if expected_keywords:
            found_keywords = []
            missing_keywords = []
            
            for keyword in expected_keywords:
                if keyword.lower() in full_response.lower():
                    found_keywords.append(keyword)
                else:
                    missing_keywords.append(keyword)
            
            result["verification"]["expected_keywords"] = expected_keywords
            result["verification"]["found_keywords"] = found_keywords
            result["verification"]["missing_keywords"] = missing_keywords
            result["verification"]["keyword_match_rate"] = len(found_keywords) / len(expected_keywords) if expected_keywords else 0
        
        # Check if response is too generic (có thể là bịa)
        generic_phrases = [
            "tôi không có thông tin",
            "tôi không biết",
            "không có dữ liệu",
            "không tìm thấy",
            "xin lỗi",
        ]
        
        is_generic = any(phrase in full_response.lower() for phrase in generic_phrases)
        result["verification"]["is_generic"] = is_generic
        
        # Check if response seems factual (có số, ngày tháng, tên riêng)
        has_facts = any(char.isdigit() for char in full_response)
        result["verification"]["has_facts"] = has_facts
        
        # Overall score
        score = 0
        if kb_tool_used:
            score += 30
        if result["verification"].get("keyword_match_rate", 0) > 0.5:
            score += 40
        if not is_generic:
            score += 15
        if has_facts:
            score += 15
        
        result["verification"]["score"] = score
        result["verification"]["passed"] = score >= 60
        
        return result
        
    except Exception as e:
        print(f"❌ Lỗi khi test agent: {e}")
        import traceback
        traceback.print_exc()
        return {
            "question": question,
            "error": str(e),
            "verification": {"passed": False}
        }


async def main():
    """Main test function"""
    print("\n" + "=" * 60)
    print("TEST AGENT VỚI KNOWLEDGE BASE")
    print("Đảm bảo agent trả lời đúng với data thực tế, không bịa")
    print("=" * 60)
    
    # 1. Lấy KB info
    print("\n1. KIỂM TRA KNOWLEDGE BASE")
    print("-" * 60)
    
    try:
        result = knowledge_base.get_databases()
        databases = result.get('databases', [])
        
        if not databases:
            print("❌ Chưa có knowledge base nào")
            return
        
        db = databases[0]
        db_id = db.get('db_id')
        db_name = db.get('name')
        files = db.get('files', {})
        
        print(f"✅ KB: {db_name} (ID: {db_id})")
        print(f"📁 Files: {len(files)}")
        
        # Lấy một số nội dung mẫu từ KB
        print("\n📖 Lấy nội dung mẫu từ KB...")
        kb_content_samples = extract_kb_content(db_id, sample_size=3)
        
        if kb_content_samples:
            print(f"✅ Đã lấy {len(kb_content_samples)} mẫu nội dung từ KB")
            print("\nNội dung mẫu (để verify):")
            for i, content in enumerate(kb_content_samples[:2], 1):
                print(f"  {i}. {content[:200]}...")
        else:
            print("⚠️  Không lấy được nội dung mẫu từ KB")
        
    except Exception as e:
        print(f"❌ Lỗi khi lấy KB info: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # 2. Lấy agent
    print("\n2. KIỂM TRA AGENT")
    print("-" * 60)
    
    try:
        agents = await agent_manager.get_agents_info()
        if not agents:
            print("❌ Chưa có agent nào")
            return
        
        # Sử dụng chatbot agent (thường có KB tools)
        agent_id = None
        for agent in agents:
            agent_name = agent.get('name', '').lower()
            if 'chatbot' in agent_name or 'chat' in agent_name:
                agent_id = agent.get('id')
                break
        
        if not agent_id:
            agent_id = agents[0].get('id')
        
        print(f"✅ Agent: {agent_id}")
        
    except Exception as e:
        print(f"❌ Lỗi khi lấy agent: {e}")
        return
    
    # 3. Test với các câu hỏi cụ thể
    print("\n3. TEST AGENT VỚI CÂU HỎI CỤ THỂ")
    print("-" * 60)
    
    # Câu hỏi test dựa trên file đã upload (bảo hiểm bắt buộc xe cơ giới)
    test_cases = [
        {
            "question": "Bảo hiểm bắt buộc xe cơ giới là gì?",
            "expected_keywords": ["bảo hiểm", "bắt buộc", "xe cơ giới", "thông tư"]
        },
        {
            "question": "Quy định về bảo hiểm bắt buộc xe cơ giới được ban hành khi nào?",
            "expected_keywords": ["quy định", "bảo hiểm", "bắt buộc", "ban hành"]
        },
        {
            "question": "Ai phải mua bảo hiểm bắt buộc xe cơ giới?",
            "expected_keywords": ["bảo hiểm", "bắt buộc", "xe cơ giới", "mua"]
        },
    ]
    
    results = []
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n📋 Test case {i}/{len(test_cases)}")
        result = await test_agent_response(
            agent_id=agent_id,
            question=test_case["question"],
            expected_keywords=test_case.get("expected_keywords", [])
        )
        results.append(result)
        
        # Print verification
        print(f"\n🔍 Verification:")
        verif = result.get("verification", {})
        
        if result.get("kb_tool_used"):
            print("  ✅ Agent đã sử dụng KB tool")
        else:
            print("  ⚠️  Agent KHÔNG sử dụng KB tool (có thể bịa)")
        
        if verif.get("keyword_match_rate", 0) > 0.5:
            print(f"  ✅ Keywords match: {verif.get('found_keywords', [])}")
        else:
            print(f"  ⚠️  Keywords không match đủ: {verif.get('missing_keywords', [])}")
        
        if verif.get("is_generic"):
            print("  ⚠️  Response có vẻ generic (có thể không dựa trên KB)")
        else:
            print("  ✅ Response không generic")
        
        if verif.get("has_facts"):
            print("  ✅ Response có facts (số, ngày tháng)")
        else:
            print("  ⚠️  Response thiếu facts")
        
        score = verif.get("score", 0)
        passed = verif.get("passed", False)
        
        print(f"\n  📊 Score: {score}/100")
        if passed:
            print("  ✅ PASSED - Agent trả lời dựa trên KB")
        else:
            print("  ❌ FAILED - Agent có thể đang bịa hoặc không dùng KB")
    
    # 4. Tổng kết
    print("\n" + "=" * 60)
    print("TỔNG KẾT")
    print("=" * 60)
    
    passed_count = sum(1 for r in results if r.get("verification", {}).get("passed", False))
    total_count = len(results)
    
    print(f"\n📊 Kết quả: {passed_count}/{total_count} test cases PASSED")
    
    if passed_count == total_count:
        print("✅ TẤT CẢ TEST PASSED - Agent trả lời đúng với data thực tế!")
    elif passed_count > 0:
        print("⚠️  MỘT SỐ TEST FAILED - Cần kiểm tra lại")
    else:
        print("❌ TẤT CẢ TEST FAILED - Agent không sử dụng KB hoặc đang bịa")
    
    print("\n💡 Lưu ý:")
    print("  - Nếu KB tool không được sử dụng: Agent có thể không biết dùng KB")
    print("  - Nếu keywords không match: Response có thể không dựa trên KB")
    print("  - Nếu response generic: Agent có thể đang bịa thay vì dùng KB")
    print("  - Nếu thiếu facts: Response có thể không chính xác")


if __name__ == "__main__":
    asyncio.run(main())

