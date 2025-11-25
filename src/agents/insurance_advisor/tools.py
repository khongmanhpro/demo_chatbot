from typing import Any

from src.agents.common import get_buildin_tools
from src.agents.common.subagents import calc_agent_tool


def get_tools() -> list[Any]:
    """Lấy tất cả các công cụ có thể chạy"""
    tools = get_buildin_tools()
    tools.append(calc_agent_tool)
    return tools
