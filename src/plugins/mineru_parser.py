"""
MinerU document parser

Sử dụng service MinerU để phân tích layout và trích xuất nội dung document
"""

import os
import time
from pathlib import Path

import requests

from src.plugins.document_processor_base import BaseDocumentProcessor, DocumentParserException
from src.utils import logger


class MinerUParser(BaseDocumentProcessor):
    """MinerU document parser - Sử dụng HTTP API để hiểu và parse document"""

    def __init__(self, server_url: str | None = None):
        self.server_url = server_url or os.getenv("MINERU_API_URI") or "http://localhost:30001"
        self.parse_endpoint = f"{self.server_url}/file_parse"

    def get_service_name(self) -> str:
        return "mineru_ocr"

    def get_supported_extensions(self) -> list[str]:
        """MinerU hỗ trợ PDF và nhiều định dạng hình ảnh"""
        return [".pdf", ".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"]

    def check_health(self) -> dict:
        """Kiểm tra trạng thái sức khỏe của service MinerU"""
        try:
            # Thử truy cập endpoint OpenAPI JSON để kiểm tra service có khả dụng không
            health_url = f"{self.server_url}/openapi.json"
            response = requests.get(health_url, timeout=5)

            if response.status_code == 200:
                try:
                    openapi_data = response.json()
                    # Kiểm tra xem có chứa endpoint file_parse không
                    has_file_parse = "/file_parse" in openapi_data.get("paths", {})

                    if has_file_parse:
                        return {
                            "status": "healthy",
                            "message": "Service MinerU đang chạy bình thường",
                            "details": {
                                "server_url": self.server_url,
                                "api_version": openapi_data.get("info", {}).get("version", "unknown"),
                            },
                        }
                    else:
                        return {
                            "status": "unhealthy",
                            "message": "Service MinerU thiếu endpoint cần thiết",
                            "details": {"server_url": self.server_url},
                        }
                except Exception as e:
                    return {
                        "status": "unhealthy",
                        "message": f"Định dạng phản hồi MinerU sai: {str(e)}",
                        "details": {"server_url": self.server_url},
                    }
            else:
                return {
                    "status": "unhealthy",
                    "message": f"Service MinerU phản hồi bất thường: {response.status_code}",
                    "details": {"server_url": self.server_url},
                }

        except requests.exceptions.ConnectionError:
            return {
                "status": "unavailable",
                "message": "Không thể kết nối service MinerU, vui lòng kiểm tra service đã khởi động chưa",
                "details": {"server_url": self.server_url},
            }
        except requests.exceptions.Timeout:
            return {
                "status": "timeout",
                "message": "Kết nối service MinerU timeout",
                "details": {"server_url": self.server_url},
            }
        except Exception as e:
            return {
                "status": "error",
                "message": f"Kiểm tra sức khỏe MinerU thất bại: {str(e)}",
                "details": {"server_url": self.server_url, "error": str(e)},
            }

    def process_file(self, file_path: str, params: dict | None = None) -> str:
        """
        Xử lý document bằng MinerU

        Args:
            file_path: Đường dẫn file
            params: Tham số xử lý
                - lang_list: Danh sách ngôn ngữ (mặc định: ["ch"])
                - backend: Loại backend (mặc định: "pipeline", hỗ trợ series "vlm-*")
                - parse_method: Phương pháp parse (mặc định: "auto")
                - start_page_id: Số trang bắt đầu (mặc định: 0)
                - end_page_id: Số trang kết thúc (mặc định: 99999)
                - formula_enable: Bật parse công thức (mặc định: True)
                - table_enable: Bật parse bảng (mặc định: True)
                - server_url: Địa chỉ VLM server (cần khi dùng vlm-http-client)

        Returns:
            str: Văn bản Markdown được trích xuất
        """
        if not os.path.exists(file_path):
            raise DocumentParserException(f"File không tồn tại: {file_path}", self.get_service_name(), "file_not_found")

        file_ext = Path(file_path).suffix.lower()
        if not self.supports_file_type(file_ext):
            raise DocumentParserException(
                f"Loại file không được hỗ trợ: {file_ext}", self.get_service_name(), "unsupported_file_type"
            )

        # Parse tham số
        params = params or {}

        # Xây dựng dữ liệu request - chỉ giữ các tham số core
        data = {
            "lang_list": params.get("lang_list", ["ch"]),
            "backend": params.get("backend", "vlm-http-client"),
            "parse_method": params.get("parse_method", "auto"),
            # Cố định trả về định dạng markdown
            "return_md": True,
        }

        # Backend vlm-http-client cần server_url
        if data["backend"] == "vlm-http-client":
            data["server_url"] = params.get("server_url")

        try:
            start_time = time.time()

            logger.info(
                f"MinerU bắt đầu xử lý: {os.path.basename(file_path)} (backend={data['backend']}, lang={data['lang_list']})"
            )

            # Mở file và gửi request
            with open(file_path, "rb") as f:
                files = {"files": (os.path.basename(file_path), f, "application/octet-stream")}

                # Gửi POST request
                response = requests.post(
                    self.parse_endpoint,
                    files=files,
                    data=data,
                    timeout=300,  # Timeout 5 phút
                )

            # Kiểm tra trạng thái phản hồi
            if response.status_code != 200:
                error_detail = "Lỗi không xác định"
                try:
                    error_data = response.json()
                    error_detail = error_data.get("detail", str(error_data))
                except Exception:
                    error_detail = response.text or f"HTTP {response.status_code}"

                raise DocumentParserException(
                    f"MinerU xử lý thất bại: {error_detail}",
                    self.get_service_name(),
                    f"http_{response.status_code}",
                )

            # Parse phản hồi
            try:
                result = response.json()

                # Đơn giản hóa xử lý phản hồi - tập trung vào lấy nội dung markdown
                if isinstance(result, dict) and "results" in result:
                    file_result = list(result["results"].values())[0]
                    text = file_result.get("md") or file_result.get("markdown") or file_result.get("md_content", "")
                else:
                    # Xử lý fallback
                    text = str(result) if result else ""

                if not text:
                    logger.error(f"MinerU không trả về nội dung văn bản nào: {str(result)[:500]}")
                    raise DocumentParserException(
                        "MinerU không trả về nội dung văn bản nào",
                        self.get_service_name(),
                        "no_content",
                    )

                processing_time = time.time() - start_time
                logger.info(
                    f"MinerU xử lý thành công: {os.path.basename(file_path)} - {len(text)} ký tự ({processing_time:.2f}s)"
                )

                return text

            except Exception as e:
                raise DocumentParserException(
                    f"Parse phản hồi MinerU thất bại: {str(e)}",
                    self.get_service_name(),
                    "response_parse_error",
                )

        except DocumentParserException:
            raise
        except requests.exceptions.Timeout:
            error_msg = f"MinerU xử lý timeout ({time.time() - start_time:.2f}s)"
            logger.error(error_msg)
            raise DocumentParserException(error_msg, self.get_service_name(), "timeout")
        except requests.exceptions.ConnectionError:
            error_msg = "Kết nối MinerU thất bại, vui lòng kiểm tra service có đang chạy không"
            logger.error(error_msg)
            raise DocumentParserException(error_msg, self.get_service_name(), "connection_error")
        except Exception as e:
            error_msg = f"MinerU xử lý thất bại: {str(e)}"
            logger.error(f"{error_msg} ({time.time() - start_time:.2f}s)")
            raise DocumentParserException(error_msg, self.get_service_name(), "processing_failed")
