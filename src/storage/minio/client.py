"""
MinIO storage client
Các thao tác lưu trữ object MinIO đơn giản hóa
"""

import json
import os
import uuid
from io import BytesIO

from minio import Minio
from minio.error import S3Error
from src.utils import logger


class StorageError(Exception):
    """Base class cho các exception liên quan đến storage"""

    pass


class UploadResult:
    """Kết quả upload đơn giản hóa"""

    def __init__(self, url: str, bucket_name: str, object_name: str):
        self.url = url
        self.bucket_name = bucket_name
        self.object_name = object_name


class MinIOClient:
    """
    MinIO client class đơn giản hóa
    """

    PUBLIC_READ_BUCKETS = {"generated-images", "avatar", "kb-images"}

    def __init__(self):
        """Khởi tạo MinIO client"""
        self.endpoint = os.getenv("MINIO_URI") or "http://milvus-minio:9000"
        self.access_key = os.getenv("MINIO_ACCESS_KEY") or "minioadmin"
        self.secret_key = os.getenv("MINIO_SECRET_KEY") or "minioadmin"
        self._client = None

        # Thiết lập endpoint truy cập public
        if os.getenv("RUNNING_IN_DOCKER"):
            host_ip = (os.getenv("HOST_IP") or "").strip()
            if not host_ip:
                host_ip = "localhost"
            if "://" in host_ip:
                host_ip = host_ip.split("://")[-1]
            host_ip = host_ip.rstrip("/")
            self.public_endpoint = f"{host_ip}:9000"
            logger.debug(f"Docker MinIOClient public_endpoint: {self.public_endpoint}")
        else:
            self.public_endpoint = "localhost:9000"
            logger.debug(f"Default_client: {self.public_endpoint}")

    @property
    def client(self) -> Minio:
        """Lấy instance MinIO client"""
        if self._client is None:
            endpoint = self.endpoint
            if "://" in endpoint:
                endpoint = endpoint.split("://")[-1]

            self._client = Minio(
                endpoint=endpoint, access_key=self.access_key, secret_key=self.secret_key, secure=False
            )
        return self._client

    def ensure_bucket_exists(self, bucket_name: str) -> bool:
        """Đảm bảo bucket tồn tại"""
        try:
            created = False
            if not self.client.bucket_exists(bucket_name):
                self.client.make_bucket(bucket_name)
                created = True
                logger.info(f"Bucket '{bucket_name}' đã được tạo")

            self._ensure_public_read_access(bucket_name)

            if created and bucket_name in self.PUBLIC_READ_BUCKETS:
                logger.info(f"Bucket '{bucket_name}' đã được cấu hình để đọc công khai")

            return True
        except S3Error as e:
            logger.error(f"Lỗi bucket '{bucket_name}': {e}")
            raise StorageError(f"Error with bucket '{bucket_name}': {e}")
        except StorageError:
            raise

    def upload_file(
        self, bucket_name: str, object_name: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> UploadResult:
        """Upload file lên MinIO"""
        try:
            self.ensure_bucket_exists(bucket_name)

            data_stream = BytesIO(data)
            result = self.client.put_object(
                bucket_name=bucket_name,
                object_name=object_name,
                data=data_stream,
                length=len(data),
                content_type=content_type,
            )

            assert result is not None
            url = f"http://{self.public_endpoint}/{bucket_name}/{object_name}"

            return UploadResult(url, bucket_name, object_name)

        except S3Error as e:
            error_msg = f"Upload file '{object_name}' thất bại: {e}"
            logger.error(error_msg)
            raise StorageError(error_msg)

    def upload_file_from_path(self, bucket_name: str, object_name: str, file_path: str) -> UploadResult:
        """Upload file từ đường dẫn file"""
        try:
            with open(file_path, "rb") as file_data:
                data = file_data.read()

            # Đoán content type
            content_type = self._guess_content_type(object_name)

            return self.upload_file(bucket_name, object_name, data, content_type)

        except FileNotFoundError:
            raise StorageError(f"File '{file_path}' không tồn tại")
        except Exception as e:
            raise StorageError(f"Upload file từ đường dẫn thất bại: {e}")

    def _guess_content_type(self, object_name: str) -> str:
        """Đoán MIME type dựa trên tên file"""
        ext = object_name.split(".")[-1].lower()
        content_types = {
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "png": "image/png",
            "gif": "image/gif",
            "pdf": "application/pdf",
            "txt": "text/plain",
            "json": "application/json",
            "html": "text/html",
            "css": "text/css",
            "js": "application/javascript",
        }
        return content_types.get(ext, "application/octet-stream")

    def download_file(self, bucket_name: str, object_name: str) -> bytes:
        """Download file"""
        try:
            response = self.client.get_object(bucket_name, object_name)
            data = response.read()
            response.close()
            logger.info(f"Đã download thành công '{object_name}' từ bucket '{bucket_name}'")
            return data

        except S3Error as e:
            if "NoSuchKey" in str(e):
                raise StorageError(f"Object '{object_name}' không tồn tại trong bucket '{bucket_name}'")
            raise StorageError(f"Download file thất bại: {e}")

    def delete_file(self, bucket_name: str, object_name: str) -> bool:
        """Xóa file"""
        try:
            self.client.remove_object(bucket_name, object_name)
            logger.info(f"Đã xóa thành công '{object_name}' từ bucket '{bucket_name}'")
            return True

        except S3Error as e:
            if "NoSuchKey" in str(e):
                logger.warning(f"Object cần xóa '{object_name}' không tồn tại")
                return False
            raise StorageError(f"Xóa file thất bại: {e}")

    def file_exists(self, bucket_name: str, object_name: str) -> bool:
        """Kiểm tra file có tồn tại không"""
        try:
            self.client.stat_object(bucket_name, object_name)
            return True
        except S3Error as e:
            if "NoSuchKey" in str(e):
                return False
            raise StorageError(f"Kiểm tra sự tồn tại của file thất bại: {e}")

    def _ensure_public_read_access(self, bucket_name: str) -> None:
        """Thiết lập bucket policy, cho phép đọc công khai object"""
        if bucket_name not in self.PUBLIC_READ_BUCKETS:
            return

        policy = {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{bucket_name}/*"],
                },
                {
                    "Effect": "Allow",
                    "Principal": {"AWS": ["*"]},
                    "Action": ["s3:ListBucket"],
                    "Resource": [f"arn:aws:s3:::{bucket_name}"],
                },
            ],
        }

        try:
            self.client.set_bucket_policy(bucket_name, json.dumps(policy))
        except S3Error as e:
            logger.warning(f"Thiết lập bucket policy đọc công khai cho '{bucket_name}' thất bại: {e}")
            raise StorageError(f"Không thể thiết lập bucket policy truy cập công khai: {e}")


# Instance client toàn cục
_default_client = None


def get_minio_client() -> MinIOClient:
    """Lấy instance MinIO client"""
    global _default_client
    if _default_client is None:
        _default_client = MinIOClient()
    return _default_client


def upload_image_to_minio(bucket_name: str, data: bytes, file_extension: str = "jpg") -> str:
    """
    Upload hình ảnh lên MinIO (giữ tương thích ngược)

    Args:
        data: Dữ liệu hình ảnh
        file_extension: Phần mở rộng file

    Returns:
        str: URL truy cập hình ảnh
    """
    client = get_minio_client()
    file_name = f"{uuid.uuid4()}.{file_extension}"
    result = client.upload_file(
        bucket_name=bucket_name, object_name=file_name, data=data, content_type=f"image/{file_extension}"
    )
    return result.url
