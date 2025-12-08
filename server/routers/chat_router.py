import asyncio
import json
import os
import traceback
import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, UploadFile, File, Request
from fastapi.responses import StreamingResponse
from langchain.messages import AIMessageChunk, HumanMessage
from langgraph.types import Command
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.storage.db.models import User, MessageFeedback, Message, Conversation
from src.storage.conversation import ConversationManager
from src.storage.db.manager import db_manager
from server.routers.auth_router import get_admin_user
from server.utils.auth_middleware import get_db, get_required_user
from server.utils.auth_utils import AuthUtils
from src import executor
from src import config as conf
from src.agents import agent_manager
from src.agents.common.tools import gen_tool_info, get_buildin_tools
from src.models import select_model
from src.plugins.guard import content_guard
from src.services.doc_converter import (
    ATTACHMENT_ALLOWED_EXTENSIONS,
    MAX_ATTACHMENT_SIZE_BYTES,
    convert_upload_to_markdown,
)
from src.utils.datetime_utils import utc_isoformat
from src.utils.logging_config import logger
from src.utils.image_processor import process_uploaded_image


# Model phản hồi upload ảnh
class ImageUploadResponse(BaseModel):
    success: bool
    image_content: str | None = None
    thumbnail_content: str | None = None
    width: int | None = None
    height: int | None = None
    format: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None
    error: str | None = None


chat = APIRouter(prefix="/chat", tags=["chat"])

# =============================================================================
# > === Nhóm quản lý Agent ===
# =============================================================================


@chat.get("/default_agent")
async def get_default_agent(current_user: User = Depends(get_required_user)):
    """Lấy ID agent mặc định (cần đăng nhập)"""
    default_agent_id = conf.default_agent_id
    # Nếu chưa thiết lập agent mặc định, thử lấy agent khả dụng đầu tiên
    if not default_agent_id:
        agents = await agent_manager.get_agents_info()
        if agents:
            default_agent_id = agents[0].get("id", "")

    return {"default_agent_id": default_agent_id}


@chat.post("/set_default_agent")
async def set_default_agent(request_data: dict = Body(...), current_user=Depends(get_admin_user)):
    """Thiết lập ID agent mặc định (chỉ quản trị viên)"""
    agent_id = request_data.get("agent_id")
    if not agent_id:
        raise HTTPException(status_code=422, detail="Thiếu trường agent_id bắt buộc")

    # Xác thực agent có tồn tại không
    agents = await agent_manager.get_agents_info()
    agent_ids = [agent.get("id", "") for agent in agents]

    if agent_id not in agent_ids:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} không tồn tại")

    # Thiết lập ID agent mặc định
    conf.default_agent_id = agent_id
    # Lưu cấu hình
    conf.save()

    return {"success": True, "default_agent_id": agent_id}



# =============================================================================
# > === Nhóm đối thoại ===
# =============================================================================


async def _get_langgraph_messages(agent_instance, config_dict):
    graph = await agent_instance.get_graph()
    state = await graph.aget_state(config_dict)

    if not state or not state.values:
        logger.warning("No state found in LangGraph")
        return None

    return state.values.get("messages", [])


def _extract_agent_state(values: dict) -> dict:
    if not isinstance(values, dict):
        return {}

    def _norm_list(v):
        if v is None:
            return []
        if isinstance(v, (list, tuple)):
            return list(v)
        return [v]

    result = {}
    result["todos"] = _norm_list(values.get("todos"))[:20]
    result["files"] = _norm_list(values.get("files"))[:50]

    return result


def _get_existing_message_ids(conv_mgr, thread_id):
    """Lấy tập hợp ID tin nhắn đã lưu"""
    existing_messages = conv_mgr.get_messages_by_thread_id(thread_id)
    return {msg.extra_metadata["id"] for msg in existing_messages if msg.extra_metadata and "id" in msg.extra_metadata}


async def _save_ai_message(conv_mgr, thread_id, msg_dict):
    """Lưu tin nhắn AI và các lời gọi công cụ liên quan"""
    content = msg_dict.get("content", "")
    tool_calls_data = msg_dict.get("tool_calls", [])

    # Lưu tin nhắn AI
    ai_msg = conv_mgr.add_message_by_thread_id(
        thread_id=thread_id,
        role="assistant",
        content=content,
        message_type="text",
        extra_metadata=msg_dict,
    )

    # Lưu các lời gọi công cụ
    if tool_calls_data:
        logger.debug(f"Saving {len(tool_calls_data)} tool calls from AI message")
        for tc in tool_calls_data:
            conv_mgr.add_tool_call(
                message_id=ai_msg.id,
                tool_name=tc.get("name", "unknown"),
                tool_input=tc.get("args", {}),
                status="pending",
                langgraph_tool_call_id=tc.get("id"),
            )

    logger.debug(f"Saved AI message {ai_msg.id} with {len(tool_calls_data)} tool calls")


def _save_tool_message(conv_mgr, msg_dict):
    """Lưu kết quả thực thi công cụ"""
    tool_call_id = msg_dict.get("tool_call_id")
    content = msg_dict.get("content", "")
    name = msg_dict.get("name", "")

    if not tool_call_id:
        return

    # Đảm bảo tool_output là kiểu string
    if isinstance(content, list):
        tool_output = json.dumps(content) if content else ""
    else:
        tool_output = str(content)

    # Cập nhật kết quả lời gọi công cụ
    updated_tc = conv_mgr.update_tool_call_output(
        langgraph_tool_call_id=tool_call_id,
        tool_output=tool_output,
        status="success",
    )

    if updated_tc:
        logger.debug(f"Updated tool_call {tool_call_id} ({name}) with output")
    else:
        logger.warning(f"Tool call {tool_call_id} not found for update")


def _require_user_conversation(conv_mgr: ConversationManager, thread_id: str, user_id: str) -> Conversation:
    conversation = conv_mgr.get_conversation_by_thread_id(thread_id)
    if not conversation or conversation.user_id != str(user_id) or conversation.status == "deleted":
        raise HTTPException(status_code=404, detail="Conversation thread không tồn tại")
    return conversation


def _serialize_attachment(record: dict) -> dict:
    return {
        "file_id": record.get("file_id"),
        "file_name": record.get("file_name"),
        "file_type": record.get("file_type"),
        "file_size": record.get("file_size", 0),
        "status": record.get("status", "parsed"),
        "uploaded_at": record.get("uploaded_at"),
        "truncated": record.get("truncated", False),
    }


