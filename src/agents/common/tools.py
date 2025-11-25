import asyncio
import re
import traceback
from typing import Annotated, Any

from langchain.tools import tool
from langchain_core.tools import StructuredTool
from langchain_tavily import TavilySearch
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from src import config, graph_base, knowledge_base
from src.utils import logger


def sanitize_tool_name(name: str) -> str:
    """
    Sanitize tool name để match pattern: ^[a-zA-Z0-9_\.-]+$
    Chỉ giữ lại chữ cái, số, dấu gạch dưới, dấu chấm, dấu gạch ngang
    
    Args:
        name: Tên tool gốc (có thể chứa ký tự đặc biệt, tiếng Việt, v.v.)
    
    Returns:
        Tên tool đã được sanitize, chỉ chứa ký tự hợp lệ
    """
    # Chuyển sang lowercase và replace các ký tự đặc biệt
    # Replace dấu cách và các ký tự không hợp lệ thành dấu gạch dưới
    sanitized = re.sub(r'[^a-zA-Z0-9_\.-]', '_', name)
    # Loại bỏ các dấu gạch dưới liên tiếp
    sanitized = re.sub(r'_+', '_', sanitized)
    # Loại bỏ dấu gạch dưới ở đầu và cuối
    sanitized = sanitized.strip('_')
    # Đảm bảo không rỗng và không quá dài
    if not sanitized:
        sanitized = "tool"
    # Giới hạn độ dài để tránh quá dài
    if len(sanitized) > 64:
        sanitized = sanitized[:64].rstrip('_')
    return sanitized

search = TavilySearch(max_results=10)
search.metadata = {"name": "Tìm kiếm web Tavily"}


@tool(name_or_callable="calculator", description="Có thể thực hiện các phép tính add, subtract, multiply, divide cho 2 số cho trước")
def calculator(a: float, b: float, operation: str) -> float:
    try:
        if operation == "add":
            return a + b
        elif operation == "subtract":
            return a - b
        elif operation == "multiply":
            return a * b
        elif operation == "divide":
            if b == 0:
                raise ZeroDivisionError("Số chia không thể bằng không")
            return a / b
        else:
            raise ValueError(f"Loại phép tính không được hỗ trợ: {operation}, chỉ hỗ trợ add, subtract, multiply, divide")
    except Exception as e:
        logger.error(f"Calculator error: {e}")
        raise


@tool(name_or_callable="get_approved_user_goal", description="Công cụ yêu cầu phê duyệt thủ công, dùng để nhận xác nhận từ con người trước khi thực hiện các thao tác quan trọng.")
def get_approved_user_goal(
    operation_description: str,
) -> dict:
    """
    Yêu cầu phê duyệt thủ công, nhận xác nhận từ con người trước khi thực hiện các thao tác quan trọng.

    Args:
        operation_description: Mô tả thao tác cần phê duyệt, ví dụ "Gọi công cụ knowledge base"
    Returns:
        dict: Dictionary chứa kết quả phê duyệt, định dạng {"approved": bool, "message": str}
    """
    # Xây dựng thông tin ngắt chi tiết
    interrupt_info = {
        "question": "Bạn có phê duyệt thao tác sau không?",
        "operation": operation_description,
    }

    # Kích hoạt phê duyệt thủ công
    is_approved = interrupt(interrupt_info)

    # Trả về kết quả phê duyệt
    if is_approved:
        result = {
            "approved": True,
            "message": f"✅ Thao tác đã được phê duyệt: {operation_description}",
        }
        print(f"✅ Phê duyệt thủ công đã được chấp nhận: {operation_description}")
    else:
        result = {
            "approved": False,
            "message": f"❌ Thao tác bị từ chối: {operation_description}",
        }
        print(f"❌ Phê duyệt thủ công bị từ chối: {operation_description}")

    return result


KG_QUERY_DESCRIPTION = """
Sử dụng công cụ này để truy vấn thông tin bộ ba trong knowledge graph.
Từ khóa (query), sử dụng các từ khóa có thể giúp trả lời câu hỏi này để truy vấn, không sử dụng trực tiếp đầu vào gốc của người dùng để truy vấn.
"""


