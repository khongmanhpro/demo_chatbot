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

from .context import Context
from .tools import get_tools


class InsuranceAdvisorAgent(BaseAgent):
    name = "Chuyên gia Tư vấn Bảo hiểm"
    description = "Chuyên gia tư vấn bảo hiểm, chỉ trả lời dựa trên tài liệu được cung cấp."
    capabilities = ["file_upload"]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.graph = None
        self.checkpointer = None
        self.context_schema = Context

    def get_tools(self):
        """Trả về các công cụ cơ bản"""
        return get_tools()

    async def get_graph(self, **kwargs):
        """Xây dựng đồ thị"""
        if self.graph:
            return self.graph

        dynamic_tool_middleware = DynamicToolMiddleware(
            base_tools=self.get_tools(), mcp_servers=list(MCP_SERVERS.keys())
        )
        await dynamic_tool_middleware.initialize_mcp_tools()

        graph = create_agent(
            model=load_chat_model("siliconflow/Qwen/Qwen3-235B-A22B-Instruct-2507"),
            tools=get_tools(),
            middleware=[
                context_aware_prompt,
                inject_attachment_context,
                context_based_model,
                dynamic_tool_middleware,
                context_window_manager,  # Quản lý context window để tránh vượt quá token limit
            ],
            checkpointer=await self._get_checkpointer(),
        )

        self.graph = graph
        return graph