async def save_partial_message(conv_mgr, thread_id, full_msg=None, error_message=None, error_type="interrupted"):
    """
    Hàm lưu tin nhắn AI vào database một cách thống nhất

    Args:
        conv_mgr: Quản lý đối thoại
        thread_id: ID luồng
        full_msg: Đối tượng tin nhắn AI đầy đủ (tùy chọn)
        error_message: Văn bản thông báo lỗi thuần (dùng khi full_msg rỗng)
        error_type: Nhận dạng loại lỗi
    """
    try:
        if full_msg:
            # Lưu tin nhắn AI đã tạo một phần
            msg_dict = full_msg.model_dump() if hasattr(full_msg, "model_dump") else {}
            content = full_msg.content if hasattr(full_msg, "content") else str(full_msg)
            extra_metadata = msg_dict | {"error_type": error_type}
        else:
            # Lưu tin nhắn lỗi thuần
            content = error_message or f"Đã xảy ra lỗi: {error_type}"
            extra_metadata = {"error_type": error_type, "is_error": True}

        saved_msg = conv_mgr.add_message_by_thread_id(
            thread_id=thread_id,
            role="assistant",
            content=content,
            message_type="text",
            extra_metadata=extra_metadata,
        )

        if saved_msg:
            logger.info(f"Saved message due to {error_type}: {saved_msg.id}")
        else:
            logger.warning(f"Failed to save message due to {error_type}")
        return saved_msg

    except Exception as e:
        logger.error(f"Error saving message: {e}")
        logger.error(traceback.format_exc())
        return None


async def save_messages_from_langgraph_state(
    agent_instance,
    thread_id,
    conv_mgr,
    config_dict,
):
    """
    Đọc tin nhắn đầy đủ từ LangGraph state và lưu vào database
    Cách này có thể lấy được tham số tool_calls đầy đủ
    """
    try:
        messages = await _get_langgraph_messages(agent_instance, config_dict)
        if messages is None:
            return

        logger.debug(f"Retrieved {len(messages)} messages from LangGraph state")
        existing_ids = _get_existing_message_ids(conv_mgr, thread_id)

        for msg in messages:
            msg_dict = msg.model_dump() if hasattr(msg, "model_dump") else {}
            msg_type = msg_dict.get("type", "unknown")

            if msg_type == "human" or msg.id in existing_ids:
                continue

            if msg_type == "ai":
                await _save_ai_message(conv_mgr, thread_id, msg_dict)
            elif msg_type == "tool":
                _save_tool_message(conv_mgr, msg_dict)
            else:
                logger.warning(f"Unknown message type: {msg_type}, skipping")
                continue

            logger.debug(f"Processed message type={msg_type}")

        logger.info("Saved messages from LangGraph state")

    except Exception as e:
        logger.error(f"Error saving messages from LangGraph state: {e}")
        logger.error(traceback.format_exc())


async def check_and_handle_interrupts(agent, langgraph_config, make_chunk, meta, thread_id):
    """Kiểm tra và xử lý trạng thái ngắt LangGraph, gửi yêu cầu phê duyệt thủ công đến frontend"""
    try:
        # Lấy đối tượng graph của agent
        graph = await agent.get_graph()

        # Lấy trạng thái hiện tại, kiểm tra xem có ngắt không
        state = await graph.aget_state(langgraph_config)

        if not state or not state.values:
            logger.debug("No state found when checking for interrupts")
            return

        # Kiểm tra xem có thông tin ngắt không
        # Thông tin ngắt LangGraph thường ở trong state.tasks hoặc trường __interrupt__
        interrupt_info = None

        # Phương pháp 1: Kiểm tra ngắt trong state.tasks
        if hasattr(state, "tasks") and state.tasks:
            for task in state.tasks:
                if hasattr(task, "interrupts") and task.interrupts:
                    interrupt_info = task.interrupts[0]  # Lấy ngắt đầu tiên
                    break

        # Phương pháp 2: Kiểm tra trường __interrupt__ trong state.values
        if not interrupt_info and state.values:
            interrupt_data = state.values.get("__interrupt__")
            if interrupt_data and isinstance(interrupt_data, list) and len(interrupt_data) > 0:
                interrupt_info = interrupt_data[0]

        # Phương pháp 3: Kiểm tra trường state.next, nếu trỏ đến nút ngắt
        if not interrupt_info and hasattr(state, "next") and state.next:
            # Nếu next trỏ đến nút cần phê duyệt, có thể cần xử lý thêm
            logger.debug(f"State next nodes: {state.next}")

        if interrupt_info:
            logger.info(f"Human approval interrupt detected: {interrupt_info}")

            # Trích xuất thông tin ngắt
            question = "Bạn có phê duyệt thao tác sau không?"
            operation = "Thao tác cần phê duyệt thủ công"

            if isinstance(interrupt_info, dict):
                question = interrupt_info.get("question", question)
                operation = interrupt_info.get("operation", operation)
            elif isinstance(interrupt_info, (list, tuple)) and len(interrupt_info) > 0:
                # Trong một số trường hợp thông tin ngắt có thể ở dạng tuple
                first_interrupt = interrupt_info[0]
                if isinstance(first_interrupt, dict):
                    question = first_interrupt.get("question", question)
                    operation = first_interrupt.get("operation", operation)
                else:
                    operation = str(first_interrupt)
            else:
                operation = str(interrupt_info)

            # Gửi yêu cầu phê duyệt thủ công đến frontend
            logger.info(f"Sending human approval request - question: {question}, operation: {operation}")

            yield make_chunk(
                status="human_approval_required",
                thread_id=thread_id,
                interrupt_info={"question": question, "operation": operation},
            )

        else:
            logger.debug("No human approval interrupt detected")

    except Exception as e:
        logger.error(f"Error checking for interrupts: {e}")
        logger.error(traceback.format_exc())
        # Không ném exception, tránh ảnh hưởng đến luồng chính


# =============================================================================


