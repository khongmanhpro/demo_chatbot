"""
API Router để quản lý API keys
"""
import os
from fastapi import APIRouter, Depends, HTTPException
from server.utils.auth_middleware import get_admin_user
from server.utils.auth_utils import AuthUtils
from src.storage.db.models import User

router = APIRouter(prefix="/api/keys", tags=["API Keys"])


@router.get("/agent/{agent_id}")
async def get_agent_api_key(
    agent_id: str,
    current_user: User = Depends(get_admin_user)
):
    """
    Lấy API key của agent từ .env
    Chỉ admin mới có quyền xem
    """
    # Tạo env variable name
    env_var_name = f"AGENT_API_KEY_{agent_id.upper().replace('-', '_')}"
    
    # Lấy từ environment
    api_key = os.getenv(env_var_name)
    
    if not api_key:
        raise HTTPException(
            status_code=404,
            detail=f"API key cho agent '{agent_id}' không tồn tại. Chạy script generate_api_keys.py để tạo."
        )
    
    return {
        "agent_id": agent_id,
        "api_key": api_key,
        "env_variable": env_var_name,
        "usage": f"Authorization: Bearer {api_key}"
    }


@router.post("/agent/{agent_id}/regenerate")
async def regenerate_agent_api_key(
    agent_id: str,
    expires_days: int = 365,
    current_user: User = Depends(get_admin_user)
):
    """
    Tạo lại API key cho agent
    Chỉ admin mới có quyền
    """
    # Tạo token mới
    new_token = AuthUtils.create_agent_token(agent_id, expires_days=expires_days)
    
    return {
        "agent_id": agent_id,
        "new_api_key": new_token,
        "expires_days": expires_days,
        "note": "Cập nhật key này vào .env và restart server"
    }
