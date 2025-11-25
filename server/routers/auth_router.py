import re

from fastapi import APIRouter, Depends, HTTPException, Request, status, UploadFile, File
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.storage.db.manager import db_manager
from src.storage.db.models import User
from server.utils.auth_middleware import get_admin_user, get_current_user, get_db, get_required_user
from server.utils.auth_utils import AuthUtils
from server.utils.user_utils import generate_unique_user_id, validate_username, is_valid_phone_number
from server.utils.common_utils import log_operation
from src.storage.minio import upload_image_to_minio
from src.utils.datetime_utils import utc_now

# Tạo router
auth = APIRouter(prefix="/auth", tags=["authentication"])


# Model request và response
class Token(BaseModel):
    access_token: str
    token_type: str
    user_id: int
    username: str
    user_id_login: str  # user_id dùng để đăng nhập
    phone_number: str | None = None
    avatar: str | None = None
    role: str


class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "user"
    phone_number: str | None = None


class UserUpdate(BaseModel):
    username: str | None = None
    password: str | None = None
    role: str | None = None
    phone_number: str | None = None
    avatar: str | None = None


class UserProfileUpdate(BaseModel):
    username: str | None = None
    phone_number: str | None = None


class UserResponse(BaseModel):
    id: int
    username: str
    user_id: str
    phone_number: str | None = None
    avatar: str | None = None
    role: str
    created_at: str
    last_login: str | None = None


class InitializeAdmin(BaseModel):
    user_id: str  # Nhập trực tiếp user ID
    password: str
    phone_number: str | None = None


class UsernameValidation(BaseModel):
    username: str


class UserIdGeneration(BaseModel):
    username: str
    user_id: str
    is_available: bool


# =============================================================================
# === Hàm tiện ích ===
# =============================================================================


# Route: Đăng nhập để lấy token
# =============================================================================
# === Nhóm xác thực ===
# =============================================================================


@auth.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # Tìm user - hỗ trợ đăng nhập bằng user_id và phone_number
    login_identifier = form_data.username  # Trường username trong form OAuth2 dùng làm định danh đăng nhập

    # Thử tìm qua user_id
    user = db.query(User).filter(User.user_id == login_identifier).first()

    # Nếu không tìm thấy qua user_id, thử tìm qua phone_number
    if not user:
        user = db.query(User).filter(User.phone_number == login_identifier).first()

    # Nếu user không tồn tại, để tránh tấn công liệt kê username, trả về thông báo lỗi chung
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Định danh đăng nhập hoặc mật khẩu sai",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Kiểm tra user đã bị xóa chưa
    if user.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị hủy",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Kiểm tra user có đang bị khóa đăng nhập không
    if user.is_login_locked():
        remaining_time = user.get_remaining_lock_time()
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Đăng nhập bị khóa, vui lòng đợi {remaining_time} giây rồi thử lại",
            headers={"WWW-Authenticate": "Bearer", "X-Lock-Remaining": str(remaining_time)},
        )

    # Xác thực mật khẩu
    if not AuthUtils.verify_password(user.password_hash, form_data.password):
        # Mật khẩu sai, tăng số lần thất bại
        user.increment_failed_login()
        db.commit()

        # Ghi log thao tác thất bại
        log_operation(db, user.id if user else None, "Đăng nhập thất bại", f"Mật khẩu sai, số lần thất bại: {user.login_failed_count}")

        # Kiểm tra xem có cần khóa không
        if user.is_login_locked():
            remaining_time = user.get_remaining_lock_time()
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Do nhiều lần đăng nhập thất bại, tài khoản đã bị khóa {remaining_time} giây",
                headers={"WWW-Authenticate": "Bearer", "X-Lock-Remaining": str(remaining_time)},
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Tên người dùng hoặc mật khẩu sai",
                headers={"WWW-Authenticate": "Bearer"},
            )

    # Đăng nhập thành công, reset bộ đếm thất bại
    user.reset_failed_login()
    user.last_login = utc_now()
    db.commit()

    # Tạo access token
    token_data = {"sub": str(user.id)}
    access_token = AuthUtils.create_access_token(token_data)

    # Ghi log thao tác đăng nhập
    log_operation(db, user.id, "Đăng nhập")

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "username": user.username,
        "user_id_login": user.user_id,
        "phone_number": user.phone_number,
        "avatar": user.avatar,
        "role": user.role,
    }