@chat.post("/call")
async def call(query: str = Body(...), meta: dict = Body(None), current_user: User = Depends(get_required_user)):
    """Gọi model để thực hiện hỏi đáp đơn giản (cần đăng nhập)"""
    meta = meta or {}

    # Đảm bảo request_id tồn tại
    if "request_id" not in meta or not meta.get("request_id"):
        meta["request_id"] = str(uuid.uuid4())

    model = select_model(
        model_provider=meta.get("model_provider"),
        model_name=meta.get("model_name"),
        model_spec=meta.get("model_spec") or meta.get("model"),
    )

    async def call_async(query):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(executor, model.call, query)

    response = await call_async(query)
    logger.debug({"query": query, "response": response.content})

    return {"response": response.content, "request_id": meta["request_id"]}


@chat.get("/agent")
async def get_agent(current_user: User = Depends(get_required_user)):
    """Lấy thông tin cơ bản của tất cả các agent khả dụng (cần đăng nhập)"""
    agents_info = await agent_manager.get_agents_info()

    # Return agents with basic information (without configurable_items for performance)
    agents = [
        {
            "id": agent_info["id"],
            "name": agent_info.get("name", "Unknown"),
            "description": agent_info.get("description", ""),
            "examples": agent_info.get("examples", []),
            "has_checkpointer": agent_info.get("has_checkpointer", False),
            "capabilities": agent_info.get("capabilities", []),  # Danh sách khả năng của agent
        }
        for agent_info in agents_info
    ]

    return {"agents": agents}