@tool(name_or_callable="query_knowledge_graph", description=KG_QUERY_DESCRIPTION)
def query_knowledge_graph(query: Annotated[str, "The keyword to query knowledge graph."]) -> Any:
    """Sử dụng công cụ này để truy vấn thông tin bộ ba trong knowledge graph. Từ khóa (query), sử dụng các từ khóa có thể giúp trả lời câu hỏi này để truy vấn, không sử dụng trực tiếp đầu vào gốc của người dùng để truy vấn."""
    try:
        logger.debug(f"Querying knowledge graph with: {query}")
        result = graph_base.query_node(query, hops=2, return_format="triples")
        logger.debug(
            f"Knowledge graph query returned "
            f"{len(result.get('triples', [])) if isinstance(result, dict) else 'N/A'} triples"
        )
        return result
    except Exception as e:
        logger.error(f"Knowledge graph query error: {e}, {traceback.format_exc()}")
        return f"Truy vấn knowledge graph thất bại: {str(e)}"


def get_static_tools() -> list:
    """Đăng ký các công cụ tĩnh"""
    static_tools = [query_knowledge_graph, get_approved_user_goal, calculator]

    # Kiểm tra xem có bật tìm kiếm web không
    if config.enable_web_search:
        static_tools.append(search)

    return static_tools


class KnowledgeRetrieverModel(BaseModel):
    query_text: str = Field(
        description=(
            "Từ khóa để truy vấn, khi truy vấn nên sử dụng các từ khóa có thể giúp trả lời câu hỏi này, không sử dụng trực tiếp đầu vào gốc của người dùng để truy vấn."
        )
    )
    operation: str = Field(
        default="search",
        description=(
            "Loại thao tác: 'search' nghĩa là truy xuất nội dung knowledge base, 'get_mindmap' nghĩa là lấy cấu trúc mindmap của knowledge base."
            "Khi người dùng hỏi về cấu trúc tổng thể, phân loại file, kiến trúc kiến thức của knowledge base, sử dụng 'get_mindmap'."
            "Khi người dùng cần truy vấn nội dung cụ thể, sử dụng 'search'."
        ),
    )


def get_kb_based_tools() -> list:
    """Lấy tất cả các công cụ dựa trên knowledge base"""
    # Lấy tất cả knowledge base
    kb_tools = []
    retrievers = knowledge_base.get_retrievers()

    def _create_retriever_wrapper(db_id: str, retriever_info: dict[str, Any]):
        """Hàm factory tạo wrapper function cho retriever, tránh vấn đề bắt biến closure"""

        async def async_retriever_wrapper(query_text: str, operation: str = "search") -> Any:
            """Hàm wrapper retriever bất đồng bộ, hỗ trợ truy xuất và lấy mindmap"""

            # Lấy mindmap
            if operation == "get_mindmap":
                try:
                    logger.debug(f"Getting mindmap for database {db_id}")

                    # Lấy mindmap từ metadata của knowledge base
                    if db_id not in knowledge_base.global_databases_meta:
                        return f"Knowledge base {retriever_info['name']} không tồn tại"

                    db_meta = knowledge_base.global_databases_meta[db_id]
                    mindmap_data = db_meta.get("mindmap")

                    if not mindmap_data:
                        return f"Knowledge base {retriever_info['name']} chưa tạo mindmap."

                    # Chuyển đổi dữ liệu mindmap sang định dạng text, dễ cho AI hiểu
                    def mindmap_to_text(node, level=0):
                        """Đệ quy chuyển đổi mindmap JSON sang text có cấp độ"""
                        indent = "  " * level
                        text = f"{indent}- {node.get('content', '')}\n"
                        for child in node.get("children", []):
                            text += mindmap_to_text(child, level + 1)
                        return text

                    mindmap_text = f"Cấu trúc mindmap của knowledge base {retriever_info['name']}:\n\n"
                    mindmap_text += mindmap_to_text(mindmap_data)

                    logger.debug(f"Successfully retrieved mindmap for {db_id}")
                    return mindmap_text

                except Exception as e:
                    logger.error(f"Error getting mindmap for {db_id}: {e}")
                    return f"Lấy mindmap thất bại: {str(e)}"

            # Mặc định: Truy xuất knowledge base
            retriever = retriever_info["retriever"]
            try:
                logger.debug(f"Retrieving from database {db_id} with query: {query_text}")
                if asyncio.iscoroutinefunction(retriever):
                    result = await retriever(query_text)
                else:
                    result = retriever(query_text)
                logger.debug(f"Retrieved {len(result) if isinstance(result, list) else 'N/A'} results from {db_id}")
                return result
            except Exception as e:
                logger.error(f"Error in retriever {db_id}: {e}")
                return f"Truy xuất thất bại: {str(e)}"

        return async_retriever_wrapper

    for db_id, retrieve_info in retrievers.items():
        try:
            # Xây dựng mô tả công cụ
            description = (
                f"Công cụ đa chức năng sử dụng knowledge base {retrieve_info['name']}.\n"
                f"Mô tả knowledge base: {retrieve_info['description'] or 'Không có mô tả.'}\n\n"
                f"Các thao tác được hỗ trợ:\n"
                f"1. 'search' - Truy xuất nội dung knowledge base: Truy vấn các đoạn tài liệu liên quan theo từ khóa\n"
                f"2. 'get_mindmap' - Lấy mindmap: Xem cấu trúc tổng thể và phân loại file của knowledge base\n\n"
                f"Gợi ý sử dụng:\n"
                f"- Khi cần truy vấn nội dung cụ thể, sử dụng operation='search'\n"
                f"- Khi muốn biết cấu trúc knowledge base, phân loại file, sử dụng operation='get_mindmap'"
            )

            # Sử dụng hàm factory để tạo wrapper function cho retriever, tránh vấn đề closure
            retriever_wrapper = _create_retriever_wrapper(db_id, retrieve_info)

            # Sanitize tên tool để đảm bảo chỉ chứa ký tự hợp lệ
            safename = sanitize_tool_name(retrieve_info["name"])
            # Giới hạn độ dài để tránh quá dài
            if len(safename) > 64:
                safename = safename[:64].rstrip('_')

            # Sử dụng StructuredTool.from_function để tạo công cụ bất đồng bộ
            tool = StructuredTool.from_function(
                coroutine=retriever_wrapper,
                name=safename,
                description=description,
                args_schema=KnowledgeRetrieverModel,
                metadata=retrieve_info["metadata"] | {"tag": ["knowledgebase"]},
            )

            kb_tools.append(tool)
            # logger.debug(f"Successfully created tool {tool_id} for database {db_id}")

        except Exception as e:
            logger.error(f"Failed to create tool for database {db_id}: {e}, \n{traceback.format_exc()}")
            continue

    return kb_tools


