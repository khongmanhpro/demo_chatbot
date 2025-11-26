import asyncio
import os
import sys

# Add project root to path
sys.path.append(os.getcwd())

from src.agents.insurance_advisor.graph import InsuranceAdvisorAgent
from langchain_core.messages import HumanMessage

async def test_agent_fiss_integration():
    print("🚀 Starting Agent FISS Integration Test...")
    
    # Initialize Agent
    agent = InsuranceAdvisorAgent()
    
    # Test Query: Policy Lookup
    query = "Tra cứu hợp đồng của số điện thoại 0943223470"
    print(f"\n👤 User: {query}")
    
    messages = [HumanMessage(content=query)]
    
    print("\n🤖 Agent Response Stream:")
    full_response = ""
    async for chunk in agent.stream_messages(messages, configurable={"thread_id": "test_thread_1"}):
        if hasattr(chunk, "content"):
            print(chunk.content, end="", flush=True)
            full_response += chunk.content
            
    print("\n\n✅ Test Complete.")
    
    # Verification
    if "Danh sách hợp đồng" in full_response or "Mã HĐ" in full_response:
        print("🎉 SUCCESS: Agent successfully retrieved policy info!")
    else:
        print("❌ FAILURE: Agent did not retrieve policy info.")

if __name__ == "__main__":
    asyncio.run(test_agent_fiss_integration())
