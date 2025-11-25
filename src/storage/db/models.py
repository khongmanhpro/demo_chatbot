import datetime as dt

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

from src.utils.datetime_utils import coerce_datetime, utc_isoformat, utc_now

Base = declarative_base()


## Removed legacy RDBMS knowledge models (KnowledgeDatabase/KnowledgeFile/KnowledgeNode)


class Conversation(Base):
    """Conversation table - new storage system"""

    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="Primary key")
    thread_id = Column(String(64), unique=True, index=True, nullable=False, comment="Thread ID (UUID)")
    user_id = Column(String(64), index=True, nullable=False, comment="User ID")
    agent_id = Column(String(64), index=True, nullable=False, comment="Agent ID")
    title = Column(String(255), nullable=True, comment="Conversation title")
    status = Column(String(20), default="active", comment="Status: active/archived/deleted")
    created_at = Column(DateTime, default=utc_now, comment="Creation time")
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, comment="Update time")
    extra_metadata = Column(JSON, nullable=True, comment="Additional metadata")

    # Relationships
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    stats = relationship(
        "ConversationStats", back_populates="conversation", uselist=False, cascade="all, delete-orphan"
    )

    def to_dict(self):
        def format_utc_datetime(dt_value):
            if dt_value is None:
                return None
            if dt_value.tzinfo is None:
                dt_value = dt_value.replace(tzinfo=dt.UTC)
            return utc_isoformat(dt_value)

        return {
            "id": self.id,
            "thread_id": self.thread_id,
            "user_id": self.user_id,
            "agent_id": self.agent_id,
            "title": self.title,
            "status": self.status,
            "created_at": format_utc_datetime(self.created_at),
            "updated_at": format_utc_datetime(self.updated_at),
            "metadata": self.extra_metadata or {},
        }


class Message(Base):
    """Message table - stores conversation messages"""

    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="Primary key")
    conversation_id = Column(
        Integer, ForeignKey("conversations.id"), nullable=False, index=True, comment="Conversation ID"
    )
    role = Column(String(20), nullable=False, comment="Message role: user/assistant/system/tool")
    content = Column(Text, nullable=False, comment="Message content")
    message_type = Column(String(30), default="text", comment="Message type: text/tool_call/tool_result")
    created_at = Column(DateTime, default=utc_now, comment="Creation time")
    token_count = Column(Integer, nullable=True, comment="Token count (optional)")
    extra_metadata = Column(JSON, nullable=True, comment="Additional metadata (complete message dump)")
    image_content = Column(Text, nullable=True, comment="Base64 encoded image content for multimodal messages")

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")
    tool_calls = relationship("ToolCall", back_populates="message", cascade="all, delete-orphan")

    def to_dict(self):
        def format_utc_datetime(dt_value):
            if dt_value is None:
                return None
            if dt_value.tzinfo is None:
                dt_value = dt_value.replace(tzinfo=dt.UTC)
            return utc_isoformat(dt_value)

        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "role": self.role,
            "content": self.content,
            "message_type": self.message_type,
            "created_at": format_utc_datetime(self.created_at),
            "token_count": self.token_count,
            "metadata": self.extra_metadata or {},
            "image_content": self.image_content,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls] if self.tool_calls else [],
        }

    def to_simple_dict(self):
        return {
            "role": self.role,
            "content": self.content,
        }


class ToolCall(Base):
    """ToolCall table - stores tool invocations"""

    __tablename__ = "tool_calls"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="Primary key")
    message_id = Column(Integer, ForeignKey("messages.id"), nullable=False, index=True, comment="Message ID")
    langgraph_tool_call_id = Column(
        String(100), nullable=True, index=True, comment="LangGraph tool_call_id for matching"
    )
    tool_name = Column(String(100), nullable=False, comment="Tool name")
    tool_input = Column(JSON, nullable=True, comment="Tool input parameters")
    tool_output = Column(Text, nullable=True, comment="Tool execution result")
    status = Column(String(20), default="pending", comment="Status: pending/success/error")
    error_message = Column(Text, nullable=True, comment="Error message if failed")
    created_at = Column(DateTime, default=utc_now, comment="Creation time")

    # Relationships
    message = relationship("Message", back_populates="tool_calls")

    def to_dict(self):
        def format_utc_datetime(dt_value):
            if dt_value is None:
                return None
            if dt_value.tzinfo is None:
                dt_value = dt_value.replace(tzinfo=dt.UTC)
            return utc_isoformat(dt_value)

        return {
            "id": self.id,
            "message_id": self.message_id,
            "langgraph_tool_call_id": self.langgraph_tool_call_id,
            "tool_name": self.tool_name,
            "tool_input": self.tool_input or {},
            "tool_output": self.tool_output,
            "status": self.status,
            "error_message": self.error_message,
            "created_at": format_utc_datetime(self.created_at),
        }


