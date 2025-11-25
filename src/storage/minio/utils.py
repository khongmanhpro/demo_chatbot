"""
MinIO storage utility functions
Các hàm tiện ích hỗ trợ thao tác storage đơn giản hóa
"""

import os


def get_file_size(file_path: str) -> int:
    """Lấy kích thước file"""
    return os.path.getsize(file_path)


def generate_unique_filename(original_name: str) -> str:
    """Tạo tên file duy nhất"""
    import uuid

    name_parts = original_name.rsplit(".", 1)
    base_name = name_parts[0] if len(name_parts) == 2 else original_name
    extension = f".{name_parts[1]}" if len(name_parts) == 2 else ""
    return f"{base_name}_{uuid.uuid4().hex[:8]}{extension}"