# Route: Kiểm tra xem có cần khởi tạo admin không
@auth.get("/check-first-run")
async def check_first_run():
    is_first_run = db_manager.check_first_run()
    return {"first_run": is_first_run}


# Route: Khởi tạo tài khoản admin
@auth.post("/initialize", response_model=Token)
async def initialize_admin(admin_data: InitializeAdmin, db: Session = Depends(get_db)):
    # Kiểm tra xem có phải lần chạy đầu tiên không
    if not db_manager.check_first_run():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hệ thống đã được khởi tạo, không thể tạo lại admin ban đầu",
        )

    # Tạo tài khoản admin
    hashed_password = AuthUtils.hash_password(admin_data.password)

    # Xác thực định dạng user ID (chỉ hỗ trợ chữ cái, số và dấu gạch dưới)
    if not re.match(r"^[a-zA-Z0-9_]+$", admin_data.user_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID chỉ được chứa chữ cái, số và dấu gạch dưới",
        )

    if len(admin_data.user_id) < 3 or len(admin_data.user_id) > 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Độ dài user ID phải từ 3-20 ký tự",
        )

    # Xác thực định dạng số điện thoại (nếu có cung cấp)
    if admin_data.phone_number and not is_valid_phone_number(admin_data.phone_number):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Định dạng số điện thoại không đúng")

    # Do là lần khởi tạo đầu tiên, sử dụng trực tiếp user_id đã nhập
    user_id = admin_data.user_id

    new_admin = User(
        username=admin_data.user_id,  # username và user_id đặt cùng giá trị
        user_id=user_id,
        phone_number=admin_data.phone_number,
        avatar=None,  # Avatar để trống khi khởi tạo
        password_hash=hashed_password,
        role="superadmin",
        last_login=utc_now(),
    )

    db.add(new_admin)
    db.commit()
    db.refresh(new_admin)

    # Tạo access token
    token_data = {"sub": str(new_admin.id)}
    access_token = AuthUtils.create_access_token(token_data)

    # Ghi log thao tác
    log_operation(db, new_admin.id, "Khởi tạo hệ thống", "Tạo tài khoản super admin")

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": new_admin.id,
        "username": new_admin.username,
        "user_id_login": new_admin.user_id,
        "phone_number": new_admin.phone_number,
        "avatar": new_admin.avatar,
        "role": new_admin.role,
    }


# Route: Lấy thông tin user hiện tại
# =============================================================================
# === Nhóm thông tin user ===
# =============================================================================


@auth.get("/me", response_model=UserResponse)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user.to_dict()


# Route: Cập nhật hồ sơ cá nhân
@auth.put("/profile", response_model=UserResponse)
async def update_profile(
    profile_data: UserProfileUpdate,
    request: Request,
    current_user: User = Depends(get_required_user),
    db: Session = Depends(get_db),
):
    """Cập nhật hồ sơ cá nhân của user hiện tại"""
    update_details = []

    # Cập nhật username (chỉ cho phép sửa tên hiển thị, không sửa user_id)
    if profile_data.username is not None:
        # Xác thực định dạng username
        is_valid, error_msg = validate_username(profile_data.username)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg,
            )

        # Kiểm tra username đã được user khác sử dụng chưa
        existing_user = (
            db.query(User).filter(User.username == profile_data.username, User.id != current_user.id).first()
        )
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username đã tồn tại",
            )

        current_user.username = profile_data.username
        update_details.append(f"Username: {profile_data.username}")

    # Cập nhật số điện thoại
    if profile_data.phone_number is not None:
        # Nếu số điện thoại không rỗng, xác thực định dạng
        if profile_data.phone_number and not is_valid_phone_number(profile_data.phone_number):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Định dạng số điện thoại không đúng")

        # Kiểm tra số điện thoại đã được user khác sử dụng chưa
        if profile_data.phone_number:
            existing_phone = (
                db.query(User)
                .filter(User.phone_number == profile_data.phone_number, User.id != current_user.id)
                .first()
            )
            if existing_phone:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Số điện thoại đã được user khác sử dụng")

        current_user.phone_number = profile_data.phone_number
        update_details.append(f"Số điện thoại: {profile_data.phone_number or 'Đã xóa'}")

    db.commit()

    # Ghi log thao tác
    if update_details:
        log_operation(db, current_user.id, "Cập nhật hồ sơ", f"Cập nhật hồ sơ: {', '.join(update_details)}", request)

    return current_user.to_dict()