class ConversationStats(Base):
    """ConversationStats table - stores conversation statistics"""

    __tablename__ = "conversation_stats"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="Primary key")
    conversation_id = Column(
        Integer, ForeignKey("conversations.id"), unique=True, nullable=False, comment="Conversation ID"
    )
    message_count = Column(Integer, default=0, comment="Total message count")
    total_tokens = Column(Integer, default=0, comment="Total tokens used")
    model_used = Column(String(100), nullable=True, comment="Model used")
    user_feedback = Column(JSON, nullable=True, comment="User feedback")
    created_at = Column(DateTime, default=utc_now, comment="Creation time")
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, comment="Update time")

    # Relationships
    conversation = relationship("Conversation", back_populates="stats")

    def to_dict(self):
        def format_utc_datetime(dt_value):
            if dt_value is None:
                return None
            if dt_value.tzinfo is None:
                dt_value = dt_value.replace(tzinfo=dt.UTC)
            return utc_isoformat(dt_value)

        return {
            "id": self.id,
            "conversation_id": self.conversation_id,
            "message_count": self.message_count,
            "total_tokens": self.total_tokens,
            "model_used": self.model_used,
            "user_feedback": self.user_feedback or {},
            "created_at": format_utc_datetime(self.created_at),
            "updated_at": format_utc_datetime(self.updated_at),
        }