@chat.get("/agent/{agent_id}")
async def get_single_agent(agent_id: str, current_user: User = Depends(get_required_user)):
    """Lấy thông tin đầy đủ của agent được chỉ định (bao gồm các tùy chọn cấu hình) (cần đăng nhập)"""
    try:
        # Kiểm tra agent có tồn tại không
        if not (agent := agent_manager.get_agent(agent_id)):
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} không tồn tại")

        # Lấy thông tin đầy đủ của agent (bao gồm configurable_items)
        agent_info = await agent.get_info()

        return {
            "id": agent_info["id"],
            "name": agent_info.get("name", "Unknown"),
            "description": agent_info.get("description", ""),
            "examples": agent_info.get("examples", []),
            "configurable_items": agent_info.get("configurable_items", []),
            "has_checkpointer": agent_info.get("has_checkpointer", False),
            "capabilities": agent_info.get("capabilities", []),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Lỗi khi lấy thông tin agent {agent_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy thông tin agent: {str(e)}")


@chat.post("/public/agent/{agent_id}")
async def chat_agent_public(
    agent_id: str,
    request: Request,
    query: str = Body(...),
    config: dict = Body({}),
    meta: dict = Body({}),
    image_content: str | None = Body(None),
    x_api_key: str = Body(..., description="API Key để xác thực (VD: sk-insurance-advisor-prod-2024)"),
    db: Session = Depends(get_db),
):
    """
    Public endpoint - Không cần đăng nhập
    
    Sử dụng agent với API key (dành cho backend integration)
    
    **API Key:** Lấy từ admin hoặc file .env
    """
    start_time = asyncio.get_event_loop().time()
    
    # Verify API key từ env
    expected_key = os.getenv(f"AGENT_API_KEY_{agent_id.upper()}")
    if not expected_key or x_api_key != expected_key:
        raise HTTPException(status_code=401, detail="API key không hợp lệ")
    
    # Tạo mock user
    current_user = User(id=-1, username=f"api_{agent_id}", user_id=f"api_{agent_id}", 
                       password_hash="", role="api")
    
    logger.info(f"[Public API] agent_id: {agent_id}, query: {query}, config: {config}")
    
    # Call agent logic (giống endpoint gốc)
    return await _chat_agent_internal(agent_id, request, query, config, meta, image_content, current_user, db, start_time)


@chat.post("/agent/{agent_id}")
async def chat_agent(
    agent_id: str,
    request: Request,
    query: str = Body(...),
    config: dict = Body({}),
    meta: dict = Body({}),
    image_content: str | None = Body(None),
    current_user: User = Depends(get_required_user),
    db: Session = Depends(get_db),
):
    """Sử dụng agent cụ thể để đối thoại (cần đăng nhập)"""
    start_time = asyncio.get_event_loop().time()
    return await _chat_agent_internal(agent_id, request, query, config, meta, image_content, current_user, db, start_time)


async def _chat_agent_internal(
    agent_id: str,
    request: Request,
    query: str,
    config: dict,
    meta: dict,
    image_content: str | None,
    current_user: User,
    db: Session,
    start_time: float,
):
    """Internal chat logic shared by public and private endpoints"""
    logger.info(f"agent_id: {agent_id}, query: {query}, config: {config}, meta: {meta}")
    logger.info(f"[DEBUG] image_content RAW value: {repr(image_content)}")
    logger.info(f"[DEBUG] image_content type: {type(image_content)}")
    logger.info(f"[DEBUG] image_content is not None: {image_content is not None}")

    # Robust validation for image_content
    # IMPORTANT: Create new variable to avoid Python closure issue
    validated_image_content = None
    if image_content:
        try:
            # Normalize and validate
            image_content_stripped = image_content.strip()
            logger.info(f"[DEBUG] image_content_stripped: {repr(image_content_stripped[:100]) if image_content_stripped else 'empty'}")
            
            # Check for invalid values: empty, "string", "null", or too short
            # Also check if it looks like a valid base64 string (basic check)
            if (
                not image_content_stripped
                or image_content_stripped.lower() in ("string", "null", "none")
                or len(image_content_stripped) < 100
            ):
                validated_image_content = None
                logger.info(f"[VALIDATION] Ignored invalid/default image_content value: {image_content_stripped[:50] if image_content_stripped else 'empty'}")
            else:
                # Valid base64 string
                validated_image_content = image_content_stripped
                logger.info(f"[VALIDATION] Valid image_content received, length: {len(validated_image_content)}")
                logger.info(f"[VALIDATION] image_content preview: {validated_image_content[:50]}...")
        except Exception as e:
            logger.warning(f"Error validating image_content: {e}")
            validated_image_content = None
    else:
        # Explicitly set to None if falsy (handles None, "", etc.)
        logger.info(f"[DEBUG] image_content is falsy, setting to None")
        validated_image_content = None
    
    logger.info(f"[DEBUG] FINAL validated_image_content value: {repr(validated_image_content)}")

    # Đảm bảo request_id tồn tại
    if "request_id" not in meta or not meta.get("request_id"):
        meta["request_id"] = str(uuid.uuid4())

    meta.update(
        {
            "query": query,
            "agent_id": agent_id,
            "server_model_name": config.get("model", agent_id),
            "thread_id": config.get("thread_id"),
            "user_id": current_user.id,
            "has_image": bool(validated_image_content),
        }
    )

    # Tích hợp meta và thread_id vào config
    def make_chunk(content=None, **kwargs):
        return (
            json.dumps(
                {"request_id": meta.get("request_id"), "response": content, **kwargs}, ensure_ascii=False
            ).encode("utf-8")
            + b"\n"
        )

    # Xây dựng tin nhắn đa phương thức TRƯỚC KHI vào nested function
    if validated_image_content:
        # Định dạng tin nhắn đa phương thức
        human_message = HumanMessage(
            content=[
                {"type": "text", "text": query},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{validated_image_content}"}},
            ]
        )
        message_type = "multimodal_image"
    else:
        # Tin nhắn văn bản thông thường
        human_message = HumanMessage(content=query)
        message_type = "text"

    async def stream_messages():
        # Đại diện cho việc server đã nhận được request, gửi định dạng tin nhắn thân thiện với frontend
        init_msg = {"role": "user", "content": query, "type": "human"}

        # Nếu có ảnh, thêm thông tin liên quan đến ảnh
        if validated_image_content:
            init_msg["message_type"] = "multimodal_image"
            init_msg["image_content"] = validated_image_content
        else:
            init_msg["message_type"] = "text"

        yield make_chunk(status="init", meta=meta, msg=init_msg)

        # Input guard
        if conf.enable_content_guard and await content_guard.check(query):
            yield make_chunk(status="error", message="Nội dung đầu vào chứa từ nhạy cảm", meta=meta)
            return

        try:
            agent = agent_manager.get_agent(agent_id)
        except Exception as e:
            logger.error(f"Error getting agent {agent_id}: {e}, {traceback.format_exc()}")
            yield make_chunk(message=f"Error getting agent {agent_id}: {e}", status="error")
            return

        messages = [human_message]

        # Tạo cấu hình runtime, nếu không có thread_id thì tạo một cái mới
        user_id = str(current_user.id)
        thread_id = config.get("thread_id")
        input_context = {"user_id": user_id, "thread_id": thread_id}

        if not thread_id:
            thread_id = str(uuid.uuid4())
            logger.warning(f"No thread_id provided, generated new thread_id: {thread_id}")

        # Initialize conversation manager
        conv_manager = ConversationManager(db)

        # Save user message
        try:
            conv_manager.add_message_by_thread_id(
                thread_id=thread_id,
                role="user",
                content=query,
                message_type=message_type,
                image_content=validated_image_content,
                extra_metadata={"raw_message": human_message.model_dump()},
            )
        except Exception as e:
            logger.error(f"Error saving user message: {e}")

        # Check if thread should be reset (after saving user message)
        thread_was_reset = False
        old_thread_id_for_notification = None
        try:
            if conv_manager.should_reset_thread(thread_id, max_messages=conf.thread_reset_threshold):
                old_thread_id = thread_id
                old_conversation = conv_manager.get_conversation_by_thread_id(old_thread_id)
                
                logger.info(f"Thread {old_thread_id} reached message limit ({conf.thread_reset_threshold}), creating new thread")
                
                # Generate new thread ID
                thread_id = str(uuid.uuid4())
                
                # Create new conversation
                new_conversation = conv_manager.create_conversation(
                    user_id=user_id,
                    agent_id=agent_id,
                    title=f"{old_conversation.title} (tiếp)" if old_conversation else "Cuộc hội thoại mới",
                    thread_id=thread_id,
                )
                
                # Soft delete old conversation
                conv_manager.delete_conversation(old_thread_id, soft_delete=True)
                
                # Cleanup LangGraph checkpoint for old thread
                try:
                    await agent.delete_checkpoint(old_thread_id, user_id)
                    logger.info(f"Cleaned up checkpoint for old thread {old_thread_id}")
                except Exception as checkpoint_error:
                    logger.error(f"Error cleaning up checkpoint: {checkpoint_error}")
                
                # Update input_context and meta with new thread_id
                input_context["thread_id"] = thread_id
                meta["thread_id"] = thread_id
                meta["old_thread_id"] = old_thread_id
                
                # Flag for notification later
                thread_was_reset = True
                old_thread_id_for_notification = old_thread_id
                
                logger.info(f"Thread reset complete: {old_thread_id} -> {thread_id}")
        except Exception as e:
            logger.error(f"Error checking/resetting thread: {e}")
            # Continue with current thread if reset fails


        try:
            assert thread_id, "thread_id is required"
            attachments = conv_manager.get_attachments_by_thread_id(thread_id)
            input_context["attachments"] = attachments
            logger.debug(f"Loaded {len(attachments)} attachments for thread_id={thread_id}")
        except Exception as e:
            logger.error(f"Error loading attachments for thread_id={thread_id}: {e}")
            input_context["attachments"] = []

        try:
            full_msg = None
            is_cached = False
            langgraph_config = {"configurable": input_context}
            
            logger.info(f"Starting stream_messages for thread_id={thread_id}")
            
            # Send thread reset notification if applicable (before streaming starts)
            if thread_was_reset and old_thread_id_for_notification:
                yield make_chunk(
                    status="thread_reset",
                    old_thread_id=old_thread_id_for_notification,
                    new_thread_id=thread_id,
                    message="Đã tạo cuộc hội thoại mới để tối ưu hiệu suất",
                    meta=meta,
                )
            
            async for msg, metadata in agent.stream_messages(messages, input_context=input_context):
                # Check if response from cache
                if metadata and metadata.get("cached"):
                    is_cached = True
                
                # Use string type check for robustness against import differences
                is_ai_chunk = isinstance(msg, AIMessageChunk) or msg.__class__.__name__ == "AIMessageChunk"
                
                if is_ai_chunk:
                    full_msg = msg if not full_msg else full_msg + msg
                    if conf.enable_content_guard and await content_guard.check_with_keywords(full_msg.content[-20:]):
                        logger.warning("Sensitive content detected in stream")
                        await save_partial_message(conv_manager, thread_id, full_msg, "content_guard_blocked")
                        meta["time_cost"] = asyncio.get_event_loop().time() - start_time
                        yield make_chunk(status="interrupted", message="Phát hiện nội dung nhạy cảm, đã ngắt đầu ra", meta=meta)
                        return

                    yield make_chunk(content=msg.content, msg=msg.model_dump(), metadata=metadata, status="loading")

                else:
                    msg_dict = msg.model_dump()
                    yield make_chunk(msg=msg_dict, metadata=metadata, status="loading")

                    try:
                        if msg_dict.get("type") == "tool":
                            graph = await agent.get_graph()
                            state = await graph.aget_state(langgraph_config)
                            agent_state = _extract_agent_state(getattr(state, "values", {})) if state else {}
                            if agent_state:
                                yield make_chunk(status="agent_state", agent_state=agent_state, meta=meta)
                    except Exception:
                        pass

            logger.info("Stream loop finished")

            if (
                conf.enable_content_guard
                and hasattr(full_msg, "content")
                and await content_guard.check(full_msg.content)
            ):
                logger.warning("Sensitive content detected in final message")
                await save_partial_message(conv_manager, thread_id, full_msg, "content_guard_blocked")
                meta["time_cost"] = asyncio.get_event_loop().time() - start_time
                yield make_chunk(status="interrupted", message="Phát hiện nội dung nhạy cảm, đã ngắt output", meta=meta)
                return

            # Skip interrupt check and state check for cached responses
            if not is_cached:
                logger.info("Checking interrupts")
                async for chunk in check_and_handle_interrupts(agent, langgraph_config, make_chunk, meta, thread_id):
                    yield chunk
                logger.info("Interrupts check done")

            meta["time_cost"] = asyncio.get_event_loop().time() - start_time
            
            # Skip state check for cached responses
            if not is_cached:
                try:
                    graph = await agent.get_graph()
                    state = await graph.aget_state(langgraph_config)
                    agent_state = _extract_agent_state(getattr(state, "values", {})) if state else {}
                except Exception:
                    agent_state = {}

                if agent_state:
                    yield make_chunk(status="agent_state", agent_state=agent_state, meta=meta)

            yield make_chunk(status="finished", meta=meta)
            logger.info("Sent finished chunk")

            # Save messages (skip LangGraph state for cached responses)
            if is_cached and full_msg and hasattr(full_msg, "content"):
                # Cached response - save directly
                try:
                    conv_manager.add_message_by_thread_id(
                        thread_id=thread_id,
                        role="assistant",
                        content=full_msg.content,
                        message_type="text",
                        extra_metadata={"cached": True}
                    )
                except Exception as e:
                    logger.error(f"Error saving cached message: {e}")
            else:
                # Normal response - save from LangGraph state
                try:
                    await save_messages_from_langgraph_state(
                        agent_instance=agent,
                        thread_id=thread_id,
                        conv_mgr=conv_manager,
                        config_dict=langgraph_config,
                    )
                except Exception as e:
                    logger.warning(f"Could not save from LangGraph state: {e}")

        except (asyncio.CancelledError, ConnectionError) as e:
            # Client chủ động ngắt kết nối, kiểm tra ngắt và lưu nội dung đã tạo một phần
            logger.warning(f"Client disconnected, cancelling stream: {e}")

            # Lưu tin nhắn ngắt vào database
            new_db = db_manager.get_session()
            try:
                new_conv_manager = ConversationManager(new_db)
                await save_partial_message(
                    new_conv_manager,
                    thread_id,
                    full_msg=full_msg,
                    error_message="Đối thoại đã bị ngắt" if not full_msg else None,
                    error_type="interrupted",
                )
            finally:
                new_db.close()

            # Thông báo frontend về việc ngắt (có thể không gửi được, nhưng để đảm bảo tính nhất quán)
            yield make_chunk(status="interrupted", message="Đối thoại đã bị ngắt", meta=meta)

        except Exception as e:
            logger.error(f"Error streaming messages: {e}, {traceback.format_exc()}")

            error_msg = f"Error streaming messages: {e}"
            error_type = "unexpected_error"

            # Lưu error message vào database
            new_db = db_manager.get_session()
            try:
                new_conv_manager = ConversationManager(new_db)
                await save_partial_message(
                    new_conv_manager,
                    thread_id,
                    full_msg=full_msg,
                    error_message=error_msg if not full_msg else None,
                    error_type=error_type,
                )
            finally:
                new_db.close()

            yield make_chunk(message=error_msg, status="error")

    return StreamingResponse(stream_messages(), media_type="application/json")


# =============================================================================
# > === Nhóm quản lý model ===
# =============================================================================


@chat.get("/models")
async def get_chat_models(model_provider: str, current_user: User = Depends(get_admin_user)):
    """Lấy danh sách model của provider được chỉ định (cần đăng nhập)"""
    model = select_model(model_provider=model_provider)
    return {"models": model.get_models()}


@chat.post("/models/update")
async def update_chat_models(model_provider: str, model_names: list[str], current_user=Depends(get_admin_user)):
    """Cập nhật danh sách model của provider được chỉ định (chỉ admin)"""
    conf.model_names[model_provider].models = model_names
    conf._save_models_to_file(model_provider)
    return {"models": conf.model_names[model_provider].models}


@chat.get("/tools")
async def get_tools(agent_id: str, current_user: User = Depends(get_required_user)):
    """Lấy tất cả các tool có sẵn (cần đăng nhập)"""
    # Lấy instance Agent và class config
    if not (agent := agent_manager.get_agent(agent_id)):
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} không tồn tại")

    if hasattr(agent, "get_tools") and callable(agent.get_tools):
        if asyncio.iscoroutinefunction(agent.get_tools):
            tools = await agent.get_tools()
        else:
            tools = agent.get_tools()
    else:
        tools = get_buildin_tools()

    tools_info = gen_tool_info(tools)
    return {"tools": {tool["id"]: tool for tool in tools_info}}


@chat.post("/agent/{agent_id}/resume")
async def resume_agent_chat(
    agent_id: str,
    thread_id: str = Body(...),
    approved: bool = Body(...),
    current_user: User = Depends(get_required_user),
    db: Session = Depends(get_db),
):
    """Khôi phục conversation bị gián đoạn bởi human approval (cần đăng nhập)"""
    start_time = asyncio.get_event_loop().time()
    logger.info(f"Resuming agent_id: {agent_id}, thread_id: {thread_id}, approved: {approved}")

    meta = {
        "agent_id": agent_id,
        "thread_id": thread_id,
        "user_id": current_user.id,
        "approved": approved,
    }
    if "request_id" not in meta or not meta.get("request_id"):
        meta["request_id"] = str(uuid.uuid4())

    async def stream_resume():
        # Định nghĩa hàm make_chunk dành cho resume, giữ nhất quán với chat endpoint chính
        def make_resume_chunk(content=None, **kwargs):
            return (
                json.dumps(
                    {"request_id": meta.get("request_id"), "response": content, **kwargs}, ensure_ascii=False
                ).encode("utf-8")
                + b"\n"
            )

        try:
            agent = agent_manager.get_agent(agent_id)
        except Exception as e:
            logger.error(f"Error getting agent {agent_id}: {e}, {traceback.format_exc()}")
            yield (
                f'{{"request_id": "{meta.get("request_id")}", "message": '
                f'"Error getting agent {agent_id}: {e}", "status": "error"}}\n'
            )
            return

        # Gửi init status chunk, giữ nhất quán với chat endpoint chính
        init_msg = {"type": "system", "content": f"Resume with approved: {approved}"}
        yield make_resume_chunk(status="init", meta=meta, msg=init_msg)

        # Sử dụng Command(resume=approved) để khôi phục thực thi
        resume_command = Command(resume=approved)
        graph = await agent.get_graph()

        # Tải context (chứa tools, model và các config khác)
        input_context = {"user_id": str(current_user.id), "thread_id": thread_id}
        context = agent.context_schema.from_file(module_name=agent.module_name, input_context=input_context)
        logger.debug(f"Resume with context: {context}")

        # Tạo stream data source
        stream_source = graph.astream(
            resume_command, context=context, config={"configurable": input_context}, stream_mode="messages"
        )

        try:
            async for msg, metadata in stream_source:
                # Đảm bảo msg có cấu trúc ID đúng
                msg_dict = msg.model_dump()
                if "id" not in msg_dict:
                    msg_dict["id"] = str(uuid.uuid4())

                yield make_resume_chunk(
                    content=getattr(msg, "content", ""), msg=msg_dict, metadata=metadata, status="loading"
                )

            meta["time_cost"] = asyncio.get_event_loop().time() - start_time
            yield make_resume_chunk(status="finished", meta=meta)

            # Lưu message vào database
            langgraph_config = {"configurable": input_context}
            conv_manager = ConversationManager(db)
            await save_messages_from_langgraph_state(
                agent_instance=agent,
                thread_id=thread_id,
                conv_mgr=conv_manager,
                config_dict=langgraph_config,
            )

        except (asyncio.CancelledError, ConnectionError) as e:
            # Client chủ động ngắt kết nối
            logger.warning(f"Client disconnected during resume: {e}")

            # Lưu message ngắt vào database
            new_db = db_manager.get_session()
            try:
                new_conv_manager = ConversationManager(new_db)
                await save_partial_message(
                    new_conv_manager, thread_id, error_message="Khôi phục conversation đã bị ngắt", error_type="resume_interrupted"
                )
            finally:
                new_db.close()

            yield make_resume_chunk(status="interrupted", message="Khôi phục conversation đã bị ngắt", meta=meta)

        except Exception as e:
            # Xử lý các exception khác
            logger.error(f"Error during resume: {e}, {traceback.format_exc()}")

            # Lưu thông báo lỗi vào database
            new_db = db_manager.get_session()
            try:
                new_conv_manager = ConversationManager(new_db)
                await save_partial_message(
                    new_conv_manager, thread_id, error_message=f"Error during resume: {e}", error_type="resume_error"
                )
            finally:
                new_db.close()

            yield make_resume_chunk(message=f"Error during resume: {e}", status="error")

    return StreamingResponse(stream_resume(), media_type="application/json")


@chat.post("/agent/{agent_id}/config")
async def save_agent_config(agent_id: str, config: dict = Body(...), current_user: User = Depends(get_required_user)):
    """Lưu cấu hình agent vào file YAML (cần đăng nhập)"""
    try:
        # Lấy instance Agent và class config
        if not (agent := agent_manager.get_agent(agent_id)):
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} không tồn tại")

        # Sử dụng phương thức save_to_file của class config để lưu cấu hình
        result = agent.context_schema.save_to_file(config, agent.module_name)

        if result:
            return {"success": True, "message": f"Cấu hình agent {agent.name} đã được lưu"}
        else:
            raise HTTPException(status_code=500, detail="Lưu cấu hình agent thất bại")

    except Exception as e:
        logger.error(f"Lỗi khi lưu cấu hình agent: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu cấu hình agent: {str(e)}")


