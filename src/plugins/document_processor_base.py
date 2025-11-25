"""
Giao diện cơ bản và định nghĩa exception cho document processor

Module này định nghĩa giao diện document processor thống nhất, dùng cho các dịch vụ OCR và phân tích tài liệu.
"""

from abc import ABC, abstractmethod
from typing import Any


class DocumentProcessorException(Exception):
    """Lớp exception cơ bản cho xử lý tài liệu"""

    def __init__(self, message: str, service_name: str = None, status_code: str = None):
        super().__init__(message)
        self.message = message
        self.service_name = service_name
        self.status_code = status_code

    def __str__(self):
        if self.service_name:
            return f"[{self.service_name}] {self.message}"
        return self.message


class OCRException(DocumentProcessorException):
    """Exception xử lý OCR"""

    pass


class DocumentParserException(DocumentProcessorException):
    """Exception phân tích tài liệu"""

    pass


class ServiceHealthCheckException(DocumentProcessorException):
    """Exception kiểm tra sức khỏe dịch vụ"""

    pass


class BaseDocumentProcessor(ABC):
    """Lớp cơ bản cho document processor"""

    @abstractmethod
    def process_file(self, file_path: str, params: dict[str, Any] | None = None) -> str:
        """
        Xử lý file và trả về văn bản được trích xuất

        Args:
            file_path: Đường dẫn file
            params: Tham số xử lý

        Returns:
            str: Nội dung văn bản được trích xuất

        Raises:
            DocumentProcessorException: Ném ra khi xử lý thất bại
        """
        pass

    @abstractmethod
    def check_health(self) -> dict[str, Any]:
        """
        Kiểm tra trạng thái sức khỏe dịch vụ

        Returns:
            dict: Thông tin trạng thái sức khỏe
                {
                    "status": "healthy" | "unhealthy" | "unavailable" | "error",
                    "message": "Mô tả trạng thái",
                    "details": {...}  # Thông tin chi tiết tùy chọn
                }
        """
        pass

    @abstractmethod
    def get_service_name(self) -> str:
        """Trả về tên dịch vụ"""
        pass

    def supports_file_type(self, file_extension: str) -> bool:
        """
        Kiểm tra xem có hỗ trợ loại file được chỉ định không

        Args:
            file_extension: Phần mở rộng file (bao gồm dấu chấm, ví dụ '.pdf')

        Returns:
            bool: Có hỗ trợ hay không
        """
        return file_extension.lower() in self.get_supported_extensions()

    @abstractmethod
    def get_supported_extensions(self) -> list[str]:
        """Trả về danh sách phần mở rộng file được hỗ trợ"""
        pass