class User(Base):
    """Model người dùng"""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, nullable=False, unique=True, index=True)  # Tên hiển thị, 2-20 ký tự
    user_id = Column(String, nullable=False, unique=True, index=True)  # ID đăng nhập, được tạo từ username
    phone_number = Column(String, nullable=True, unique=True, index=True)  # Số điện thoại, phương thức đăng nhập tùy chọn
    avatar = Column(String, nullable=True)  # URL avatar
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False, default="user")  # Vai trò: superadmin, admin, user
    created_at = Column(DateTime, default=utc_now)
    last_login = Column(DateTime, nullable=True)

    # Các trường liên quan đến giới hạn đăng nhập thất bại
    login_failed_count = Column(Integer, nullable=False, default=0)  # Số lần đăng nhập thất bại
    last_failed_login = Column(DateTime, nullable=True)  # Thời gian đăng nhập thất bại lần cuối
    login_locked_until = Column(DateTime, nullable=True)  # Khóa đến khi nào

    # Các trường liên quan đến soft delete
    is_deleted = Column(Integer, nullable=False, default=0, index=True)  # Đã xóa chưa: 0=chưa, 1=đã xóa
    deleted_at = Column(DateTime, nullable=True)  # Thời gian xóa

    # Liên kết với operation logs
    operation_logs = relationship("OperationLog", back_populates="user", cascade="all, delete-orphan")

    def to_dict(self, include_password=False):
        # SQLite lưu naive datetime, cần đánh dấu UTC trước khi chuyển đổi
        def format_utc_datetime(dt_value):
            if dt_value is None:
                return None
            # Nếu là naive datetime, giả định nó là UTC (vì code sử dụng utc_now() để lưu)
            if dt_value.tzinfo is None:
                dt_value = dt_value.replace(tzinfo=dt.UTC)
            return utc_isoformat(dt_value)

        result = {
            "id": self.id,
            "username": self.username,
            "user_id": self.user_id,
            "phone_number": self.phone_number,
            "avatar": self.avatar,
            "role": self.role,
            "created_at": format_utc_datetime(self.created_at),
            "last_login": format_utc_datetime(self.last_login),
            "login_failed_count": self.login_failed_count,
            "last_failed_login": format_utc_datetime(self.last_failed_login),
            "login_locked_until": format_utc_datetime(self.login_locked_until),
            "is_deleted": self.is_deleted,
            "deleted_at": format_utc_datetime(self.deleted_at),
        }
        if include_password:
            result["password_hash"] = self.password_hash
        return result

    def is_login_locked(self):
        """Kiểm tra xem user có đang bị khóa đăng nhập không"""
        lock_deadline = coerce_datetime(self.login_locked_until)
        if lock_deadline is None:
            return False
        return utc_now() < lock_deadline

    def get_remaining_lock_time(self):
        """Lấy thời gian khóa còn lại (giây)"""
        lock_deadline = coerce_datetime(self.login_locked_until)
        if lock_deadline is None:
            return 0
        remaining = int((lock_deadline - utc_now()).total_seconds())
        return max(0, remaining)

    def calculate_lock_duration(self):
        """Tính thời gian khóa dựa trên số lần thất bại (giây)"""
        if self.login_failed_count < 10:
            return 0

        # Từ lần thất bại thứ 10 trở đi, thời gian chờ bắt đầu từ 1 giây, mỗi lần nhân đôi
        wait_seconds = 2 ** (self.login_failed_count - 10)

        # Thời gian khóa tối đa: 365 ngày
        max_seconds = 365 * 24 * 60 * 60
        return min(wait_seconds, max_seconds)

    def increment_failed_login(self):
        """Tăng số lần đăng nhập thất bại và thiết lập thời gian khóa"""
        self.login_failed_count += 1
        self.last_failed_login = utc_now()

        lock_duration = self.calculate_lock_duration()
        if lock_duration > 0:
            self.login_locked_until = utc_now() + dt.timedelta(seconds=lock_duration)

    def reset_failed_login(self):
        """Reset các trường liên quan đến đăng nhập thất bại"""
        self.login_failed_count = 0
        self.last_failed_login = None
        self.login_locked_until = None


class OperationLog(Base):
    """Model operation log"""

    __tablename__ = "operation_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    operation = Column(String, nullable=False)
    details = Column(Text, nullable=True)
    ip_address = Column(String, nullable=True)
    timestamp = Column(DateTime, default=utc_now)

    # Liên kết với user
    user = relationship("User", back_populates="operation_logs")

    def to_dict(self):
        def format_utc_datetime(dt_value):
            if dt_value is None:
                return None
            if dt_value.tzinfo is None:
                dt_value = dt_value.replace(tzinfo=dt.UTC)
            return utc_isoformat(dt_value)

        return {
            "id": self.id,
            "user_id": self.user_id,
            "operation": self.operation,
            "details": self.details,
            "ip_address": self.ip_address,
            "timestamp": format_utc_datetime(self.timestamp),
        }


class MessageFeedback(Base):
    """Message feedback table - stores user feedback on AI responses"""

    __tablename__ = "message_feedbacks"

    id = Column(Integer, primary_key=True, autoincrement=True, comment="Primary key")
    message_id = Column(
        Integer, ForeignKey("messages.id"), nullable=False, index=True, comment="Message ID being rated"
    )
    user_id = Column(String(64), nullable=False, index=True, comment="User ID who provided feedback")
    rating = Column(String(10), nullable=False, comment="Feedback rating: like or dislike")
    reason = Column(Text, nullable=True, comment="Optional reason for dislike feedback")
    created_at = Column(DateTime, default=utc_now, comment="Feedback creation time")

    # Relationships
    message = relationship("Message", backref="feedbacks")

    def to_dict(self):
        def format_utc_datetime(dt_value):
            if dt_value is None:
                return None
            if dt_value.tzinfo is None:
                dt_value = dt_value.replace(tzinfo=dt.UTC)
            return utc_isoformat(dt_value)

        return {
            "id": self.id,
            "message_id": self.message_id,
            "user_id": self.user_id,
            "rating": self.rating,
            "reason": self.reason,
            "created_at": format_utc_datetime(self.created_at),
        }