# Route: Tạo user mới (quyền admin)
# =============================================================================
# === Nhóm quản lý user ===
# =============================================================================


@auth.post("/users", response_model=UserResponse)
async def create_user(
    user_data: UserCreate, request: Request, current_user: User = Depends(get_admin_user), db: Session = Depends(get_db)
):
    # Xác thực username
    is_valid, error_msg = validate_username(user_data.username)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg,
        )

    # Kiểm tra username đã tồn tại chưa
    existing_user = db.query(User).filter(User.username == user_data.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username đã tồn tại",
        )

    # Kiểm tra số điện thoại đã tồn tại chưa (nếu có cung cấp)
    if user_data.phone_number:
        existing_phone = db.query(User).filter(User.phone_number == user_data.phone_number).first()
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Số điện thoại đã tồn tại",
            )

    # Tạo user_id duy nhất
    existing_user_ids = [user.user_id for user in db.query(User.user_id).all()]
    user_id = generate_unique_user_id(user_data.username, existing_user_ids)

    # Tạo user mới
    hashed_password = AuthUtils.hash_password(user_data.password)

    # Kiểm tra quyền role
    # Super admin có thể tạo bất kỳ loại user nào
    if user_data.role == "superadmin" and current_user.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ super admin mới có thể tạo tài khoản super admin",
        )

    # Admin chỉ có thể tạo user thường
    if current_user.role == "admin" and user_data.role != "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin chỉ có thể tạo tài khoản user thường",
        )

    new_user = User(
        username=user_data.username,
        user_id=user_id,
        phone_number=user_data.phone_number,
        password_hash=hashed_password,
        role=user_data.role,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Ghi log thao tác
    log_operation(db, current_user.id, "Tạo user", f"Tạo user: {user_data.username}, role: {user_data.role}", request)

    return new_user.to_dict()


# Route: Lấy tất cả user (quyền admin)
@auth.get("/users", response_model=list[UserResponse])
async def read_users(
    skip: int = 0, limit: int = 100, current_user: User = Depends(get_admin_user), db: Session = Depends(get_db)
):
    users = db.query(User).filter(User.is_deleted == 0).offset(skip).limit(limit).all()
    return [user.to_dict() for user in users]


# Route: Lấy thông tin user cụ thể (quyền admin)
@auth.get("/users/{user_id}", response_model=UserResponse)
async def read_user(user_id: int, current_user: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id, User.is_deleted == 0).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User không tồn tại",
        )
    return user.to_dict()


# Route: Cập nhật thông tin user (quyền admin)
@auth.put("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    request: Request,
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id, User.is_deleted == 0).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User không tồn tại",
        )

    # Kiểm tra quyền
    if user.role == "superadmin" and current_user.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ super admin mới có thể sửa tài khoản super admin",
        )

    # Tài khoản super admin không thể bị hạ cấp (chỉ có thể được sửa bởi super admin khác)
    if user.role == "superadmin" and user_data.role and user_data.role != "superadmin" and current_user.id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Không thể hạ cấp tài khoản super admin",
        )

    # Cập nhật thông tin
    update_details = []

    if user_data.username is not None:
        # Kiểm tra username đã được user khác sử dụng chưa
        existing_user = db.query(User).filter(User.username == user_data.username, User.id != user_id).first()
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username đã tồn tại",
            )
        user.username = user_data.username
        update_details.append(f"Username: {user_data.username}")

    if user_data.password is not None:
        user.password_hash = AuthUtils.hash_password(user_data.password)
        update_details.append("Mật khẩu đã được cập nhật")

    if user_data.role is not None:
        user.role = user_data.role
        update_details.append(f"Role: {user_data.role}")

    db.commit()

    # Ghi log thao tác
    log_operation(db, current_user.id, "Cập nhật user", f"Cập nhật user ID {user_id}: {', '.join(update_details)}", request)

    return user.to_dict()


