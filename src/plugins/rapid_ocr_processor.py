"""
RapidOCR processor - OCR nhận dạng văn bản thuần túy

Sử dụng RapidOCR (PP-OCRv4) để nhận dạng văn bản
"""

import os
import tempfile
import time
from pathlib import Path

import fitz
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

from src.plugins.document_processor_base import BaseDocumentProcessor, OCRException
from src.utils import logger


class RapidOCRProcessor(BaseDocumentProcessor):
    """RapidOCR processor - Sử dụng ONNX model để nhận dạng văn bản"""

    def __init__(self, det_box_thresh: float = 0.3):
        self.ocr = None
        self.det_box_thresh = det_box_thresh
        self.model_dir_root = (
            os.getenv("MODEL_DIR") if not os.getenv("RUNNING_IN_DOCKER") else os.getenv("MODEL_DIR_IN_DOCKER")
        )

    def get_service_name(self) -> str:
        return "rapid_ocr"

    def get_supported_extensions(self) -> list[str]:
        return [".pdf", ".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"]

    def _get_model_paths(self) -> tuple[str, str]:
        """Lấy đường dẫn file model"""
        model_dir = os.path.join(self.model_dir_root, "SWHL/RapidOCR")
        det_model_path = os.path.join(model_dir, "PP-OCRv4/ch_PP-OCRv4_det_infer.onnx")
        rec_model_path = os.path.join(model_dir, "PP-OCRv4/ch_PP-OCRv4_rec_infer.onnx")
        return det_model_path, rec_model_path

    def check_health(self) -> dict:
        """Kiểm tra model RapidOCR có khả dụng không"""
        try:
            det_model_path, rec_model_path = self._get_model_paths()
            model_dir = os.path.dirname(os.path.dirname(det_model_path))

            if not os.path.exists(model_dir):
                return {
                    "status": "unavailable",
                    "message": f"Thư mục model không tồn tại: {model_dir}",
                    "details": {"model_dir": model_dir},
                }

            if not os.path.exists(det_model_path) or not os.path.exists(rec_model_path):
                return {
                    "status": "unavailable",
                    "message": "File model thiếu",
                    "details": {"det_model": det_model_path, "rec_model": rec_model_path},
                }

            # Thử tải model
            try:
                test_ocr = RapidOCR(
                    det_box_thresh=self.det_box_thresh, det_model_path=det_model_path, rec_model_path=rec_model_path
                )
                del test_ocr  # Giải phóng tài nguyên
                return {
                    "status": "healthy",
                    "message": "Model RapidOCR khả dụng",
                    "details": {"model_path": self._get_model_paths()},
                }
            except Exception as e:
                return {"status": "error", "message": f"Tải model thất bại: {str(e)}", "details": {"error": str(e)}}

        except Exception as e:
            return {"status": "error", "message": f"Kiểm tra sức khỏe thất bại: {str(e)}", "details": {"error": str(e)}}

    def _load_model(self):
        """Lazy load OCR model"""
        if self.ocr is not None:
            return

        logger.info("Đang tải model RapidOCR...")

        # Kiểm tra trạng thái sức khỏe trước
        health = self.check_health()
        if health["status"] != "healthy":
            raise OCRException(health["message"], self.get_service_name(), health["status"])

        try:
            det_model_path, rec_model_path = self._get_model_paths()
            self.ocr = RapidOCR(
                det_box_thresh=self.det_box_thresh, det_model_path=det_model_path, rec_model_path=rec_model_path
            )
            logger.info(f"Model RapidOCR đã tải thành công (det_box_thresh={self.det_box_thresh})")
        except Exception as e:
            raise OCRException(f"Tải model RapidOCR thất bại: {str(e)}", self.get_service_name(), "load_failed")

    def process_image(self, image, params: dict | None = None) -> str:
        """
        Xử lý một hình ảnh và trích xuất văn bản

        Args:
            image: Dữ liệu hình ảnh, hỗ trợ:
                  - str: Đường dẫn file hình ảnh
                  - PIL.Image: Đối tượng hình ảnh PIL
                  - numpy.ndarray: Mảng hình ảnh numpy
            params: Tham số xử lý (hiện chưa sử dụng)

        Returns:
            str: Nội dung văn bản được trích xuất
        """
        self._load_model()

        try:
            # Xử lý các loại input khác nhau
            if isinstance(image, str):
                image_path = image
                cleanup_needed = False
            else:
                # Tạo file tạm
                image_path = self._create_temp_image_file(image)
                cleanup_needed = True

            try:
                # Thực thi OCR
                start_time = time.time()
                result, _ = self.ocr(image_path)
                processing_time = time.time() - start_time

                # Trích xuất văn bản
                if result:
                    text = "\n".join([line[1] for line in result])
                    logger.info(
                        f"RapidOCR thành công: {os.path.basename(image_path) if isinstance(image, str) else 'temp_image'}"
                        f" ({processing_time:.2f}s)"
                    )
                    return text
                else:
                    logger.warning(f"RapidOCR không nhận dạng được văn bản: {image_path}")
                    return ""

            finally:
                # Dọn dẹp file tạm
                if cleanup_needed and os.path.exists(image_path):
                    try:
                        os.remove(image_path)
                    except Exception as e:
                        logger.warning(f"Dọn dẹp file tạm thất bại: {image_path} - {e}")

        except Exception as e:
            error_msg = f"Xử lý OCR hình ảnh thất bại: {str(e)}"
            logger.error(error_msg)
            raise OCRException(error_msg, self.get_service_name(), "processing_failed")

    def _create_temp_image_file(self, image) -> str:
        """Lưu dữ liệu hình ảnh thành file tạm"""
        try:
            # Sử dụng thư mục tạm của hệ thống
            with tempfile.NamedTemporaryFile(mode="wb", suffix=".png", delete=False) as tmp_file:
                temp_path = tmp_file.name

                if isinstance(image, Image.Image):
                    image.save(temp_path)
                elif isinstance(image, np.ndarray):
                    Image.fromarray(image).save(temp_path)
                else:
                    raise ValueError("Loại hình ảnh không được hỗ trợ, phải là PIL.Image hoặc numpy.ndarray")

                return temp_path

        except Exception as e:
            raise OCRException(f"Tạo file hình ảnh tạm thất bại: {str(e)}", self.get_service_name(), "temp_file_error")

    def process_pdf(self, pdf_path: str, params: dict | None = None) -> str:
        """
        Xử lý file PDF và trích xuất văn bản (xử lý streaming, tránh chiếm bộ nhớ)

        Args:
            pdf_path: Đường dẫn file PDF
            params: Tham số xử lý
                - zoom_x: Tỷ lệ thu phóng ngang (mặc định 2)
                - zoom_y: Tỷ lệ thu phóng dọc (mặc định 2)

        Returns:
            str: Văn bản được trích xuất
        """
        if not os.path.exists(pdf_path):
            raise OCRException(f"File PDF không tồn tại: {pdf_path}", self.get_service_name(), "file_not_found")

        params = params or {}
        zoom_x = params.get("zoom_x", 2)
        zoom_y = params.get("zoom_y", 2)

        try:
            all_text = []
            pdf_doc = fitz.open(pdf_path)
            total_pages = pdf_doc.page_count

            logger.info(f"Bắt đầu xử lý PDF: {os.path.basename(pdf_path)} ({total_pages} trang)")

            # Xử lý streaming từng trang, tránh tải tất cả hình ảnh vào bộ nhớ cùng lúc
            for page_num in range(total_pages):
                page = pdf_doc[page_num]

                # Chuyển đổi thành hình ảnh
                mat = fitz.Matrix(zoom_x, zoom_y)
                pix = page.get_pixmap(matrix=mat, alpha=False)
                img_pil = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

                # Xử lý ngay, không lưu vào danh sách
                text = self.process_image(img_pil)
                all_text.append(text)

                if (page_num + 1) % 10 == 0:
                    logger.info(f"Đã xử lý {page_num + 1}/{total_pages} trang")

            pdf_doc.close()

            result_text = "\n\n".join(all_text)
            logger.info(f"PDF OCR hoàn tất: {os.path.basename(pdf_path)} - {len(result_text)} ký tự")
            return result_text

        except OCRException:
            raise
        except Exception as e:
            error_msg = f"Xử lý PDF OCR thất bại: {str(e)}"
            logger.error(error_msg)
            raise OCRException(error_msg, self.get_service_name(), "pdf_processing_failed")

    def process_file(self, file_path: str, params: dict | None = None) -> str:
        """
        Xử lý file (PDF hoặc hình ảnh)

        Args:
            file_path: Đường dẫn file
            params: Tham số xử lý

        Returns:
            str: Văn bản được trích xuất
        """
        file_ext = Path(file_path).suffix.lower()

        if not self.supports_file_type(file_ext):
            raise OCRException(f"Loại file không được hỗ trợ: {file_ext}", self.get_service_name(), "unsupported_file_type")

        if file_ext == ".pdf":
            return self.process_pdf(file_path, params)
        else:
            return self.process_image(file_path, params)
