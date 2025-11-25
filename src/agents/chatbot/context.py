from dataclasses import dataclass, field
from typing import Annotated

from src.agents.common import BaseContext, gen_tool_info
from src.agents.common.mcp import MCP_SERVERS

from .tools import get_tools


@dataclass(kw_only=True)
class Context(BaseContext):
    tools: Annotated[list[dict], {"__template_metadata__": {"kind": "tools"}}] = field(
        default_factory=list,
        metadata={
            "name": "Công cụ",
            "options": gen_tool_info(get_tools()),  # Lựa chọn ở đây là tất cả các công cụ
            "description": "Danh sách công cụ",
        },
    )

    mcps: list[str] = field(
        default_factory=list,
        metadata={"name": "MCP Server", "options": list(MCP_SERVERS.keys()), "description": "Danh sách MCP server"},
    )