@chat.get("/agent/{agent_id}/history")
async def get_agent_history(
    agent_id: str, thread_id: str, current_user: User = Depends(get_required_user), db: Session = Depends(get_db)
):
    """Lấy lịch sử message của agent (cần đăng nhập) - CHỈ NEW STORAGE"""
    try:
        # Lấy instance Agent để xác thực
        if not agent_manager.get_agent(agent_id):
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} không tồn tại")

        # Use new storage system ONLY
        conv_manager = ConversationManager(db)
        messages = conv_manager.get_messages_by_thread_id(thread_id)

        # Convert to frontend-compatible format
        history = []
        for msg in messages:
            # Map role to type that frontend expects
            role_type_map = {"user": "human", "assistant": "ai", "tool": "tool", "system": "system"}

            msg_dict = {
                "id": msg.id,  # Include message ID for feedback
                "type": role_type_map.get(msg.role, msg.role),  # human/ai/tool/system
                "content": msg.content,
                "created_at": msg.created_at.isoformat() if msg.created_at else None,
                "error_type": msg.extra_metadata.get("error_type") if msg.extra_metadata else None,
                "message_type": msg.message_type,  # Thêm trường loại message
                "image_content": msg.image_content,  # Thêm trường nội dung hình ảnh
            }

            # Add tool calls if present (for AI messages)
            if msg.tool_calls and len(msg.tool_calls) > 0:
                msg_dict["tool_calls"] = [
                    {
                        "id": str(tc.id),
                        "name": tc.tool_name,
                        "function": {"name": tc.tool_name},
                        "args": tc.tool_input or {},
                        "tool_call_result": {"content": (tc.tool_output or "")} if tc.status == "success" else None,
                        "status": tc.status,
                        "error_message": tc.error_message,
                    }
                    for tc in msg.tool_calls
                ]

            history.append(msg_dict)

        logger.info(f"Loaded {len(history)} messages from new storage for thread {thread_id}")
        return {"history": history}

    except Exception as e:
        logger.error(f"Lỗi khi lấy lịch sử message của agent: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy lịch sử message của agent: {str(e)}")


