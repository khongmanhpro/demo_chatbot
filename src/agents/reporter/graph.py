from langchain.agents import create_agent

from src import config
from src.agents.common import BaseAgent, get_mcp_tools, load_chat_model
from src.agents.common.middlewares import (
    context_aware_prompt,
    context_based_model,
    context_window_manager,
)
from src.agents.common.toolkits.mysql import get_mysql_tools
from src.utils import logger

_mcp_servers = {
    "mcp-server-chart": {
        "url": "https://mcp.api-inference.modelscope.net/9993ae42524c4c/mcp",
        "transport": "streamable_http",
    },
}


class SqlReporterAgent(BaseAgent):
    name = "Trợ lý báo cáo database"
    description = "Một agent trợ lý có thể tạo báo cáo SQL query. Đồng thời gọi Charts MCP để tạo biểu đồ."

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def get_tools(self):
        chart_tools = await get_mcp_tools("mcp-server-chart", additional_servers=_mcp_servers)
        mysql_tools = get_mysql_tools()
        return chart_tools + mysql_tools

    async def get_graph(self, **kwargs):
        if self.graph:
            return self.graph

        # Tạo SqlReporterAgent
        graph = create_agent(
            model=load_chat_model(config.default_model),  # Model mặc định, sẽ bị middleware ghi đè
            tools=await self.get_tools(),
            middleware=[
                context_aware_prompt,
                context_based_model,
                context_window_manager,  # Quản lý context window để tránh vượt quá token limit
            ],
            checkpointer=await self._get_checkpointer(),
        )

        self.graph = graph
        logger.info("SqlReporterAgent đã được build thành công")
        return graph
