# Interface document processor thống nhất mới
from src.plugins.document_processor_factory import DocumentProcessorFactory
from src.plugins.mineru_official_parser import MinerUOfficialParser
from src.plugins.mineru_parser import MinerUParser
from src.plugins.paddlex_parser import PaddleXDocumentParser
from src.plugins.rapid_ocr_processor import RapidOCRProcessor

__all__ = [
    "DocumentProcessorFactory",  # Khuyến nghị sử dụng
    "RapidOCRProcessor",
    "MinerUParser",
    "MinerUOfficialParser",
    "PaddleXDocumentParser",
]
