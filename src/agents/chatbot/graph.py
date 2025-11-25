from langchain.agents import create_agent

from src.agents.common import BaseAgent, load_chat_model
from src.agents.common.mcp import MCP_SERVERS
from src.agents.common.middlewares import (
    DynamicToolMiddleware,
    context_aware_prompt,
    context_based_model,
    context_window_manager,
    inject_attachment_context,
)
from src.agents.common.subagents import calc_agent_tool

from .context import Context
from .tools import get_tools


class ChatbotAgent(BaseAgent):
    name = "Trợ lý thông minh"
    description = "Robot đối thoại cơ bản, có thể trả lời câu hỏi, mặc định không sử dụng công cụ nào, có thể bật các công cụ cần thiết trong cấu hình."
    capabilities = ["file_upload"]  # Hỗ trợ chức năng tải file lên

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.graph = None
        self.checkpointer = None
        self.context_schema = Context

    def get_tools(self):
        """Trả về các công cụ cơ bản"""
        base_tools = get_tools()
        base_tools.append(calc_agent_tool)
        return base_tools

    async def get_graph(self, **kwargs):
        """Xây dựng đồ thị"""
        if self.graph:
            return self.graph

        # Tạo instance middleware công cụ động và truyền vào danh sách tất cả các MCP server có sẵn
        dynamic_tool_middleware = DynamicToolMiddleware(
            base_tools=self.get_tools(), mcp_servers=list(MCP_SERVERS.keys())
        )

        # Tải trước tất cả các MCP tools và đăng ký vào middleware.tools
        await dynamic_tool_middleware.initialize_mcp_tools()

        # Sử dụng create_agent để tạo agent và truyền vào middleware
        graph = create_agent(
            model=load_chat_model("siliconflow/Qwen/Qwen3-235B-A22B-Instruct-2507"),  # Model mặc định, sẽ bị middleware ghi đè
            tools=get_tools(),  # Đăng ký các công cụ cơ bản
            middleware=[
                context_aware_prompt,  # Prompt hệ thống động
                inject_attachment_context,  # Tiêm ngữ cảnh đính kèm (middleware chuẩn LangChain)
                context_based_model,  # Lựa chọn model động
                dynamic_tool_middleware,  # Lựa chọn công cụ động (hỗ trợ đăng ký MCP tools)
                context_window_manager,  # Quản lý context window để tránh vượt quá token limit
            ],
            checkpointer=await self._get_checkpointer(),
        )

        self.graph = graph
        return graph


def main():
    pass


if __name__ == "__main__":
    main()
    # asyncio.run(main())