@chat.get("/agent/{agent_id}/state")
async def get_agent_state(
    agent_id: str,
    thread_id: str,
    current_user: User = Depends(get_required_user),
    db: Session = Depends(get_db),
):
    try:
        if not agent_manager.get_agent(agent_id):
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} không tồn tại")

        conv_manager = ConversationManager(db)
        _require_user_conversation(conv_manager, thread_id, str(current_user.id))

        agent = agent_manager.get_agent(agent_id)
        graph = await agent.get_graph()
        langgraph_config = {"configurable": {"user_id": str(current_user.id), "thread_id": thread_id}}
        state = await graph.aget_state(langgraph_config)
        agent_state = _extract_agent_state(getattr(state, "values", {})) if state else {}

        return {"agent_state": agent_state}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Lỗi khi lấy AgentState: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy AgentState: {str(e)}")


@chat.get("/agent/{agent_id}/config")
async def get_agent_config(agent_id: str, current_user: User = Depends(get_required_user)):
    """Tải cấu hình agent từ file YAML (cần đăng nhập)"""
    try:
        # Kiểm tra agent có tồn tại không
        if not (agent := agent_manager.get_agent(agent_id)):
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} không tồn tại")

        config = await agent.get_config()
        logger.debug(f"config: {config}, ContextClass: {agent.context_schema=}")
        return {"success": True, "config": config}

    except Exception as e:
        logger.error(f"Lỗi khi tải cấu hình agent: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lỗi khi tải cấu hình agent: {str(e)}")


