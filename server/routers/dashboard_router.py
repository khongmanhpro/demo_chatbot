"""
Dashboard Router - Statistics and monitoring endpoints

Provides centralized dashboard APIs for monitoring system-wide statistics.
"""

import traceback
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import String, cast, distinct, func, or_
from sqlalchemy.orm import Session

from server.routers.auth_router import get_admin_user
from server.utils.auth_middleware import get_db
from src.storage.conversation import ConversationManager
from src.storage.db.models import User
from src.utils.datetime_utils import UTC, ensure_shanghai, shanghai_now, utc_now
from src.utils.logging_config import logger


dashboard = APIRouter(prefix="/dashboard", tags=["Dashboard"])


# =============================================================================
# Response Models
# =============================================================================


class UserActivityStats(BaseModel):
    """Thống kê hoạt động người dùng"""

    total_users: int
    active_users_24h: int
    active_users_30d: int
    daily_active_users: list[dict]  # Người dùng hoạt động hàng ngày trong 7 ngày gần nhất


class ToolCallStats(BaseModel):
    """Thống kê gọi tool"""

    total_calls: int
    successful_calls: int
    failed_calls: int
    success_rate: float
    most_used_tools: list[dict]
    tool_error_distribution: dict
    daily_tool_calls: list[dict]  # Số lượng gọi tool hàng ngày trong 7 ngày gần nhất


class KnowledgeStats(BaseModel):
    """Thống kê knowledge base"""

    total_databases: int
    total_files: int
    total_nodes: int
    total_storage_size: int  # Byte
    databases_by_type: dict
    file_type_distribution: dict


class AgentAnalytics(BaseModel):
    """Phân tích AI agent"""

    total_agents: int
    agent_conversation_counts: list[dict]
    agent_satisfaction_rates: list[dict]
    agent_tool_usage: list[dict]
    top_performing_agents: list[dict]


class ConversationListItem(BaseModel):
    """Conversation list item"""

    thread_id: str
    user_id: str
    agent_id: str
    title: str
    status: str
    message_count: int
    created_at: str
    updated_at: str


class ConversationDetailResponse(BaseModel):
    """Conversation detail"""

    thread_id: str
    user_id: str
    agent_id: str
    title: str
    status: str
    message_count: int
    created_at: str
    updated_at: str
    total_tokens: int
    messages: list[dict]


# =============================================================================
# Conversation Management
# =============================================================================


