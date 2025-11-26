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
from .quick_responses import get_quick_response
from src.knowledge.redis_cache import get_redis_cache
from src.utils import logger
from langchain.messages import AIMessageChunk
import asyncio
import hashlib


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

        tools = self.get_tools()
        
        dynamic_tool_middleware = DynamicToolMiddleware(
            base_tools=tools, mcp_servers=list(MCP_SERVERS.keys())
        )
        await dynamic_tool_middleware.initialize_mcp_tools()

        graph = create_agent(
            model=load_chat_model("openai/gpt-4o-mini"),
            tools=tools,
            middleware=[
                context_aware_prompt,
                inject_attachment_context,
                context_based_model,
                dynamic_tool_middleware,
                context_window_manager,
            ],
            checkpointer=await self._get_checkpointer(),
        )

        self.graph = graph
        return graph

    async def stream_messages(self, messages: list[str], input_context=None, **kwargs):
        """Override stream_messages with quick responses + caching"""
        if not messages:
            async for item in super().stream_messages(messages, input_context, **kwargs):
                yield item
            return

        query = messages[-1]
        if hasattr(query, 'content'):
            query = query.content
        query = str(query)

        # 1. Try quick response (instant, no KB query)
        quick_answer = get_quick_response(query)
        if quick_answer:
            logger.info(f"⚡ Quick response: {query[:50]}...")
            chunk_size = 50
            for i in range(0, len(quick_answer), chunk_size):
                yield AIMessageChunk(content=quick_answer[i:i+chunk_size]), {"quick": True}
                await asyncio.sleep(0.003)
            return

        # 2. Try Redis cache
        prompt_hash = hashlib.md5(self.context_schema.system_prompt.encode()).hexdigest()
        metadata_filter = {"prompt_version": prompt_hash}
        
        try:
            cache = await get_redis_cache()
            cached_answer = await cache.get(query, metadata_filter=metadata_filter)
            
            if cached_answer:
                logger.info(f"✅ Redis Cache HIT: {query[:50]}...")
                chunk_size = 100
                for i in range(0, len(cached_answer), chunk_size):
                    yield AIMessageChunk(content=cached_answer[i:i+chunk_size]), {"cached": True}
                    await asyncio.sleep(0.005)
                return
        except Exception as e:
            logger.warning(f"Redis cache failed, continue without cache: {e}")

        # Cache MISS - generate
        full_response = ""
        try:
            async for msg, metadata in super().stream_messages(messages, input_context, **kwargs):
                yield msg, metadata
                # Chỉ lưu AI response, bỏ qua tool messages
                if isinstance(msg, AIMessageChunk) and hasattr(msg, 'content') and msg.content:
                    full_response += msg.content
            
            # Save to Redis cache
            if full_response:
                try:
                    cache = await get_redis_cache()
                    await cache.set(query, full_response, metadata={"prompt_version": prompt_hash})
                except Exception as e:
                    logger.warning(f"Redis cache save failed (non-critical): {e}")
                    
        except Exception as e:
            logger.error(f"Error in stream_messages: {e}")
            raise e