def get_buildin_tools() -> list:
    """Lấy tất cả các công cụ có thể chạy (cho model lớn sử dụng)"""
    tools = []

    try:
        # Lấy tất cả các công cụ dựa trên knowledge base
        tools.extend(get_kb_based_tools())
        tools.extend(get_static_tools())

        from src.agents.common.toolkits.mysql.tools import get_mysql_tools

        tools.extend(get_mysql_tools())

    except Exception as e:
        logger.error(f"Failed to get knowledge base retrievers: {e}")

    return tools


def gen_tool_info(tools) -> list[dict[str, Any]]:
    """Lấy thông tin của tất cả các công cụ (dùng để hiển thị trên frontend)"""
    tools_info = []

    try:
        # Lấy thông tin các tool đã đăng ký
        for tool_obj in tools:
            try:
                metadata = getattr(tool_obj, "metadata", {}) or {}
                info = {
                    "id": tool_obj.name,
                    "name": metadata.get("name", tool_obj.name),
                    "description": tool_obj.description,
                    "metadata": metadata,
                    "args": [],
                    # "is_async": is_async  # Include async information
                }

                if hasattr(tool_obj, "args_schema") and tool_obj.args_schema:
                    if isinstance(tool_obj.args_schema, dict):
                        schema = tool_obj.args_schema
                    else:
                        schema = tool_obj.args_schema.schema()

                    for arg_name, arg_info in schema.get("properties", {}).items():
                        info["args"].append(
                            {
                                "name": arg_name,
                                "type": arg_info.get("type", ""),
                                "description": arg_info.get("description", ""),
                            }
                        )

                tools_info.append(info)
                # logger.debug(f"Successfully processed tool info for {tool_obj.name}")

            except Exception as e:
                logger.error(
                    f"Failed to process tool {getattr(tool_obj, 'name', 'unknown')}: {e}\n{traceback.format_exc()}. "
                    f"Details: {dict(tool_obj.__dict__)}"
                )
                continue

    except Exception as e:
        logger.error(f"Failed to get tools info: {e}\n{traceback.format_exc()}")
        return []

    logger.info(f"Successfully extracted info for {len(tools_info)} tools")
    return tools_info
