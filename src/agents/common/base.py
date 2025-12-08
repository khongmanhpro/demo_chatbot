from __future__ import annotations

import importlib.util
import os
import tomllib as tomli
from abc import abstractmethod
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver, aiosqlite
from langgraph.graph.state import CompiledStateGraph

from src import config as sys_config
from src.agents.common.context import BaseContext
from src.utils import logger
from src.utils.exceptions import (
    AgentExecutionError,
    AgentInitializationError,
    DatabaseException,
    is_recoverable_error,
)
from src.utils.retry import retry_async, ExponentialBackoff



class BaseAgent:
    """
    Định nghĩa một Agent cơ bản để các loại graph kế thừa
    """

    name = "base_agent"
    description = "base_agent"
    capabilities: list[str] = []  # Danh sách khả năng của agent, ví dụ ["file_upload", "web_search"] v.v.

    def __init__(self, **kwargs):
        self.graph = None  # will be covered by get_graph
        self.checkpointer = None
        self.context_schema = BaseContext
        self.workdir = Path(sys_config.save_dir) / "agents" / self.module_name
        self.workdir.mkdir(parents=True, exist_ok=True)
        self._metadata_cache = None  # Cache for metadata to avoid repeated file reads

    @property
    def module_name(self) -> str:
        """Get the module name of the agent class."""
        return self.__class__.__module__.split(".")[-2]

    @property
    def id(self) -> str:
        """Get the agent's class name."""
        return self.__class__.__name__

    async def get_info(self):
        # Load metadata from file
        metadata = self.load_metadata()

        # Merge metadata with class attributes, metadata takes precedence
        return {
            "id": self.id,
            "name": metadata.get("name", getattr(self, "name", "Unknown")),
            "description": metadata.get("description", getattr(self, "description", "Unknown")),
            "examples": metadata.get("examples", []),
            "configurable_items": self.context_schema.get_configurable_items(),
            "has_checkpointer": await self.check_checkpointer(),
            "capabilities": getattr(self, "capabilities", []),  # Danh sách khả năng của agent
        }

    async def get_config(self):
        return self.context_schema.from_file(module_name=self.module_name)

    async def stream_values(self, messages: list[str], input_context=None, **kwargs):
        graph = await self.get_graph()
        context = self.context_schema.from_file(module_name=self.module_name, input_context=input_context)
        for event in graph.astream({"messages": messages}, stream_mode="values", context=context):
            yield event["messages"]

    async def stream_messages(self, messages: list[str], input_context=None, **kwargs):
        try:
            graph = await self.get_graph()
            context = self.context_schema.from_file(module_name=self.module_name, input_context=input_context)
            logger.debug(f"stream_messages: {context}")
            
            # Trích xuất attachments từ input_context (nếu có)
            attachments = (input_context or {}).get("attachments", [])
            
            # Prepare config
            input_config = {"configurable": input_context or {}, "recursion_limit": 100}
            
            # Merge configurable from kwargs if present
            if "configurable" in kwargs:
                input_config["configurable"].update(kwargs["configurable"])
                
            # Allow other config overrides
            if "recursion_limit" in kwargs:
                input_config["recursion_limit"] = kwargs["recursion_limit"]

            async for msg, metadata in graph.astream(
                {"messages": messages, "attachments": attachments},
                stream_mode="messages",
                context=context,
                config=input_config,
            ):
                yield msg, metadata
                
        except Exception as e:
            logger.error(f"Error in stream_messages for agent {self.name}: {e}")
            if not isinstance(e, (AgentExecutionError, AgentInitializationError)):
                raise AgentExecutionError(
                    agent_id=self.name,
                    step="stream_messages",
                    reason=str(e)
                ) from e
            raise

    @retry_async(
        max_attempts=3,
        strategy=ExponentialBackoff(base=1.0, max_wait=30.0),
        retry_on=(DatabaseException,),
    )
    async def invoke_messages(self, messages: list[str], input_context=None, **kwargs):
        try:
            graph = await self.get_graph()
            context = self.context_schema.from_file(module_name=self.module_name, input_context=input_context)
            logger.debug(f"invoke_messages: {context}")

            # Trích xuất attachments từ input_context (nếu có)
            attachments = (input_context or {}).get("attachments", [])
            input_config = {"configurable": input_context, "recursion_limit": 100}

            msg = await graph.ainvoke(
                {"messages": messages, "attachments": attachments}, context=context, config=input_config
            )
            return msg
            
        except Exception as e:
            logger.error(f"Error in invoke_messages for agent {self.name}: {e}")
            if is_recoverable_error(e):
                raise  # Let retry decorator handle it
                
            if not isinstance(e, (AgentExecutionError, AgentInitializationError)):
                raise AgentExecutionError(
                    agent_id=self.name,
                    step="invoke_messages",
                    reason=str(e)
                ) from e
            raise

    async def check_checkpointer(self):
        app = await self.get_graph()
        if not hasattr(app, "checkpointer") or app.checkpointer is None:
            logger.warning(f"Graph của agent {self.name} chưa được cấu hình checkpointer, không thể lấy lịch sử")
            return False
        return True

    async def get_history(self, user_id, thread_id) -> list[dict]:
        """Lấy lịch sử tin nhắn"""
        try:
            app = await self.get_graph()

            if not await self.check_checkpointer():
                return []

            config = {"configurable": {"thread_id": thread_id, "user_id": user_id}}
            state = await app.aget_state(config)

            result = []
            if state:
                messages = state.values.get("messages", [])
                for msg in messages:
                    if hasattr(msg, "model_dump"):
                        msg_dict = msg.model_dump()  # Chuyển đổi sang dictionary
                    else:
                        msg_dict = dict(msg) if hasattr(msg, "__dict__") else {"content": str(msg)}
                    result.append(msg_dict)

            return result

        except Exception as e:
            logger.error(f"Lỗi khi lấy lịch sử tin nhắn của agent {self.name}: {e}")
            # Return empty list instead of raising to degrade gracefully
            return []

    @abstractmethod
    async def get_graph(self, **kwargs) -> CompiledStateGraph:
        """
        Lấy và biên dịch instance đồ thị đối thoại.
        Phải đảm bảo thiết lập checkpointer khi biên dịch, nếu không sẽ không thể lấy lịch sử.
        Ví dụ: graph = workflow.compile(checkpointer=sqlite_checkpointer)
        """
        pass

    async def _get_checkpointer(self):
        # Tạo kết nối database và đảm bảo thiết lập checkpointer
        checkpointer = None

        try:
            checkpointer = AsyncSqliteSaver(await self.get_async_conn())

        except Exception as e:
            logger.error(f"Lỗi khi thiết lập checkpointer cho Graph: {e}, thử sử dụng lưu trữ bộ nhớ")
            # Fallback to in-memory saver
            checkpointer = InMemorySaver()

        return checkpointer

    async def get_async_conn(self) -> aiosqlite.Connection:
        """Lấy kết nối database bất đồng bộ"""
        return await aiosqlite.connect(os.path.join(self.workdir, "aio_history.db"))

    async def get_aio_memory(self) -> AsyncSqliteSaver:
        """Lấy instance lưu trữ bất đồng bộ"""
        return AsyncSqliteSaver(await self.get_async_conn())

    async def delete_checkpoint(self, thread_id: str, user_id: str) -> bool:
        """
        Delete LangGraph checkpoint data for a specific thread
        
        Args:
            thread_id: Thread ID to delete
            user_id: User ID associated with the thread
            
        Returns:
            True if successful, False otherwise
        """
        try:
            graph = await self.get_graph()
            
            if not await self.check_checkpointer():
                logger.warning(f"No checkpointer available for agent {self.name}, cannot delete checkpoint")
                return False
            
            config = {"configurable": {"thread_id": thread_id, "user_id": user_id}}
            
            # Delete checkpoint by putting None state
            # This is the standard way to delete checkpoints in LangGraph
            checkpointer = graph.checkpointer
            if checkpointer:
                # Use aput with None to delete
                await checkpointer.aput(config, None, {}, {})
                logger.info(f"Deleted checkpoint for thread {thread_id}")
                return True
            else:
                logger.warning(f"Checkpointer not available")
                return False
                
        except Exception as e:
            logger.error(f"Error deleting checkpoint for thread {thread_id}: {e}")
            return False

    def load_metadata(self) -> dict:
        """Load metadata from metadata.toml file in the agent's source directory."""
        if self._metadata_cache is not None:
            return self._metadata_cache

        # Thử tìm metadata.toml trong thư mục source của agent
        try:
            # Lấy thư mục file source của agent
            agent_module = self.__class__.__module__

            # Sử dụng importlib để lấy đường dẫn file của module
            spec = importlib.util.find_spec(agent_module)
            if spec and spec.origin:
                agent_file = Path(spec.origin)
                agent_dir = agent_file.parent
            else:
                # Fallback: tạo đường dẫn từ tên module
                module_path = agent_module.replace(".", "/")
                agent_file = Path(f"src/{module_path}.py")
                agent_dir = agent_file.parent

            metadata_file = agent_dir / "metadata.toml"

            if metadata_file.exists():
                with open(metadata_file, "rb") as f:
                    metadata = tomli.load(f)
                    self._metadata_cache = metadata
                    logger.debug(f"Loaded metadata from {metadata_file}")
                    return metadata
            else:
                logger.debug(f"No metadata.toml found for {self.module_name} at {metadata_file}")
                self._metadata_cache = {}
                return {}

        except Exception as e:
            logger.error(f"Error loading metadata for {self.module_name}: {e}")
            self._metadata_cache = {}
            return {}
