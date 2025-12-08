"""Context Window Management Middleware - Quản lý context window để tránh vượt quá giới hạn token"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse

from src.utils import logger


def estimate_tokens(text: str | list | Any) -> int:
    """
    Ước tính số lượng tokens từ text
    Quy tắc conservative: 1 token ≈ 3 characters (ước tính cao hơn để an toàn)
    Tiếng Việt và tiếng Trung thường có tỷ lệ token/char cao hơn tiếng Anh
    """
    if not text:
        return 0
    
    # Xử lý text có thể là string hoặc list (multimodal)
    if isinstance(text, list):
        # Multimodal content: tính tổng tokens của tất cả các phần tử
        total = 0
        for item in text:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    # Ước tính conservative: 1 token = 3 chars (thay vì 3.5)
                    total += int(len(str(item.get("text", ""))) / 3.0)
                elif item.get("type") == "image_url":
                    # Image tokens: ước tính ~85 tokens per image
                    total += 85
            else:
                total += int(len(str(item)) / 3.0)
        return total
    
    # Ước tính conservative: 1 token = 3 chars (thay vì 3.5 để an toàn hơn)
    return int(len(str(text)) / 3.0)


def get_message_content(msg: Any) -> str | list:
    """Lấy content từ message object hoặc dict"""
    if isinstance(msg, dict):
        return msg.get("content", "")
    elif hasattr(msg, "content"):
        return msg.content
    else:
        return ""


def get_message_role(msg: Any) -> str:
    """Lấy role từ message object hoặc dict"""
    if isinstance(msg, dict):
        return msg.get("role", "")
    
    # Kiểm tra message type từ LangChain
    msg_type = type(msg).__name__
    if "System" in msg_type:
        return "system"
    elif "Human" in msg_type or "User" in msg_type:
        return "user"
    elif "AI" in msg_type or "Assistant" in msg_type:
        return "assistant"
    elif "Tool" in msg_type:
        return "tool"
    else:
        # Fallback: kiểm tra attribute
        if hasattr(msg, "role"):
            return msg.role
        return ""


def has_tool_calls(msg: Any) -> bool:
    """Kiểm tra message có tool_calls không"""
    if isinstance(msg, dict):
        return bool(msg.get("tool_calls"))
    elif hasattr(msg, "tool_calls"):
        tool_calls = getattr(msg, "tool_calls", None)
        return bool(tool_calls and len(tool_calls) > 0)
    return False


def get_tool_call_ids(msg: Any) -> list[str]:
    """Lấy danh sách tool_call_id từ message"""
    if isinstance(msg, dict):
        tool_calls = msg.get("tool_calls", [])
        return [tc.get("id") for tc in tool_calls if isinstance(tc, dict) and tc.get("id")]
    elif hasattr(msg, "tool_calls"):
        tool_calls = getattr(msg, "tool_calls", None) or []
        ids = []
        for tc in tool_calls:
            if isinstance(tc, dict):
                ids.append(tc.get("id"))
            elif hasattr(tc, "id"):
                ids.append(tc.id)
        return [id for id in ids if id]
    return []


def get_tool_message_call_id(msg: Any) -> str | None:
    """Lấy tool_call_id từ ToolMessage"""
    if isinstance(msg, dict):
        return msg.get("tool_call_id") or msg.get("id")
    elif hasattr(msg, "tool_call_id"):
        return getattr(msg, "tool_call_id", None)
    elif hasattr(msg, "id"):
        return getattr(msg, "id", None)
    return None


def truncate_message_content(msg: Any, max_chars: int) -> Any:
    """Truncate content của một message và trả về message mới"""
    content = get_message_content(msg)
    
    # Không truncate ToolMessage - chúng quan trọng cho tool calling flow
    role = get_message_role(msg)
    if role == "tool":
        return msg
    
    if isinstance(msg, dict):
        # Dictionary message
        if isinstance(content, str):
            truncated = content[:int(max_chars)]
            truncated += "\n\n[Tin nhắn đã được cắt ngắn do vượt quá giới hạn context window]"
            return {**msg, "content": truncated}
        elif isinstance(content, list):
            # Multimodal content - truncate text parts
            truncated_parts = []
            remaining_chars = max_chars
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    text = str(item.get("text", ""))
                    if len(text) <= remaining_chars:
                        truncated_parts.append(item)
                        remaining_chars -= len(text)
                    else:
                        truncated_text = text[:int(remaining_chars)]
                        truncated_text += "\n\n[Tin nhắn đã được cắt ngắn do vượt quá giới hạn context window]"
                        truncated_parts.append({**item, "text": truncated_text})
                        break
                else:
                    truncated_parts.append(item)
            return {**msg, "content": truncated_parts}
        return msg
    else:
        # LangChain message object - sử dụng model_copy để tạo bản sao an toàn
        try:
            if isinstance(content, str):
                truncated = content[:int(max_chars)]
                truncated += "\n\n[Tin nhắn đã được cắt ngắn do vượt quá giới hạn context window]"
                # Sử dụng model_copy nếu có (Pydantic v2) - cách an toàn nhất
                if hasattr(msg, "model_copy"):
                    return msg.model_copy(update={"content": truncated})
                # Fallback: tạo message mới với content đã truncate
                # Chỉ truyền content vào constructor, không copy attributes khác để tránh lỗi
                return type(msg)(content=truncated)
            elif isinstance(content, list):
                # Multimodal - truncate text parts
                truncated_parts = []
                remaining_chars = max_chars
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        text = str(item.get("text", ""))
                        if len(text) <= remaining_chars:
                            truncated_parts.append(item)
                            remaining_chars -= len(text)
                        else:
                            truncated_text = text[:int(remaining_chars)]
                            truncated_text += "\n\n[Tin nhắn đã được cắt ngắn do vượt quá giới hạn context window]"
                            truncated_parts.append({**item, "text": truncated_text})
                            break
                    else:
                        truncated_parts.append(item)
                # Sử dụng model_copy nếu có
                if hasattr(msg, "model_copy"):
                    return msg.model_copy(update={"content": truncated_parts})
                # Fallback: tạo message mới
                return type(msg)(content=truncated_parts)
        except (TypeError, AttributeError, ValueError) as e:
            # Nếu không thể truncate an toàn, giữ nguyên message gốc
            logger.warning(f"Failed to truncate message {type(msg).__name__}: {e}, keeping original")
            return msg
        
        return msg


def truncate_messages(messages: list[Any], max_tokens: int, preserve_system: bool = True) -> list[Any]:
    """
    Truncate messages để không vượt quá max_tokens
    QUAN TRỌNG: Đảm bảo ToolMessage luôn đi sau AIMessage có tool_calls tương ứng
    
    Args:
        messages: Danh sách messages (có thể là dict hoặc LangChain message objects)
        max_tokens: Số tokens tối đa
        preserve_system: Giữ lại system messages (không truncate)
    
    Returns:
        Danh sách messages đã được truncate
    """
    if not messages:
        return messages
    
    # Tính tổng tokens
    total_tokens = sum(estimate_tokens(get_message_content(msg)) for msg in messages)
    
    if total_tokens <= max_tokens:
        return messages
    
    logger.warning(f"Messages exceed token limit: {total_tokens} > {max_tokens}, truncating...")
    
    # Tách system messages và user/assistant messages
    system_messages = []
    other_messages = []
    
    for msg in messages:
        role = get_message_role(msg)
        if preserve_system and role == "system":
            system_messages.append(msg)
        else:
            other_messages.append(msg)
    
    # Tính tokens của system messages
    system_tokens = sum(estimate_tokens(get_message_content(msg)) for msg in system_messages)
    # Reserve 2000 tokens cho buffer (functions, overhead, safety margin)
    available_tokens = max_tokens - system_tokens - 2000
    
    if available_tokens < 0:
        logger.error("System messages exceed token limit, cannot preserve all")
        # Truncate system messages nếu cần
        truncated_system = []
        for msg in system_messages:
            content = get_message_content(msg)
            if estimate_tokens(content) > max_tokens // 2:
                # Truncate system message
                max_chars = (max_tokens // 2) * 3.5
                truncated_msg = truncate_message_content(msg, max_chars)
                # Thay thế content với truncated version
                if isinstance(truncated_msg, dict):
                    truncated_msg["content"] = truncated_msg["content"].replace(
                        "[Tin nhắn đã được cắt ngắn", "[System prompt đã được cắt ngắn"
                    )
                truncated_system.append(truncated_msg)
            else:
                truncated_system.append(msg)
        system_messages = truncated_system
        available_tokens = max_tokens - sum(estimate_tokens(get_message_content(msg)) for msg in system_messages) - 1000
    
    # Xử lý từ cuối lên (giữ lại messages gần nhất)
    # QUAN TRỌNG: Phải giữ nguyên các cặp AIMessage-ToolMessage
    # ToolMessage PHẢI đi sau AIMessage có tool_calls tương ứng
    truncated_other = []
    current_tokens = 0
    
    # Xử lý từ cuối lên
    i = len(other_messages) - 1
    while i >= 0:
        msg = other_messages[i]
        role = get_message_role(msg)
        msg_tokens = estimate_tokens(get_message_content(msg))
        
        # Xử lý AIMessage có tool_calls: phải giữ cùng với ToolMessage tương ứng
        if role == "assistant" and has_tool_calls(msg):
            # Tìm các ToolMessage tương ứng đi sau AIMessage này (trong original order)
            tool_call_ids = get_tool_call_ids(msg)
            tool_msgs = []
            tool_msgs_tokens = 0
            j = i + 1
            
            # Tìm các ToolMessage đi ngay sau AIMessage này
            while j < len(other_messages):
                next_msg = other_messages[j]
                next_role = get_message_role(next_msg)
                
                if next_role == "tool":
                    next_tool_call_id = get_tool_message_call_id(next_msg)
                    if next_tool_call_id and next_tool_call_id in tool_call_ids:
                        tool_msgs.append(next_msg)
                        tool_msgs_tokens += estimate_tokens(get_message_content(next_msg))
                        j += 1
                    else:
                        break
                else:
                    break
            
            # Tính tổng tokens cho cả cặp AIMessage + ToolMessages
            total_pair_tokens = msg_tokens + tool_msgs_tokens
            
            if current_tokens + total_pair_tokens <= available_tokens:
                # Giữ cả cặp: Insert ToolMessages trước, sau đó AIMessage
                # (vì insert(0) sẽ đảo ngược, nên insert ToolMessages trước để có thứ tự đúng)
                for tool_msg in reversed(tool_msgs):
                    truncated_other.insert(0, tool_msg)
                truncated_other.insert(0, msg)  # AIMessage sẽ ở đầu (đúng thứ tự)
                current_tokens += total_pair_tokens
                i -= 1
            else:
                # Không đủ tokens cho cả cặp → bỏ qua cả cặp
                logger.warning(f"Insufficient tokens for AI-Tool message pair, skipping both")
                i -= 1
        
        # Bỏ qua ToolMessage đơn lẻ - chúng sẽ được xử lý cùng với AIMessage
        elif role == "tool":
            # ToolMessage đơn lẻ sẽ được skip - chỉ xử lý khi đi cùng với AIMessage
            i -= 1
        
        # Xử lý user messages và assistant messages không có tool_calls
        elif role in ["user", "assistant"]:
            if current_tokens + msg_tokens <= available_tokens:
                truncated_other.insert(0, msg)
                current_tokens += msg_tokens
                i -= 1
            else:
                # Truncate message này nếu cần
                remaining_tokens = available_tokens - current_tokens
                if remaining_tokens > 100:  # Chỉ truncate nếu còn đủ tokens
                    max_chars = remaining_tokens * 3.5
                    try:
                        truncated_msg = truncate_message_content(msg, max_chars)
                        truncated_other.insert(0, truncated_msg)
                    except Exception as e:
                        logger.warning(f"Failed to truncate message: {e}, skipping truncation")
                        truncated_other.insert(0, msg)
                break
        else:
            # Message type khác → giữ nguyên nếu đủ tokens
            if current_tokens + msg_tokens <= available_tokens:
                truncated_other.insert(0, msg)
                current_tokens += msg_tokens
            i -= 1
    
    result = system_messages + truncated_other
    
    final_tokens = sum(estimate_tokens(get_message_content(msg)) for msg in result)
    logger.info(f"Truncated messages: {len(messages)} -> {len(result)} messages, {total_tokens} -> {final_tokens} tokens")
    
    return result


class ContextWindowMiddleware(AgentMiddleware):
    """
    Middleware quản lý context window để tránh vượt quá giới hạn token của model
    
    Tự động truncate messages khi tổng số tokens vượt quá giới hạn
    """
    
    def __init__(self, max_tokens: int = 90000, preserve_system: bool = True):
        """
        Args:
            max_tokens: Số tokens tối đa (mặc định 90000 để có buffer an toàn với model 100k limit)
            preserve_system: Giữ lại system messages (không truncate)
        """
        super().__init__()
        self.max_tokens = max_tokens
        self.preserve_system = preserve_system
    
    async def awrap_model_call(
        self, request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]
    ) -> ModelResponse:
        """Wrap model call và truncate messages nếu cần"""
        
        try:
            messages = request.messages
            
            # Kiểm tra messages hợp lệ
            if not messages or not isinstance(messages, list):
                return await handler(request)
            
            # Tính tokens trước khi truncate để log
            total_tokens_before = sum(estimate_tokens(get_message_content(msg)) for msg in messages)
            
            # Kiểm tra và truncate nếu cần
            truncated_messages = truncate_messages(messages, self.max_tokens, self.preserve_system)
            
            # Tính tokens sau khi truncate
            total_tokens_after = sum(estimate_tokens(get_message_content(msg)) for msg in truncated_messages)
            
            if len(truncated_messages) != len(messages) or total_tokens_before != total_tokens_after:
                logger.warning(
                    f"Context window exceeded: {total_tokens_before} tokens -> {total_tokens_after} tokens, "
                    f"truncated {len(messages)} -> {len(truncated_messages)} messages"
                )
                request = request.override(messages=truncated_messages)
            elif total_tokens_before > self.max_tokens:
                # Nếu vẫn vượt quá sau khi truncate, log warning
                logger.warning(
                    f"Messages still exceed limit after truncation: {total_tokens_after} > {self.max_tokens} tokens"
                )
        except Exception as e:
            # Nếu có lỗi trong quá trình truncate, log và tiếp tục với messages gốc
            logger.error(f"Error in context window middleware: {e}, using original messages")
            import traceback
            logger.error(traceback.format_exc())
            # Không override request, giữ nguyên messages gốc
        
        return await handler(request)


# Tạo middleware instance mặc định
# Giảm xuống 90000 để có buffer lớn hơn (model limit 100k, cần buffer cho functions và overhead)
context_window_manager = ContextWindowMiddleware(max_tokens=90000, preserve_system=True)
