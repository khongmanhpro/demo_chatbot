"""
Document processor factory

Cung cấp interface thống nhất để tạo và quản lý document processors
"""

from typing import Any

from src.plugins.document_processor_base import BaseDocumentProcessor
from src.plugins.mineru_official_parser import MinerUOfficialParser
from src.plugins.mineru_parser import MinerUParser
from src.plugins.paddlex_parser import PaddleXDocumentParser
from src.plugins.rapid_ocr_processor import RapidOCRProcessor
from src.utils import logger

# Cache các processor instances
_PROCESSOR_CACHE: dict[str, BaseDocumentProcessor] = {}


class DocumentProcessorFactory:
    """Document processor factory"""

    # Mapping các loại processor
    PROCESSOR_TYPES = {
        "onnx_rapid_ocr": RapidOCRProcessor,
        "mineru_ocr": MinerUParser,
        "mineru_official": MinerUOfficialParser,
        "paddlex_ocr": PaddleXDocumentParser,
    }

    @classmethod
    def get_processor(cls, processor_type: str, **kwargs) -> BaseDocumentProcessor:
        """
        Lấy instance document processor (singleton pattern)

        Args:
            processor_type: Loại processor
                - "onnx_rapid_ocr": RapidOCR local OCR
                - "mineru_ocr": MinerU HTTP API document parsing
                - "mineru_official": MinerU Official Cloud Service API document parsing
                - "paddlex_ocr": PaddleX layout parsing
            **kwargs: Tham số khởi tạo processor

        Returns:
            BaseDocumentProcessor: Processor instance

        Raises:
            ValueError: Loại processor không được hỗ trợ
        """
        if processor_type not in cls.PROCESSOR_TYPES:
            raise ValueError(f"Loại processor không được hỗ trợ: {processor_type}. Các loại được hỗ trợ: {list(cls.PROCESSOR_TYPES.keys())}")

        # Sử dụng cache để tránh tạo lại
        cache_key = f"{processor_type}_{hash(frozenset(kwargs.items()))}"
        if cache_key not in _PROCESSOR_CACHE:
            processor_class = cls.PROCESSOR_TYPES[processor_type]
            _PROCESSOR_CACHE[cache_key] = processor_class(**kwargs)
            logger.debug(f"Tạo document processor: {processor_type}")

        return _PROCESSOR_CACHE[cache_key]

    @classmethod
    def process_file(cls, processor_type: str, file_path: str, params: dict | None = None) -> str:
        """
        Xử lý file sử dụng processor được chỉ định (phương thức tiện ích)

        Args:
            processor_type: Loại processor
            file_path: Đường dẫn file
            params: Tham số xử lý

        Returns:
            str: Text được trích xuất

        Raises:
            DocumentProcessorException: Xử lý thất bại
        """
        processor = cls.get_processor(processor_type)
        return processor.process_file(file_path, params)

    @classmethod
    def check_health(cls, processor_type: str) -> dict[str, Any]:
        """
        Kiểm tra trạng thái health của processor được chỉ định

        Args:
            processor_type: Loại processor

        Returns:
            dict: Thông tin trạng thái health
        """
        try:
            processor = cls.get_processor(processor_type)
            return processor.check_health()
        except Exception as e:
            return {
                "status": "error",
                "message": f"Health check thất bại: {str(e)}",
                "details": {"error": str(e)},
            }

    @classmethod
    def check_all_health(cls) -> dict[str, dict[str, Any]]:
        """
        Kiểm tra trạng thái health của tất cả processors

        Returns:
            dict: Trạng thái health của các processors
        """
        health_status = {}
        for processor_type in cls.PROCESSOR_TYPES:
            health_status[processor_type] = cls.check_health(processor_type)
        return health_status

    @classmethod
    def get_available_processors(cls) -> list[str]:
        """Trả về tất cả các loại processor khả dụng"""
        return list(cls.PROCESSOR_TYPES.keys())

    @classmethod
    def clear_cache(cls):
        """Xóa processor cache"""
        _PROCESSOR_CACHE.clear()
        logger.debug("Document processor cache đã được xóa")
