import re

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.orm import Session
from src.storage.db.manager import db_manager
from src.storage.db.models import User
from server.utils.auth_utils import AuthUtils

# Định nghĩa OAuth2 password bearer, chỉ định token URL
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)
# Danh sách đường dẫn public, không cần đăng nhập để truy cập
PUBLIC_PATHS = [
    r"^/api/auth/token$",  # Đăng nhập
    r"^/api/auth/check-first-run$",  # Kiểm tra lần chạy đầu tiên
    r"^/api/auth/initialize$",  # Khởi tạo hệ thống
    r"^/api$",  # Health Check
    r"^/api/system/health$",  # Health Check
    r"^/api/system/info$",  # Lấy cấu hình thông tin hệ thống
    r"^/api/chat/public/agent/.*$",  # Public chat endpoint với API key
]
# Lấy database session
def get_db():
    db = db_manager.get_session()
    try:
        yield db
    finally:
        db.close()


# Lấy user hiện tại
async def get_current_user(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credential không hợp lệ",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # Cho phép truy cập đường dẫn public không cần token
    if token is None:
        return None

    try:
        # Xác thực token
        payload = AuthUtils.verify_access_token(token)
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        
        # Kiểm tra xem có phải agent token không
        token_type = payload.get("type")
        if token_type == "agent_token":
            # Agent token không cần tìm user trong database
            # Tạo một mock user object để tương thích với code hiện tại
            # Agent token có sub dạng "agent_{agent_id}"
            agent_id = user_id.replace("agent_", "") if user_id.startswith("agent_") else user_id
            # Tạo một User object giả với role "agent" để bypass các kiểm tra
            # Lưu ý: Đây là workaround, trong tương lai có thể cần refactor
            mock_user = User(
                id=-1,  # ID đặc biệt cho agent token
                username=f"agent_{agent_id}",
                user_id=f"agent_{agent_id}",
                password_hash="",  # Không cần password cho agent token
                role="agent",  # Role đặc biệt
                is_deleted=0
            )
            return mock_user
        
    except JWTError:
        raise credentials_exception
    except ValueError as e:
        # Bắt ValueError có thể được ném bởi AuthUtils.verify_access_token
        # Ví dụ token hết hạn hoặc không hợp lệ
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),  # Truyền thông báo lỗi trực tiếp cho client
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Tìm user trong database (cho user token thông thường)
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception

    return user


# Lấy user đã đăng nhập (ném 401 nếu chưa đăng nhập)
async def get_required_user(user: User | None = Depends(get_current_user)):
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập trước khi truy cập",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user

# Lấy user admin
async def get_admin_user(current_user: User = Depends(get_required_user)):
    if current_user.role not in ["admin", "superadmin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cần quyền admin",
        )
    return current_user

# Lấy user superadmin
async def get_superadmin_user(current_user: User = Depends(get_required_user)):
    if current_user.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cần quyền superadmin",
        )
    return current_user


# Kiểm tra đường dẫn có phải public path không
def is_public_path(path: str) -> bool:
    path = path.rstrip("/")  # Xóa dấu gạch chéo ở cuối để dễ match
    for pattern in PUBLIC_PATHS:
        if re.match(pattern, path):
            return True
    return False