# Route: Xóa user (quyền admin)
@auth.delete("/users/{user_id}", response_model=dict)
async def delete_user(
    user_id: int, request: Request, current_user: User = Depends(get_admin_user), db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id, User.is_deleted == 0).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User không tồn tại",
        )

    # Kiểm tra quyền
    if user.role == "superadmin":
        # Chỉ super admin mới có thể xóa super admin
        if current_user.role != "superadmin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Chỉ super admin mới có thể xóa tài khoản super admin",
            )

        # Kiểm tra xem có phải super admin cuối cùng không
        superadmin_count = db.query(User).filter(User.role == "superadmin", User.is_deleted == 0).count()
        if superadmin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Không thể xóa tài khoản super admin cuối cùng",
            )

    # Không thể xóa tài khoản của chính mình
    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể xóa tài khoản của chính mình",
        )

    # Kiểm tra xem đã bị xóa chưa
    if user.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User này đã bị xóa",
        )

    deletion_detail = f"Xóa user: {user.username}, ID: {user.id}, role: {user.role}"

    # Xóa mềm: Đánh dấu trạng thái xóa và ẩn danh
    import hashlib

    # Tạo hash 4 ký tự (dựa trên user_id để đảm bảo tính duy nhất)
    hash_suffix = hashlib.md5(user.user_id.encode()).hexdigest()[:4]

    user.is_deleted = 1
    user.deleted_at = utc_now()
    user.username = f"User đã hủy-{hash_suffix}"
    user.phone_number = None  # Xóa số điện thoại, giải phóng số điện thoại cho user khác sử dụng
    user.password_hash = "DELETED"  # Cấm đăng nhập
    user.avatar = None  # Xóa avatar

    db.commit()

    # Ghi log thao tác
    log_operation(db, current_user.id, "Xóa user", deletion_detail, request)

    return {"success": True, "message": "User đã được xóa"}


# Route: Xác thực username và tạo user_id
@auth.post("/validate-username", response_model=UserIdGeneration)
async def validate_username_and_generate_user_id(
    validation_data: UsernameValidation, current_user: User = Depends(get_admin_user), db: Session = Depends(get_db)
):
    """Xác thực định dạng username và tạo user_id khả dụng"""
    # Xác thực định dạng username
    is_valid, error_msg = validate_username(validation_data.username)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg,
        )

    # Kiểm tra username đã tồn tại chưa
    existing_user = db.query(User).filter(User.username == validation_data.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username đã tồn tại",
        )

    # Tạo user_id duy nhất
    existing_user_ids = [user.user_id for user in db.query(User.user_id).all()]
    user_id = generate_unique_user_id(validation_data.username, existing_user_ids)

    return UserIdGeneration(username=validation_data.username, user_id=user_id, is_available=True)


# Route: Kiểm tra user_id có khả dụng không
@auth.get("/check-user-id/{user_id}")
async def check_user_id_availability(
    user_id: str, current_user: User = Depends(get_admin_user), db: Session = Depends(get_db)
):
    """Kiểm tra user_id có khả dụng không"""
    existing_user = db.query(User).filter(User.user_id == user_id).first()
    return {"user_id": user_id, "is_available": existing_user is None}


# Route: Tải lên avatar user
@auth.post("/upload-avatar")
async def upload_user_avatar(
    file: UploadFile = File(...), current_user: User = Depends(get_required_user), db: Session = Depends(get_db)
):
    """Tải lên avatar user"""
    # Kiểm tra loại file
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Chỉ có thể tải lên file hình ảnh")

    # Kiểm tra kích thước file (giới hạn 5MB)
    file_size = 0
    file_content = await file.read()
    file_size = len(file_content)

    if file_size > 5 * 1024 * 1024:  # 5MB
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Kích thước file không được vượt quá 5MB")

    try:
        # Lấy phần mở rộng file
        file_extension = file.filename.split(".")[-1].lower() if file.filename and "." in file.filename else "jpg"

        # Tải lên MinIO
        avatar_url = upload_image_to_minio("avatar", file_content, file_extension)

        # Cập nhật avatar user
        current_user.avatar = avatar_url
        db.commit()

        # Ghi log thao tác
        log_operation(db, current_user.id, "Tải lên avatar", f"Cập nhật avatar: {avatar_url}")

        return {"success": True, "avatar_url": avatar_url, "message": "Tải lên avatar thành công"}

    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Tải lên avatar thất bại: {str(e)}")
