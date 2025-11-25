"""
Công cụ tạo user ID
Cung cấp chức năng xác thực username và tự động tạo user_id
"""

import re

from pypinyin import lazy_pinyin, Style


def to_pinyin(text: str) -> str:
    """
    Chuyển đổi tiếng Trung sang pinyin
    Sử dụng thư viện pypinyin để chuyển đổi
    """
    # Sử dụng pypinyin để chuyển đổi
    pinyin_list = lazy_pinyin(text, style=Style.NORMAL)
    return "".join(pinyin_list)


def validate_username(username: str) -> tuple[bool, str]:
    """
    Xác thực định dạng username

    Args:
        username: Username

    Returns:
        Tuple[bool, str]: (Có hợp lệ không, Thông báo lỗi)
    """
    if not username:
        return False, "Username không được để trống"

    if len(username) < 2:
        return False, "Độ dài username không được ít hơn 2 ký tự"

    if len(username) > 20:
        return False, "Độ dài username không được vượt quá 20 ký tự"

    # Kiểm tra xem có chứa ký tự không được phép không
    # Cho phép tiếng Trung, tiếng Anh, số, dấu gạch dưới
    if not re.match(r"^[\u4e00-\u9fa5a-zA-Z0-9_]+$", username):
        return False, "Username chỉ được chứa tiếng Trung, tiếng Anh, số và dấu gạch dưới"

    return True, ""


def generate_user_id(username: str) -> str:
    """
    Tạo user_id dựa trên username

    Args:
        username: Username

    Returns:
        str: user_id được tạo
    """
    # 1. Làm sạch cơ bản
    username = username.strip()

    # 2. Chuyển đổi sang pinyin (nếu chứa tiếng Trung)
    user_id = to_pinyin(username)

    # 3. Xử lý ký tự đặc biệt, chỉ giữ lại chữ cái, số và dấu gạch dưới
    user_id = re.sub(r"[^a-zA-Z0-9_]", "", user_id)

    # 4. Đảm bảo không bắt đầu bằng số
    if user_id and user_id[0].isdigit():
        user_id = "u" + user_id

    # 5. Nếu rỗng hoặc quá ngắn, sử dụng prefix mặc định
    if len(user_id) < 2:
        user_id = "user" + str(hash(username) % 10000).zfill(4)

    # 6. Giới hạn độ dài
    if len(user_id) > 20:
        user_id = user_id[:20]

    return user_id.lower()


def generate_unique_user_id(username: str, existing_user_ids: list[str]) -> str:
    """
    Tạo user_id duy nhất, nếu trùng thì thêm hậu tố số

    Args:
        username: Username
        existing_user_ids: Danh sách user_id đã tồn tại

    Returns:
        str: user_id duy nhất
    """
    base_user_id = generate_user_id(username)

    # Nếu không trùng, trả về trực tiếp
    if base_user_id not in existing_user_ids:
        return base_user_id

    # Nếu trùng, thêm hậu tố số
    counter = 1
    while True:
        candidate = f"{base_user_id}{counter}"
        if candidate not in existing_user_ids:
            return candidate
        counter += 1

        # Ngăn chặn vòng lặp vô hạn
        if counter > 9999:
            # Sử dụng timestamp làm hậu tố
            import time

            candidate = f"{base_user_id}{int(time.time()) % 10000}"
            return candidate


def is_valid_phone_number(phone: str) -> bool:
    """
    Xác thực định dạng số điện thoại (hỗ trợ số điện thoại Trung Quốc đại lục)

    Args:
        phone: Chuỗi số điện thoại

    Returns:
        bool: Có phải số điện thoại hợp lệ không
    """
    if not phone:
        return False

    # Xóa khoảng trắng và ký tự đặc biệt
    phone = re.sub(r"[\s\-\(\)]", "", phone)

    # Định dạng số điện thoại Trung Quốc đại lục: Bắt đầu bằng 1, chữ số thứ hai là 3-9, tổng cộng 11 chữ số
    pattern = r"^1[3-9]\d{9}$"

    return bool(re.match(pattern, phone))


def normalize_phone_number(phone: str) -> str:
    """
    Chuẩn hóa định dạng số điện thoại

    Args:
        phone: Số điện thoại gốc

    Returns:
        str: Số điện thoại đã được chuẩn hóa
    """
    if not phone:
        return ""

    # Xóa tất cả ký tự không phải số
    phone = re.sub(r"\D", "", phone)

    # Nếu là số điện thoại Trung Quốc đại lục, đảm bảo định dạng đúng
    if len(phone) == 11 and phone.startswith("1"):
        return phone

    return phone