# ==================== API quản lý thread ====================


class ThreadCreate(BaseModel):
    title: str | None = None
    agent_id: str
    metadata: dict | None = None


class ThreadResponse(BaseModel):
    id: str
    user_id: str
    agent_id: str
    title: str | None = None
    created_at: str
    updated_at: str


class AttachmentResponse(BaseModel):
    file_id: str
    file_name: str
    file_type: str | None = None
    file_size: int
    status: str
    uploaded_at: str
    truncated: bool | None = False


class AttachmentLimits(BaseModel):
    allowed_extensions: list[str]
    max_size_bytes: int


class AttachmentListResponse(BaseModel):
    attachments: list[AttachmentResponse]
    limits: AttachmentLimits


# =============================================================================
# > === Nhóm quản lý conversation ===
# =============================================================================


@chat.post("/thread", response_model=ThreadResponse)
async def create_thread(
    thread: ThreadCreate, db: Session = Depends(get_db), current_user: User = Depends(get_required_user)
):
    """Tạo conversation thread mới (sử dụng hệ thống lưu trữ mới)"""
    thread_id = str(uuid.uuid4())
    logger.debug(f"thread.agent_id: {thread.agent_id}")

    # Tạo conversation sử dụng hệ thống lưu trữ mới
    conv_manager = ConversationManager(db)
    conversation = conv_manager.create_conversation(
        user_id=str(current_user.id),
        agent_id=thread.agent_id,
        title=thread.title or "Conversation mới",
        thread_id=thread_id,
        metadata=thread.metadata,
    )

    logger.info(f"Created conversation with thread_id: {thread_id}")

    return {
        "id": conversation.thread_id,
        "user_id": conversation.user_id,
        "agent_id": conversation.agent_id,
        "title": conversation.title,
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
    }


@chat.get("/threads", response_model=list[ThreadResponse])
async def list_threads(agent_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_required_user)):
    """Lấy tất cả conversation thread của user (sử dụng hệ thống lưu trữ mới)"""
    assert agent_id, "agent_id không được để trống"

    logger.debug(f"agent_id: {agent_id}")

    # Use new storage system
    conv_manager = ConversationManager(db)
    conversations = conv_manager.list_conversations(
        user_id=str(current_user.id),
        agent_id=agent_id,
        status="active",
    )

    return [
        {
            "id": conv.thread_id,
            "user_id": conv.user_id,
            "agent_id": conv.agent_id,
            "title": conv.title,
            "created_at": conv.created_at.isoformat(),
            "updated_at": conv.updated_at.isoformat(),
        }
        for conv in conversations
    ]


@chat.delete("/thread/{thread_id}")
async def delete_thread(thread_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_required_user)):
    """Xóa conversation thread (sử dụng hệ thống lưu trữ mới)"""
    # Sử dụng hệ thống lưu trữ mới
    conv_manager = ConversationManager(db)
    conversation = conv_manager.get_conversation_by_thread_id(thread_id)

    if not conversation or conversation.user_id != str(current_user.id):
        raise HTTPException(status_code=404, detail="Conversation thread không tồn tại")

    # Soft delete
    success = conv_manager.delete_conversation(thread_id, soft_delete=True)

    if not success:
        raise HTTPException(status_code=500, detail="Xóa thất bại")

    return {"message": "Xóa thành công"}


class ThreadUpdate(BaseModel):
    title: str | None = None


@chat.put("/thread/{thread_id}", response_model=ThreadResponse)
async def update_thread(
    thread_id: str,
    thread_update: ThreadUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_required_user),
):
    """Cập nhật thông tin conversation thread (sử dụng hệ thống lưu trữ mới)"""
    # Sử dụng hệ thống lưu trữ mới
    conv_manager = ConversationManager(db)
    conversation = conv_manager.get_conversation_by_thread_id(thread_id)

    if not conversation or conversation.user_id != str(current_user.id) or conversation.status == "deleted":
        raise HTTPException(status_code=404, detail="Conversation thread không tồn tại")

    # Cập nhật conversation
    updated_conv = conv_manager.update_conversation(
        thread_id=thread_id,
        title=thread_update.title,
    )

    if not updated_conv:
        raise HTTPException(status_code=500, detail="Cập nhật thất bại")

    return {
        "id": updated_conv.thread_id,
        "user_id": updated_conv.user_id,
        "agent_id": updated_conv.agent_id,
        "title": updated_conv.title,
        "created_at": updated_conv.created_at.isoformat(),
        "updated_at": updated_conv.updated_at.isoformat(),
    }