@dashboard.get("/conversations", response_model=list[ConversationListItem])
async def get_all_conversations(
    user_id: str | None = None,
    agent_id: str | None = None,
    status: str = "active",
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get all conversations (Admin only)"""
    from src.storage.db.models import Conversation, ConversationStats

    try:
        # Build query
        query = db.query(Conversation, ConversationStats).outerjoin(
            ConversationStats, Conversation.id == ConversationStats.conversation_id
        )

        # Apply filters
        if user_id:
            query = query.filter(Conversation.user_id == user_id)
        if agent_id:
            query = query.filter(Conversation.agent_id == agent_id)
        if status != "all":
            query = query.filter(Conversation.status == status)

        # Order and paginate
        query = query.order_by(Conversation.updated_at.desc()).limit(limit).offset(offset)

        results = query.all()

        return [
            {
                "thread_id": conv.thread_id,
                "user_id": conv.user_id,
                "agent_id": conv.agent_id,
                "title": conv.title,
                "status": conv.status,
                "message_count": stats.message_count if stats else 0,
                "created_at": conv.created_at.isoformat(),
                "updated_at": conv.updated_at.isoformat(),
            }
            for conv, stats in results
        ]
    except Exception as e:
        logger.error(f"Error getting conversations: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get conversations: {str(e)}")


@dashboard.get("/conversations/{thread_id}", response_model=ConversationDetailResponse)
async def get_conversation_detail(
    thread_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get conversation detail (Admin only)"""
    try:
        conv_manager = ConversationManager(db)
        conversation = conv_manager.get_conversation_by_thread_id(thread_id)

        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")

        # Get messages and stats
        messages = conv_manager.get_messages(conversation.id)
        stats = conv_manager.get_stats(conversation.id)

        # Format messages
        message_list = []
        for msg in messages:
            msg_dict = {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "message_type": msg.message_type,
                "created_at": msg.created_at.isoformat(),
            }

            # Include tool calls if present
            if msg.tool_calls:
                msg_dict["tool_calls"] = [
                    {
                        "id": tc.id,
                        "tool_name": tc.tool_name,
                        "tool_input": tc.tool_input,
                        "tool_output": tc.tool_output,
                        "status": tc.status,
                    }
                    for tc in msg.tool_calls
                ]

            message_list.append(msg_dict)

        return {
            "thread_id": conversation.thread_id,
            "user_id": conversation.user_id,
            "agent_id": conversation.agent_id,
            "title": conversation.title,
            "status": conversation.status,
            "message_count": stats.message_count if stats else len(message_list),
            "created_at": conversation.created_at.isoformat(),
            "updated_at": conversation.updated_at.isoformat(),
            "total_tokens": stats.total_tokens if stats else 0,
            "messages": message_list,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting conversation detail: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get conversation detail: {str(e)}")


# =============================================================================
# User Activity Statistics
# =============================================================================


@dashboard.get("/stats/users", response_model=UserActivityStats)
async def get_user_activity_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get user activity statistics (Admin only)"""
    try:
        from src.storage.db.models import User, Conversation

        now = utc_now()

        # Conversations may store either the numeric user primary key or the login user_id string.
        # Join condition accounts for both representations.
        user_join_condition = or_(
            Conversation.user_id == User.user_id,
            Conversation.user_id == cast(User.id, String),
        )

        # Thống kê người dùng cơ bản (loại trừ người dùng đã xóa)
        total_users = db.query(func.count(User.id)).filter(User.is_deleted == 0).scalar() or 0

        # Số người dùng hoạt động trong các khoảng thời gian khác nhau (dựa trên hoạt động conversation, loại trừ người dùng đã xóa)
        active_users_24h = (
            db.query(func.count(distinct(User.id)))
            .select_from(Conversation)
            .join(User, user_join_condition)
            .filter(Conversation.updated_at >= now - timedelta(days=1), User.is_deleted == 0)
            .scalar()
            or 0
        )

        active_users_30d = (
            db.query(func.count(distinct(User.id)))
            .select_from(Conversation)
            .join(User, user_join_condition)
            .filter(Conversation.updated_at >= now - timedelta(days=30), User.is_deleted == 0)
            .scalar()
            or 0
        )
        # Người dùng hoạt động hàng ngày trong 7 ngày gần nhất (loại trừ người dùng đã xóa)
        daily_active_users = []
        for i in range(7):
            day_start = now - timedelta(days=i + 1)
            day_end = now - timedelta(days=i)

            active_count = (
                db.query(func.count(distinct(User.id)))
                .select_from(Conversation)
                .join(User, user_join_condition)
                .filter(Conversation.updated_at >= day_start, Conversation.updated_at < day_end, User.is_deleted == 0)
                .scalar()
                or 0
            )

            daily_active_users.append({"date": day_start.strftime("%Y-%m-%d"), "active_users": active_count})

        return UserActivityStats(
            total_users=total_users,
            active_users_24h=active_users_24h,
            active_users_30d=active_users_30d,
            daily_active_users=list(reversed(daily_active_users)),  # Sắp xếp theo thời gian tăng dần
        )

    except Exception as e:
        logger.error(f"Error getting user activity stats: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get user activity stats: {str(e)}")


# =============================================================================
# Tool Call Statistics
# =============================================================================


@dashboard.get("/stats/tools", response_model=ToolCallStats)
async def get_tool_call_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get tool call statistics (Admin only)"""
    try:
        from src.storage.db.models import ToolCall

        now = utc_now()

        # Thống kê gọi tool cơ bản
        total_calls = db.query(func.count(ToolCall.id)).scalar() or 0
        successful_calls = db.query(func.count(ToolCall.id)).filter(ToolCall.status == "success").scalar() or 0
        failed_calls = total_calls - successful_calls
        success_rate = round((successful_calls / total_calls * 100), 2) if total_calls > 0 else 0

        # Tool được sử dụng nhiều nhất
        most_used_tools = (
            db.query(ToolCall.tool_name, func.count(ToolCall.id).label("count"))
            .group_by(ToolCall.tool_name)
            .order_by(func.count(ToolCall.id).desc())
            .limit(10)
            .all()
        )
        most_used_tools = [{"tool_name": name, "count": count} for name, count in most_used_tools]

        # Phân bố lỗi tool
        tool_errors = (
            db.query(ToolCall.tool_name, func.count(ToolCall.id).label("error_count"))
            .filter(ToolCall.status == "error")
            .group_by(ToolCall.tool_name)
            .all()
        )
        tool_error_distribution = {name: count for name, count in tool_errors}

        # Số lượng gọi tool hàng ngày trong 7 ngày gần nhất
        daily_tool_calls = []
        for i in range(7):
            day_start = now - timedelta(days=i + 1)
            day_end = now - timedelta(days=i)

            daily_count = (
                db.query(func.count(ToolCall.id))
                .filter(ToolCall.created_at >= day_start, ToolCall.created_at < day_end)
                .scalar()
                or 0
            )

            daily_tool_calls.append({"date": day_start.strftime("%Y-%m-%d"), "call_count": daily_count})

        return ToolCallStats(
            total_calls=total_calls,
            successful_calls=successful_calls,
            failed_calls=failed_calls,
            success_rate=success_rate,
            most_used_tools=most_used_tools,
            tool_error_distribution=tool_error_distribution,
            daily_tool_calls=list(reversed(daily_tool_calls)),
        )

    except Exception as e:
        logger.error(f"Error getting tool call stats: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get tool call stats: {str(e)}")


# =============================================================================
# Knowledge Base Statistics
# =============================================================================


@dashboard.get("/stats/knowledge", response_model=KnowledgeStats)
async def get_knowledge_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get knowledge base statistics (Admin only)"""
    try:
        from src.knowledge.manager import KnowledgeBaseManager
        import json
        import os

        # Lấy dữ liệu từ hệ thống quản lý knowledge base
        kb_manager = KnowledgeBaseManager(work_dir="/app/saves/knowledge_base_data")

        # Đọc file metadata toàn cục
        metadata_file = "/app/saves/knowledge_base_data/global_metadata.json"
        if os.path.exists(metadata_file):
            with open(metadata_file, encoding="utf-8") as f:
                global_metadata = json.load(f)

            databases = global_metadata.get("databases", {})
            total_databases = len(databases)

            # Thống kê các loại knowledge base khác nhau
            databases_by_type = {}
            files_by_type = {}
            total_files = 0
            total_nodes = 0
            total_storage_size = 0

            # Ánh xạ loại file sang tên thân thiện
            file_type_mapping = {
                "txt": "Text file",
                "pdf": "PDF document",
                "docx": "Word document",
                "doc": "Word document",
                "md": "Markdown",
                "html": "HTML page",
                "htm": "HTML page",
                "json": "JSON data",
                "csv": "CSV table",
                "xlsx": "Excel table",
                "xls": "Excel table",
                "pptx": "PowerPoint",
                "ppt": "PowerPoint",
                "png": "PNG image",
                "jpg": "JPEG image",
                "jpeg": "JPEG image",
                "gif": "GIF image",
                "svg": "SVG image",
                "mp4": "MP4 video",
                "mp3": "MP3 audio",
                "zip": "ZIP archive",
                "rar": "RAR archive",
                "7z": "7Z archive",
            }

            # Thống kê file: đổi sang dựa trên files_meta trong các implementation knowledge base, chính xác hơn
            # Lưu ý: Một số bản ghi có thể đến từ URL, lúc này không thể thống kê kích thước vật lý
            for kb_instance in kb_manager.kb_instances.values():
                files_meta = getattr(kb_instance, "files_meta", {}) or {}
                total_files += len(files_meta)

                for _fid, finfo in files_meta.items():
                    file_ext = (finfo.get("file_type") or "").lower()
                    # Ánh xạ tên hiển thị thống nhất
                    display_name = file_type_mapping.get(file_ext, file_ext.upper() + " file" if file_ext else "Other")
                    files_by_type[display_name] = files_by_type.get(display_name, 0) + 1

                    # Ước tính kích thước (nếu đường dẫn tồn tại và là file local)
                    path = finfo.get("path") or ""
                    try:
                        if path and os.path.exists(path) and os.path.isfile(path):
                            total_storage_size += os.path.getsize(path)
                    except Exception:
                        # Bỏ qua các đường dẫn không thể truy cập
                        pass

            # Thống kê phân bố loại knowledge base
            for kb_id, kb_info in databases.items():
                kb_type = kb_info.get("kb_type", "unknown")
                display_type = {
                    "lightrag": "LightRAG",
                    "chroma": "Chroma",
                    "faiss": "FAISS",
                    "milvus": "Milvus",
                    "qdrant": "Qdrant",
                    "elasticsearch": "Elasticsearch",
                    "unknown": "Unknown type",
                }.get(kb_type.lower(), kb_type)
                databases_by_type[display_type] = databases_by_type.get(display_type, 0) + 1

                # Thử lấy thống kê chi tiết hơn từ các hệ thống knowledge base
                try:
                    kb_instance = kb_manager.get_kb(kb_id)
                    if kb_instance and hasattr(kb_instance, "get_stats"):
                        stats = kb_instance.get_stats()
                        total_nodes += stats.get("node_count", 0)
                except Exception as e:
                    logger.warning(f"Failed to get stats for KB {kb_id}: {e}")
                    continue

        else:
            # Nếu không có file metadata, trả về dữ liệu rỗng
            total_databases = 0
            total_files = 0
            total_nodes = 0
            total_storage_size = 0
            databases_by_type = {}
            files_by_type = {}

        return KnowledgeStats(
            total_databases=total_databases,
            total_files=total_files,
            total_nodes=total_nodes,
            total_storage_size=total_storage_size,
            databases_by_type=databases_by_type,
            file_type_distribution=files_by_type,  # Giữ tương thích API, nhưng sử dụng dữ liệu mới
        )

    except Exception as e:
        logger.error(f"Error getting knowledge stats: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get knowledge stats: {str(e)}")


# =============================================================================
# Agent Analytics
# =============================================================================


@dashboard.get("/stats/agents", response_model=AgentAnalytics)
async def get_agent_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get AI agent analytics (Admin only)"""
    try:
        from src.storage.db.models import Conversation, MessageFeedback, Message, ToolCall

        # Lấy tất cả các agent
        agents = (
            db.query(Conversation.agent_id, func.count(Conversation.id).label("conversation_count"))
            .group_by(Conversation.agent_id)
            .all()
        )

        total_agents = len(agents)
        agent_conversation_counts = [{"agent_id": agent_id, "conversation_count": count} for agent_id, count in agents]

        # Thống kê mức độ hài lòng của agent
        agent_satisfaction = []
        for agent_id, _ in agents:
            total_feedbacks = (
                db.query(func.count(MessageFeedback.id))
                .join(Message, MessageFeedback.message_id == Message.id)
                .join(Conversation, Message.conversation_id == Conversation.id)
                .filter(Conversation.agent_id == agent_id)
                .scalar()
                or 0
            )

            positive_feedbacks = (
                db.query(func.count(MessageFeedback.id))
                .join(Message, MessageFeedback.message_id == Message.id)
                .join(Conversation, Message.conversation_id == Conversation.id)
                .filter(Conversation.agent_id == agent_id, MessageFeedback.rating == "like")
                .scalar()
                or 0
            )

            satisfaction_rate = round((positive_feedbacks / total_feedbacks * 100), 2) if total_feedbacks > 0 else 100

            agent_satisfaction.append(
                {"agent_id": agent_id, "satisfaction_rate": satisfaction_rate, "total_feedbacks": total_feedbacks}
            )

        # Thống kê sử dụng tool của agent
        agent_tool_usage = []
        for agent_id, _ in agents:
            tool_usage_count = (
                db.query(func.count(ToolCall.id))
                .join(Message, ToolCall.message_id == Message.id)
                .join(Conversation, Message.conversation_id == Conversation.id)
                .filter(Conversation.agent_id == agent_id)
                .scalar()
                or 0
            )

            agent_tool_usage.append({"agent_id": agent_id, "tool_usage_count": tool_usage_count})

        # Agent hoạt động tốt nhất (điểm tổng hợp)
        top_performing_agents = []
        for i, (agent_id, conv_count) in enumerate(agents):
            # Điểm tổng hợp = trọng số số lượng conversation + trọng số mức độ hài lòng
            satisfaction_data = next(
                (s for s in agent_satisfaction if s["agent_id"] == agent_id), {"satisfaction_rate": 0}
            )

            score = conv_count * 0.3 + satisfaction_data["satisfaction_rate"] * 0.7

            top_performing_agents.append(
                {
                    "agent_id": agent_id,
                    "score": round(score, 2),
                    "conversation_count": conv_count,
                    "satisfaction_rate": satisfaction_data["satisfaction_rate"],
                }
            )

        # Sắp xếp theo điểm, lấy top 5
        top_performing_agents.sort(key=lambda x: x["score"], reverse=True)
        top_performing_agents = top_performing_agents[:5]

        return AgentAnalytics(
            total_agents=total_agents,
            agent_conversation_counts=agent_conversation_counts,
            agent_satisfaction_rates=agent_satisfaction,
            agent_tool_usage=agent_tool_usage,
            top_performing_agents=top_performing_agents,
        )

    except Exception as e:
        logger.error(f"Error getting agent analytics: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get agent analytics: {str(e)}")


# =============================================================================
# Basic Statistics (Giữ nguyên interface cũ)
# =============================================================================


@dashboard.get("/stats")
async def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get dashboard statistics (Admin only)"""
    from src.storage.db.models import Conversation, Message, MessageFeedback

    try:
        # Basic counts
        total_conversations = db.query(func.count(Conversation.id)).scalar() or 0
        active_conversations = (
            db.query(func.count(Conversation.id)).filter(Conversation.status == "active").scalar() or 0
        )
        total_messages = db.query(func.count(Message.id)).scalar() or 0
        total_users = db.query(func.count(User.id)).filter(User.is_deleted == 0).scalar() or 0

        # Feedback statistics
        total_feedbacks = db.query(func.count(MessageFeedback.id)).scalar() or 0
        like_count = db.query(func.count(MessageFeedback.id)).filter(MessageFeedback.rating == "like").scalar() or 0

        # Calculate satisfaction rate
        satisfaction_rate = round((like_count / total_feedbacks * 100), 2) if total_feedbacks > 0 else 100

        return {
            "total_conversations": total_conversations,
            "active_conversations": active_conversations,
            "total_messages": total_messages,
            "total_users": total_users,
            "feedback_stats": {
                "total_feedbacks": total_feedbacks,
                "satisfaction_rate": satisfaction_rate,
            },
        }
    except Exception as e:
        logger.error(f"Error getting dashboard stats: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get dashboard stats: {str(e)}")


# =============================================================================
# Feedback Management
# =============================================================================


class FeedbackListItem(BaseModel):
    """Feedback list item"""

    id: int
    user_id: str
    username: str | None
    avatar: str | None
    rating: str
    reason: str | None
    created_at: str
    message_content: str
    conversation_title: str | None
    agent_id: str


@dashboard.get("/feedbacks", response_model=list[FeedbackListItem])
async def get_all_feedbacks(
    rating: str | None = None,
    agent_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get all feedback records (Admin only)"""
    from src.storage.db.models import MessageFeedback, Message, Conversation, User

    try:
        # Build query with joins including User table
        # Try both User.id and User.user_id as MessageFeedback.user_id might be stored as either
        query = (
            db.query(MessageFeedback, Message, Conversation, User)
            .join(Message, MessageFeedback.message_id == Message.id)
            .join(Conversation, Message.conversation_id == Conversation.id)
            .outerjoin(User, (MessageFeedback.user_id == User.id) | (MessageFeedback.user_id == User.user_id))
        )

        # Apply filters
        if rating and rating in ["like", "dislike"]:
            query = query.filter(MessageFeedback.rating == rating)
        if agent_id:
            query = query.filter(Conversation.agent_id == agent_id)

        # Order by creation time (most recent first)
        query = query.order_by(MessageFeedback.created_at.desc())

        results = query.all()

        # Debug logging (privacy-safe)
        logger.info(f"Found {len(results)} feedback records")
        # Removed sensitive user data from logs for privacy compliance

        return [
            {
                "id": feedback.id,
                "message_id": feedback.message_id,
                "user_id": feedback.user_id,
                "username": user.username if user else None,
                "avatar": user.avatar if user else None,
                "rating": feedback.rating,
                "reason": feedback.reason,
                "created_at": feedback.created_at.isoformat(),
                "message_content": message.content[:100] + ("..." if len(message.content) > 100 else ""),
                "conversation_title": conversation.title,
                "agent_id": conversation.agent_id,
            }
            for feedback, message, conversation, user in results
        ]
    except Exception as e:
        logger.error(f"Error getting feedbacks: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get feedbacks: {str(e)}")


# =============================================================================
# Time Series Statistics for Call Analytics
# =============================================================================


class TimeSeriesStats(BaseModel):
    """Thống kê dữ liệu time series"""

    data: list[dict]  # [{"date": "2024-01-01", "data": {"item1": 50, "item2": 30}, "total": 80}, ...]
    categories: list[str]  # Tên tất cả các category
    total_count: int
    average_count: float
    peak_count: int
    peak_date: str


@dashboard.get("/stats/calls/timeseries", response_model=TimeSeriesStats)
async def get_call_timeseries_stats(
    type: str = "models",  # models/agents/tokens/tools
    time_range: str = "14days",  # 14hours/14days/14weeks
    db: Session = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Get time series statistics for call analytics (Admin only)"""
    try:
        from src.storage.db.models import Conversation, Message, ToolCall

        # Tính toán khoảng thời gian (sử dụng giờ Bắc Kinh UTC+8)
        now = utc_now()
        local_now = shanghai_now()

        if time_range == "14hours":
            intervals = 14
            # Bao gồm giờ hiện tại: bắt đầu từ 13 giờ trước
            start_time = now - timedelta(hours=intervals - 1)
            group_format = func.strftime("%Y-%m-%d %H:00", func.datetime(Message.created_at, "+8 hours"))
            base_local_time = ensure_shanghai(start_time)
        elif time_range == "14weeks":
            intervals = 14
            # Bao gồm tuần hiện tại: bắt đầu từ 13 tuần trước, căn chỉnh về thứ Hai 00:00 của tuần đó
            local_start = local_now - timedelta(weeks=intervals - 1)
            local_start = local_start - timedelta(days=local_start.weekday())
            local_start = local_start.replace(hour=0, minute=0, second=0, microsecond=0)
            start_time = local_start.astimezone(UTC)
            group_format = func.strftime("%Y-%W", func.datetime(Message.created_at, "+8 hours"))
            base_local_time = local_start
        else:  # 14days (default)
            intervals = 14
            # Bao gồm ngày hiện tại: bắt đầu từ 13 ngày trước
            start_time = now - timedelta(days=intervals - 1)
            group_format = func.strftime("%Y-%m-%d", func.datetime(Message.created_at, "+8 hours"))
            base_local_time = ensure_shanghai(start_time)

        # Truy vấn dữ liệu theo loại
        if type == "models":
            # Thống kê gọi model (dựa trên số lượng message, nhóm theo model)
            # Trích xuất thông tin model từ extra_metadata của message
            query = (
                db.query(
                    group_format.label("date"),
                    func.count(Message.id).label("count"),
                    func.json_extract(Message.extra_metadata, "$.response_metadata.model_name").label("category"),
                )
                .filter(Message.role == "assistant", Message.created_at >= start_time)
                .filter(Message.extra_metadata.isnot(None))
                .group_by(group_format, func.json_extract(Message.extra_metadata, "$.response_metadata.model_name"))
                .order_by(group_format)
            )
        elif type == "agents":
            # Thống kê gọi agent (dựa trên thời gian cập nhật conversation, nhóm theo agent)
            # Tạo time formatter riêng cho conversation
            if time_range == "14hours":
                conv_group_format = func.strftime("%Y-%m-%d %H:00", func.datetime(Conversation.updated_at, "+8 hours"))
            elif time_range == "14weeks":
                conv_group_format = func.strftime("%Y-%W", func.datetime(Conversation.updated_at, "+8 hours"))
            else:  # 14days
                conv_group_format = func.strftime("%Y-%m-%d", func.datetime(Conversation.updated_at, "+8 hours"))

            query = (
                db.query(
                    conv_group_format.label("date"),
                    func.count(Conversation.id).label("count"),
                    Conversation.agent_id.label("category"),
                )
                .filter(Conversation.updated_at.isnot(None))
                .filter(Conversation.updated_at >= start_time)
                .group_by(conv_group_format, Conversation.agent_id)
                .order_by(conv_group_format)
            )
        elif type == "tokens":
            # Thống kê tiêu thụ Token (phân biệt input/output tokens)
            # Truy vấn input tokens trước
            from sqlalchemy import literal

            input_query = (
                db.query(
                    group_format.label("date"),
                    func.sum(
                        func.coalesce(func.json_extract(Message.extra_metadata, "$.usage_metadata.input_tokens"), 0)
                    ).label("count"),
                    literal("input_tokens").label("category"),
                )
                .filter(
                    Message.created_at >= start_time,
                    Message.extra_metadata.isnot(None),
                    func.json_extract(Message.extra_metadata, "$.usage_metadata").isnot(None),
                )
                .group_by(group_format)
                .order_by(group_format)
            )

            # Truy vấn output tokens
            output_query = (
                db.query(
                    group_format.label("date"),
                    func.sum(
                        func.coalesce(func.json_extract(Message.extra_metadata, "$.usage_metadata.output_tokens"), 0)
                    ).label("count"),
                    literal("output_tokens").label("category"),
                )
                .filter(
                    Message.created_at >= start_time,
                    Message.extra_metadata.isnot(None),
                    func.json_extract(Message.extra_metadata, "$.usage_metadata").isnot(None),
                )
                .group_by(group_format)
                .order_by(group_format)
            )

            # Gộp kết quả hai truy vấn
            input_results = input_query.all()
            output_results = output_query.all()
            results = input_results + output_results
        elif type == "tools":
            # Thống kê gọi tool (nhóm theo tên tool)
            # Tạo time formatter riêng cho tool call
            if time_range == "14hours":
                tool_group_format = func.strftime("%Y-%m-%d %H:00", func.datetime(ToolCall.created_at, "+8 hours"))
            elif time_range == "14weeks":
                tool_group_format = func.strftime("%Y-%W", func.datetime(ToolCall.created_at, "+8 hours"))
            else:  # 14days
                tool_group_format = func.strftime("%Y-%m-%d", func.datetime(ToolCall.created_at, "+8 hours"))

            query = (
                db.query(
                    tool_group_format.label("date"),
                    func.count(ToolCall.id).label("count"),
                    ToolCall.tool_name.label("category"),
                )
                .filter(ToolCall.created_at >= start_time)
                .group_by(tool_group_format, ToolCall.tool_name)
                .order_by(tool_group_format)
            )
        else:
            raise HTTPException(status_code=422, detail=f"Invalid type: {type}")

        if type != "tokens":
            results = query.all()

        # Xử lý định dạng dữ liệu stacked
        # Trước tiên thu thập tất cả các category
        categories = set()
        for result in results:
            if hasattr(result, "category") and result.category:
                categories.add(result.category)

        # Nếu không có dữ liệu category, cung cấp category mặc định
        if not categories:
            if type == "models":
                categories.add("unknown_model")
            elif type == "agents":
                categories.add("unknown_agent")
            elif type == "tokens":
                categories.update(["input_tokens", "output_tokens"])
            elif type == "tools":
                categories.add("unknown_tool")

        categories = sorted(list(categories))

        # Tổ chức lại dữ liệu: nhóm dữ liệu mỗi category theo điểm thời gian
        time_data = {}

        def normalize_week_key(raw_key: str) -> str:
            base_date = datetime.strptime(f"{raw_key}-1", "%Y-%W-%w")
            iso_year, iso_week, _ = base_date.isocalendar()
            return f"{iso_year}-{iso_week:02d}"

        for result in results:
            date_key = result.date
            if time_range == "14weeks":
                date_key = normalize_week_key(date_key)
            category = getattr(result, "category", "unknown")
            count = result.count

            if date_key not in time_data:
                time_data[date_key] = {}

            time_data[date_key][category] = count

        # Điền các điểm thời gian thiếu (sử dụng giờ Bắc Kinh)
        data = []
        # Bắt đầu từ điểm bắt đầu (giờ Bắc Kinh)
        current_time = base_local_time

        if time_range == "14hours":
            delta = timedelta(hours=1)
        elif time_range == "14weeks":
            delta = timedelta(weeks=1)
        else:
            delta = timedelta(days=1)

        for i in range(intervals):
            if time_range == "14hours":
                date_key = current_time.strftime("%Y-%m-%d %H:00")
            elif time_range == "14weeks":
                iso_year, iso_week, _ = current_time.isocalendar()
                date_key = f"{iso_year}-{iso_week:02d}"
            else:
                date_key = current_time.strftime("%Y-%m-%d")

            # Lấy dữ liệu tại điểm thời gian này
            day_data = time_data.get(date_key, {})
            day_total = sum(day_data.values())

            # Đảm bảo tất cả category đều có giá trị (thiếu thì điền 0)
            for category in categories:
                if category not in day_data:
                    day_data[category] = 0

            data.append({"date": date_key, "data": day_data, "total": day_total})
            current_time += delta

        # Tính toán các chỉ số thống kê
        if type == "tools":
            # Đối với tool call, hiển thị tổng số của tất cả thời gian (giữ nhất quán với ToolStatsComponent)
            from src.storage.db.models import ToolCall

            total_count = db.query(func.count(ToolCall.id)).scalar() or 0
        else:
            # Các loại khác sử dụng tổng của dữ liệu time series
            total_count = sum(item["total"] for item in data)

        average_count = round(total_count / intervals, 2) if intervals > 0 else 0
        peak_data = max(data, key=lambda x: x["total"]) if data else {"total": 0, "date": ""}

        return TimeSeriesStats(
            data=data,
            categories=categories,
            total_count=total_count,
            average_count=average_count,
            peak_count=peak_data["total"],
            peak_date=peak_data["date"],
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting call timeseries stats: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Failed to get call timeseries stats: {str(e)}")
