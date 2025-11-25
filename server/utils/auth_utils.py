import hashlib
import os
from datetime import timedelta
from typing import Any

import jwt

from src.utils.datetime_utils import utc_now

# Cấu hình JWT
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "yuxi_know_secure_key")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION = 7 * 24 * 60 * 60  # Hết hạn sau 7 ngày


class AuthUtils:
    """Lớp tiện ích xác thực"""

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash mật khẩu bằng SHA-256"""
        # Tạo salt
        salt = os.urandom(32).hex()
        # Hash mật khẩu
        hashed = hashlib.sha256((password + salt).encode()).hexdigest()
        # Định dạng trả về: "hash:salt"
        return f"{hashed}:{salt}"

    @staticmethod
    def verify_password(stored_password: str, provided_password: str) -> bool:
        """Xác thực mật khẩu"""
        # Tách hash và salt
        if ":" not in stored_password:
            return False

        hashed, salt = stored_password.split(":")

        # Hash mật khẩu được cung cấp với cùng salt
        check_hash = hashlib.sha256((provided_password + salt).encode()).hexdigest()

        # So sánh hash
        return hashed == check_hash

    @staticmethod
    def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
        """Tạo JWT access token"""
        to_encode = data.copy()

        # Thiết lập thời gian hết hạn
        if expires_delta:
            expire = utc_now() + expires_delta
        else:
            expire = utc_now() + timedelta(seconds=JWT_EXPIRATION)

        to_encode.update({"exp": expire})

        # Encode JWT
        encoded_jwt = jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
        return encoded_jwt

    @staticmethod
    def decode_token(token: str) -> dict[str, Any] | None:
        """Decode và xác thực JWT token"""
        try:
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
            return payload
        except jwt.PyJWTError:
            return None

    @staticmethod
    def verify_access_token(token: str) -> dict[str, Any]:
        """Xác thực access token, ném exception nếu không hợp lệ"""
        try:
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
            return payload
        except jwt.ExpiredSignatureError:
            raise ValueError("Token đã hết hạn")
        except jwt.InvalidTokenError:
            raise ValueError("Token không hợp lệ")

    @staticmethod
    def create_agent_token(agent_id: str, expires_days: int = 365) -> str:
        """Tạo token cho agent cụ thể
        
        Args:
            agent_id: ID của agent (VD: InsuranceAdvisorAgent)
            expires_days: Số ngày token có hiệu lực (mặc định 365 ngày)
            
        Returns:
            JWT token string
        """
        data = {
            "sub": f"agent_{agent_id}",
            "type": "agent_token",
            "allowed_agents": [agent_id],
        }
        expires_delta = timedelta(days=expires_days)
        return AuthUtils.create_access_token(data, expires_delta)

    @staticmethod
    def verify_agent_access(token: str, agent_id: str) -> bool:
        """Kiểm tra token có quyền truy cập agent không
        
        Args:
            token: JWT token
            agent_id: ID của agent cần truy cập
            
        Returns:
            True nếu có quyền, False nếu không
        """
        try:
            payload = AuthUtils.verify_access_token(token)
            
            # Nếu là user token (không phải agent token), cho phép truy cập tất cả
            if payload.get("type") != "agent_token":
                return True
            
            # Nếu là agent token, kiểm tra allowed_agents
            allowed_agents = payload.get("allowed_agents", [])
            return agent_id in allowed_agents
        except ValueError:
            return False