@chat.post("/thread/{thread_id}/attachments", response_model=AttachmentResponse)
async def upload_thread_attachment(
    thread_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_required_user),
):
    """Upload và parse attachment thành Markdown, đính kèm vào conversation thread được chỉ định."""
    conv_manager = ConversationManager(db)
    conversation = _require_user_conversation(conv_manager, thread_id, str(current_user.id))

    try:
        conversion = await convert_upload_to_markdown(file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.error(f"Parse attachment thất bại: {exc}")
        raise HTTPException(status_code=500, detail="Parse attachment thất bại, vui lòng thử lại sau") from exc

    attachment_record = {
        "file_id": conversion.file_id,
        "file_name": conversion.file_name,
        "file_type": conversion.file_type,
        "file_size": conversion.file_size,
        "status": "parsed",
        "markdown": conversion.markdown,
        "uploaded_at": utc_isoformat(),
        "truncated": conversion.truncated,
    }
    conv_manager.add_attachment(conversation.id, attachment_record)

    return _serialize_attachment(attachment_record)


@chat.get("/thread/{thread_id}/attachments", response_model=AttachmentListResponse)
async def list_thread_attachments(
    thread_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_required_user),
):
    """Liệt kê tất cả metadata của attachment trong conversation thread hiện tại."""
    conv_manager = ConversationManager(db)
    conversation = _require_user_conversation(conv_manager, thread_id, str(current_user.id))
    attachments = conv_manager.get_attachments(conversation.id)
    return {
        "attachments": [_serialize_attachment(item) for item in attachments],
        "limits": {
            "allowed_extensions": sorted(ATTACHMENT_ALLOWED_EXTENSIONS),
            "max_size_bytes": MAX_ATTACHMENT_SIZE_BYTES,
        },
    }


@chat.delete("/thread/{thread_id}/attachments/{file_id}")
async def delete_thread_attachment(
    thread_id: str,
    file_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_required_user),
):
    """Xóa attachment được chỉ định."""
    conv_manager = ConversationManager(db)
    conversation = _require_user_conversation(conv_manager, thread_id, str(current_user.id))
    removed = conv_manager.remove_attachment(conversation.id, file_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Attachment không tồn tại hoặc đã bị xóa")
    return {"message": "Attachment đã được xóa"}


# =============================================================================
# > === Nhóm feedback message ===
# =============================================================================


class MessageFeedbackRequest(BaseModel):
    rating: str  # 'like' or 'dislike'
    reason: str | None = None  # Optional reason for dislike


class MessageFeedbackResponse(BaseModel):
    id: int
    message_id: int
    rating: str
    reason: str | None
    created_at: str


@chat.post("/message/{message_id}/feedback", response_model=MessageFeedbackResponse)
async def submit_message_feedback(
    message_id: int,
    feedback_data: MessageFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_required_user),
):
    """Submit user feedback for a specific message"""
    try:
        # Validate rating
        if feedback_data.rating not in ["like", "dislike"]:
            raise HTTPException(status_code=422, detail="Rating must be 'like' or 'dislike'")

        # Verify message exists and get conversation to check permissions
        message = db.query(Message).filter_by(id=message_id).first()

        if not message:
            raise HTTPException(status_code=404, detail="Message not found")

        # Verify user has access to this message (through conversation)
        conversation = db.query(Conversation).filter_by(id=message.conversation_id).first()
        if not conversation or conversation.user_id != str(current_user.id):
            raise HTTPException(status_code=403, detail="Access denied")

        # Check if feedback already exists (user can only submit once)
        existing_feedback = (
            db.query(MessageFeedback).filter_by(message_id=message_id, user_id=str(current_user.id)).first()
        )

        if existing_feedback:
            raise HTTPException(status_code=409, detail="Feedback already submitted for this message")

        # Create new feedback
        new_feedback = MessageFeedback(
            message_id=message_id,
            user_id=str(current_user.id),
            rating=feedback_data.rating,
            reason=feedback_data.reason,
        )

        db.add(new_feedback)
        db.commit()
        db.refresh(new_feedback)

        logger.info(f"User {current_user.id} submitted {feedback_data.rating} feedback for message {message_id}")

        return MessageFeedbackResponse(
            id=new_feedback.id,
            message_id=new_feedback.message_id,
            rating=new_feedback.rating,
            reason=new_feedback.reason,
            created_at=new_feedback.created_at.isoformat(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error submitting message feedback: {e}, {traceback.format_exc()}")
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to submit feedback: {str(e)}")


@chat.get("/message/{message_id}/feedback")
async def get_message_feedback(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_required_user),
):
    """Get feedback status for a specific message (for current user)"""
    try:
        # Get user's feedback for this message
        feedback = db.query(MessageFeedback).filter_by(message_id=message_id, user_id=str(current_user.id)).first()

        if not feedback:
            return {"has_feedback": False, "feedback": None}

        return {
            "has_feedback": True,
            "feedback": {
                "id": feedback.id,
                "rating": feedback.rating,
                "reason": feedback.reason,
                "created_at": feedback.created_at.isoformat(),
            },
        }

    except Exception as e:
        logger.error(f"Error getting message feedback: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get feedback: {str(e)}")


# =============================================================================
# > === Nhóm hỗ trợ hình ảnh đa phương thức ===
# =============================================================================


@chat.post("/image/upload", response_model=ImageUploadResponse)
async def upload_image(file: UploadFile = File(...), current_user: User = Depends(get_required_user)):
    """
    Upload và xử lý hình ảnh, trả về dữ liệu hình ảnh được encode base64
    """
    try:
        # Xác thực loại file
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Chỉ hỗ trợ upload file hình ảnh")

        # Đọc nội dung file
        image_data = await file.read()

        # Kiểm tra kích thước file (giới hạn 10MB, vượt quá sẽ nén xuống 5MB)
        if len(image_data) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File hình ảnh quá lớn, vui lòng upload hình ảnh nhỏ hơn 10MB")

        # Xử lý hình ảnh
        result = process_uploaded_image(image_data, file.filename)

        if not result["success"]:
            raise HTTPException(status_code=400, detail=f"Xử lý hình ảnh thất bại: {result['error']}")

        logger.info(
            f"User {current_user.id} đã upload hình ảnh thành công: {file.filename}, "
            f"Kích thước: {result['width']}x{result['height']}, "
            f"Định dạng: {result['format']}, "
            f"Size: {result['size_bytes']} bytes"
        )

        return ImageUploadResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Xử lý upload hình ảnh thất bại: {str(e)}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Xử lý hình ảnh thất bại: {str(e)}")
