"""
MinerU Official Parser

Sử dụng MinerU Official Cloud Service API để parse document
"""

import os
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

import requests

from src.plugins.document_processor_base import BaseDocumentProcessor, DocumentParserException
from src.utils import hashstr, logger


class MinerUOfficialParser(BaseDocumentProcessor):
    """MinerU Official API Parser"""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("MINERU_API_KEY")
        if not self.api_key:
            raise DocumentParserException("Biến môi trường MINERU_API_KEY chưa được thiết lập", "mineru_official", "missing_api_key")

        self.api_base = "https://mineru.net/api/v4"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

    def get_service_name(self) -> str:
        return "mineru_official"

    def get_supported_extensions(self) -> list[str]:
        """Các định dạng file được MinerU Official API hỗ trợ"""
        return [".pdf", ".doc", ".docx", ".ppt", ".pptx", ".png", ".jpg", ".jpeg"]

    def check_health(self) -> dict[str, Any]:
        """Kiểm tra tính khả dụng của API và tính hợp lệ của API key"""
        try:
            # Sử dụng một test request đơn giản để xác thực API key
            # Vì không có ping endpoint riêng, chúng ta thử tạo một test task request
            test_data = {"url": "https://cdn-mineru.openxlab.org.cn/demo/example.pdf", "is_ocr": True}

            response = requests.post(f"{self.api_base}/extract/task", headers=self.headers, json=test_data, timeout=10)

            # Nếu trả về 401 hoặc mã lỗi API cụ thể, nghĩa là API key có vấn đề
            if response.status_code == 401:
                return {"status": "unhealthy", "message": "API key không hợp lệ hoặc đã hết hạn", "details": {"error_code": "A0202"}}
            elif response.status_code == 403:
                return {"status": "unhealthy", "message": "API key không đủ quyền", "details": {"error_code": "A0211"}}
            elif response.status_code == 200:
                # Parse response để kiểm tra xem có tạo task thành công không
                try:
                    result = response.json()
                    if result.get("code") == 0:
                        return {
                            "status": "healthy",
                            "message": "MinerU Official API service khả dụng",
                            "details": {"api_base": self.api_base},
                        }
                    else:
                        return {
                            "status": "unhealthy",
                            "message": f"API trả về lỗi: {result.get('msg', 'Lỗi không xác định')}",
                            "details": {"error_code": result.get("code")},
                        }
                except Exception:
                    return {
                        "status": "healthy",
                        "message": "MinerU Official API service khả dụng",
                        "details": {"api_base": self.api_base},
                    }
            else:
                return {
                    "status": "unhealthy",
                    "message": f"API service bất thường: HTTP {response.status_code}",
                    "details": {"status_code": response.status_code},
                }

        except requests.exceptions.Timeout:
            return {"status": "timeout", "message": "API request timeout", "details": {"timeout": "10s"}}
        except requests.exceptions.ConnectionError:
            return {
                "status": "unavailable",
                "message": "Không thể kết nối đến MinerU Official API service",
                "details": {"api_base": self.api_base},
            }
        except Exception as e:
            return {"status": "error", "message": f"Health check thất bại: {str(e)}", "details": {"error": str(e)}}

    def process_file(self, file_path: str, params: dict[str, Any] | None = None) -> str:
        """
        Sử dụng MinerU Official API để xử lý file

        Args:
            file_path: Đường dẫn file local
            params: Tham số xử lý
                - is_ocr: Có bật OCR không (mặc định: True)
                - enable_formula: Có bật nhận dạng công thức không (mặc định: True)
                - enable_table: Có bật nhận dạng bảng không (mặc định: True)
                - language: Ngôn ngữ document (mặc định: "ch")
                - page_ranges: Phạm vi trang (mặc định: None)
                - model_version: Phiên bản model "pipeline" hoặc "vlm" (mặc định: "pipeline")

        Returns:
            str: Markdown text được trích xuất
        """
        if not os.path.exists(file_path):
            raise DocumentParserException(f"File không tồn tại: {file_path}", self.get_service_name(), "file_not_found")

        file_ext = Path(file_path).suffix.lower()
        if not self.supports_file_type(file_ext):
            raise DocumentParserException(
                f"Loại file không được hỗ trợ: {file_ext}", self.get_service_name(), "unsupported_file_type"
            )

        # Kiểm tra trạng thái health của API trước
        health = self.check_health()
        if health["status"] != "healthy":
            raise DocumentParserException(
                f"MinerU Official API không khả dụng: {health['message']}", self.get_service_name(), health["status"]
            )

        # Xử lý tham số
        params = params or {}

        # Vì Official API không hỗ trợ upload file trực tiếp, chúng ta cần upload file lên URL có thể truy cập trước
        # Ở đây sử dụng batch file upload interface
        try:
            start_time = time.time()
            logger.info(f"MinerU Official bắt đầu xử lý: {os.path.basename(file_path)}")

            # Bước 1: Yêu cầu file upload link
            batch_id = self._upload_file(file_path, params)
            logger.info(f"File upload thành công, batch_id: {batch_id}")

            # Bước 2: Poll kết quả task
            result = self._poll_batch_result(batch_id)
            logger.info(f"Task hoàn thành, trạng thái: {result['state']}")

            zip_url = result.get("full_zip_url")

            try:
                zip_path = self._download_zip(zip_url)
            except Exception:
                text = self._download_and_extract(zip_url)
                processing_time = time.time() - start_time
                logger.info(
                    f"MinerU Official xử lý thành công: {os.path.basename(file_path)} - {len(text)} ký tự ({processing_time:.2f}s)"
                )
                return text

            from src.knowledge.indexing import _process_zip_file

            try:
                processed = _process_zip_file(zip_path, params.get("db_id") or "ocr-test")
                text = processed["markdown_content"]
            except Exception:
                import zipfile
                text = ""
                logger.error(f"Trích xuất full.md từ zip file thất bại: {zip_path}，sử dụng file md đầu tiên")
                with zipfile.ZipFile(zip_path, "r") as zf:
                    md_files = [n for n in zf.namelist() if n.lower().endswith(".md")]
                    if md_files:
                        md_file = next((n for n in md_files if Path(n).name == "full.md"), md_files[0])
                        with zf.open(md_file) as f:
                            text = f.read().decode("utf-8")
            finally:
                try:
                    os.unlink(zip_path)
                except Exception:
                    pass

            processing_time = time.time() - start_time
            logger.info(
                f"MinerU Official xử lý thành công: {os.path.basename(file_path)} - {len(text)} ký tự ({processing_time:.2f}s)"
            )

            return text

        except Exception as e:
            if isinstance(e, DocumentParserException):
                raise
            processing_time = time.time() - start_time
            error_msg = f"MinerU Official xử lý thất bại: {str(e)}"
            logger.error(f"{error_msg} ({processing_time:.2f}s)")
            raise DocumentParserException(error_msg, self.get_service_name(), "processing_failed")

    def _upload_file(self, file_path: str, params: dict[str, Any]) -> str:
        """Upload file và trả về batch_id"""
        filename = os.path.basename(file_path)

        data_id = params.get("data_id", filename)
        if len(data_id) > 30:
            data_id = data_id[:30] + "_" + hashstr(data_id, length=8)

        upload_data = {
            "enable_formula": params.get("enable_formula", True),
            "enable_table": params.get("enable_table", True),
            "language": params.get("language", "ch"),
            "files": [
                {
                    "name": filename,
                    "is_ocr": params.get("is_ocr", True),
                    "data_id": data_id,
                    "page_ranges": params.get("page_ranges"),
                }
            ],
        }

        # Yêu cầu upload link
        response = requests.post(f"{self.api_base}/file-urls/batch", headers=self.headers, json=upload_data, timeout=30)

        if response.status_code != 200:
            raise DocumentParserException(
                f"Yêu cầu upload link thất bại: HTTP {response.status_code}", self.get_service_name(), "upload_url_failed"
            )

        result = response.json()
        if result.get("code") != 0:
            error_msg = result.get("msg", "Lỗi không xác định")
            raise DocumentParserException(
                f"Yêu cầu upload link thất bại: {error_msg}", self.get_service_name(), f"api_error_{result.get('code', 'unknown')}"
            )

        batch_id = result["data"]["batch_id"]
        upload_urls = result["data"]["file_urls"]

        if not upload_urls:
            raise DocumentParserException("Không lấy được file upload link", self.get_service_name(), "no_upload_url")

        # Upload file
        upload_url = upload_urls[0]
        with open(file_path, "rb") as f:
            upload_response = requests.put(upload_url, data=f, timeout=60)

        if upload_response.status_code != 200:
            raise DocumentParserException(
                f"File upload thất bại: HTTP {upload_response.status_code}", self.get_service_name(), "file_upload_failed"
            )

        return batch_id

    def _poll_batch_result(self, batch_id: str, max_wait_time: int = 600) -> dict[str, Any]:
        """Poll kết quả batch task"""
        start_time = time.time()

        while time.time() - start_time < max_wait_time:
            response = requests.get(
                f"{self.api_base}/extract-results/batch/{batch_id}", headers=self.headers, timeout=30
            )

            if response.status_code != 200:
                raise DocumentParserException(
                    f"Query task status thất bại: HTTP {response.status_code}", self.get_service_name(), "status_query_failed"
                )

            result = response.json()
            if result.get("code") != 0:
                error_msg = result.get("msg", "Lỗi không xác định")
                raise DocumentParserException(
                    f"Query task status thất bại: {error_msg}",
                    self.get_service_name(),
                    f"api_error_{result.get('code', 'unknown')}",
                )

            extract_results = result["data"].get("extract_result", [])
            if not extract_results:
                time.sleep(5)
                continue

            # Kiểm tra trạng thái file đầu tiên
            file_result = extract_results[0]
            state = file_result.get("state")

            if state == "done":
                return file_result
            elif state == "failed":
                err_msg = file_result.get("err_msg", "Lỗi không xác định")
                raise DocumentParserException(f"Document parsing thất bại: {err_msg}", self.get_service_name(), "parsing_failed")

            # Tiếp tục chờ
            time.sleep(5)

        raise DocumentParserException("Task processing timeout", self.get_service_name(), "timeout")

    def _download_and_extract(self, zip_url: str) -> str:
        """Download và giải nén file kết quả"""
        if not zip_url:
            raise DocumentParserException("Không lấy được download link kết quả", self.get_service_name(), "no_download_url")

        # Download file
        response = requests.get(zip_url, timeout=60)
        if response.status_code != 200:
            raise DocumentParserException(
                f"Download kết quả thất bại: HTTP {response.status_code}", self.get_service_name(), "download_failed"
            )

        # Giải nén vào thư mục tạm
        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:
            tmp_file.write(response.content)
            tmp_file.flush()

            try:
                with tempfile.TemporaryDirectory() as tmp_dir:
                    with zipfile.ZipFile(tmp_file.name, "r") as zip_ref:
                        zip_ref.extractall(tmp_dir)

                    # Tìm file markdown
                    md_files = list(Path(tmp_dir).glob("*.md"))
                    if md_files:
                        with open(md_files[0], encoding="utf-8") as f:
                            return f.read()

                    # Nếu không có file markdown, tìm file json
                    json_files = list(Path(tmp_dir).glob("*.json"))
                    if json_files:
                        import json

                        with open(json_files[0], encoding="utf-8") as f:
                            data = json.load(f)
                            # Thử trích xuất nội dung text
                            if isinstance(data, dict) and "content" in data:
                                return str(data["content"])
                            return str(data)

                    # Nếu không có gì, trả về nội dung file text đầu tiên
                    text_files = list(Path(tmp_dir).glob("*"))
                    if text_files:
                        with open(text_files[0], encoding="utf-8") as f:
                            return f.read()

                    raise DocumentParserException(
                        "Không thể trích xuất nội dung text từ kết quả", self.get_service_name(), "extract_content_failed"
                    )

            finally:
                os.unlink(tmp_file.name)

    def _download_zip(self, zip_url: str) -> str:
        """Download kết quả ZIP vào file tạm và trả về đường dẫn"""
        if not zip_url:
            raise DocumentParserException("Không lấy được download link kết quả", self.get_service_name(), "no_download_url")
        response = requests.get(zip_url, timeout=60)
        if response.status_code != 200:
            raise DocumentParserException(
                f"Download kết quả thất bại: HTTP {response.status_code}", self.get_service_name(), "download_failed"
            )
        import tempfile

        with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as tmp_file:
            tmp_file.write(response.content)
            tmp_file.flush()
            return tmp_file.name
