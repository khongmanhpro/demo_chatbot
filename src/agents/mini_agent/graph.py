from langchain.agents import create_agent

from src import config
from src.agents.common import BaseAgent, get_buildin_tools, load_chat_model
from src.agents.common.middlewares import (
    context_aware_prompt,
    context_based_model,
    context_window_manager,
)


class MiniAgent(BaseAgent):
    name = "Agent Demo"
    description = "Một ví dụ agent dựa trên các tool có sẵn"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def get_tools(self):
        return get_buildin_tools()

    async def get_graph(self, **kwargs):
        if self.graph:
            return self.graph

        # Tạo MiniAgent
        graph = create_agent(
            model=load_chat_model(config.default_model),  # Thực tế sẽ bị ghi đè
            tools=self.get_tools(),
            middleware=[
                context_aware_prompt,
                context_based_model,
                context_window_manager,  # Quản lý context window để tránh vượt quá token limit
            ],
            checkpointer=await self._get_checkpointer(),
        )

        self.graph = graph
        return graph
