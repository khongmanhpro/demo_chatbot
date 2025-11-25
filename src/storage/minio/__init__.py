"""
Module lưu trữ MinIO
Chức năng object storage đơn giản hóa
"""

# Export các chức năng core
from .client import MinIOClient, StorageError, UploadResult, get_minio_client, upload_image_to_minio
from .utils import generate_unique_filename, get_file_size

# Để tương thích ngược, export các hàm thường dùng
__all__ = [
    # Chức năng core
    "MinIOClient",
    "get_minio_client",
    "upload_image_to_minio",
    # Exception classes
    "StorageError",
    "UploadResult",
    # Utility functions
    "get_file_size",
    "generate_unique_filename",
]
