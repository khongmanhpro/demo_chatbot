"""
Module công cụ xử lý hình ảnh
Hỗ trợ chuyển đổi định dạng hình ảnh, nén, tạo thumbnail, v.v.
"""

import base64
import io

from PIL import ExifTags, Image

from src.utils import logger


class ImageProcessor:
    """Lớp xử lý hình ảnh"""

    # Các định dạng hình ảnh được hỗ trợ
    SUPPORTED_FORMATS = {"JPEG", "PNG", "WebP", "GIF", "BMP"}

    # Kích thước file tối đa (5MB)
    MAX_FILE_SIZE = 5 * 1024 * 1024

    # Kích thước thumbnail
    THUMBNAIL_SIZE = (200, 200)

    def process_image(self, image_data: bytes, original_filename: str = "") -> dict:
        """
        Xử lý hình ảnh đã upload

        Args:
            image_data: Dữ liệu binary của hình ảnh
            original_filename: Tên file gốc

        Returns:
            dict: Dictionary chứa kết quả xử lý
        """
        try:
            # Xác thực định dạng hình ảnh
            img_format, _ = self._validate_image_format(image_data)
            if img_format not in self.SUPPORTED_FORMATS:
                raise ValueError(f"Định dạng hình ảnh không được hỗ trợ: {img_format}")

            # Load hình ảnh
            with Image.open(io.BytesIO(image_data)) as img:
                # Xử lý thông tin hướng EXIF
                img = self._fix_image_orientation(img)

                # Tạo thumbnail
                thumbnail_data = self._generate_thumbnail(img)

                # Nén hình ảnh chính (nếu cần)
                processed_data, final_format = self._compress_image(img, img_format)

                # Chuyển đổi sang base64
                base64_data = base64.b64encode(processed_data).decode("utf-8")
                base64_thumbnail = base64.b64encode(thumbnail_data).decode("utf-8")

                # Lấy thông tin hình ảnh
                width, height = img.size
                mime_type = f"image/{final_format.lower()}"

                return {
                    "success": True,
                    "image_content": base64_data,
                    "thumbnail_content": base64_thumbnail,
                    "width": width,
                    "height": height,
                    "format": final_format,
                    "mime_type": mime_type,
                    "size_bytes": len(processed_data),
                    "original_filename": original_filename,
                }

        except Exception as e:
            logger.error(f"Xử lý hình ảnh thất bại: {str(e)}")
            return {"success": False, "error": str(e)}

    def _validate_image_format(self, image_data: bytes) -> tuple[str, str]:
        """Xác thực định dạng hình ảnh và trả về thông tin định dạng"""
        try:
            with Image.open(io.BytesIO(image_data)) as img:
                return img.format, img.mode
        except Exception as e:
            raise ValueError(f"Định dạng hình ảnh không hợp lệ: {str(e)}")

    def _fix_image_orientation(self, img: Image.Image) -> Image.Image:
        """Sửa hướng hình ảnh dựa trên thông tin EXIF"""
        try:
            if hasattr(img, "_getexif"):
                exif = img._getexif()
                if exif is not None:
                    for tag, value in exif.items():
                        if tag in ExifTags.TAGS and ExifTags.TAGS[tag] == "Orientation":
                            if value == 3:
                                img = img.rotate(180, expand=True)
                            elif value == 6:
                                img = img.rotate(270, expand=True)
                            elif value == 8:
                                img = img.rotate(90, expand=True)
                            break
        except Exception as e:
            logger.warning(f"Sửa hướng hình ảnh thất bại, sử dụng hướng gốc: {str(e)}")

        return img

    def _generate_thumbnail(self, img: Image.Image) -> bytes:
        """Tạo thumbnail"""
        try:
            # Tạo bản sao để tránh sửa đổi hình ảnh gốc
            thumbnail = img.copy()

            # Chuyển đổi sang chế độ RGB (xử lý các định dạng RGBA, v.v.)
            if thumbnail.mode != "RGB":
                thumbnail = thumbnail.convert("RGB")

            # Tạo thumbnail, giữ tỷ lệ khung hình
            thumbnail.thumbnail(self.THUMBNAIL_SIZE, Image.Resampling.LANCZOS)

            # Chuyển đổi sang định dạng JPEG
            with io.BytesIO() as output:
                thumbnail.save(output, format="JPEG", quality=85, optimize=True)
                return output.getvalue()

        except Exception as e:
            logger.error(f"Tạo thumbnail thất bại: {str(e)}")
            # Nếu tạo thumbnail thất bại, trả về một hình ảnh trong suốt 1x1
            with io.BytesIO() as output:
                empty_img = Image.new("RGB", (1, 1), color="white")
                empty_img.save(output, format="JPEG", quality=85)
                return output.getvalue()

    def _compress_image(self, img: Image.Image, original_format: str) -> tuple[bytes, str]:
        """
        Nén hình ảnh, nếu vượt quá giới hạn kích thước

        Args:
            img: Đối tượng PIL Image
            original_format: Định dạng gốc

        Returns:
            Tuple[bytes, str]: (Dữ liệu hình ảnh đã nén, Định dạng cuối cùng)
        """
        # Tạo bản sao
        processed_img = img.copy()

        # Chuyển đổi sang chế độ RGB (nếu cần)
        if processed_img.mode in ("RGBA", "LA", "P"):
            processed_img = processed_img.convert("RGB")

        # Cố gắng giữ định dạng gốc, nhưng ưu tiên sử dụng JPEG (nén tốt hơn)
        target_format = "JPEG" if original_format != "PNG" else "PNG"

        # Thiết lập chất lượng ban đầu
        quality = 85

        with io.BytesIO() as output:
            # Lưu lần đầu để kiểm tra kích thước
            processed_img.save(output, format=target_format, quality=quality, optimize=True)
            compressed_data = output.getvalue()

            # Nếu kích thước file phù hợp, trả về trực tiếp
            if len(compressed_data) <= self.MAX_FILE_SIZE:
                return compressed_data, target_format

            # Nếu file quá lớn, giảm chất lượng từng bước
            while len(compressed_data) > self.MAX_FILE_SIZE and quality > 10:
                quality -= 10
                output.seek(0)
                output.truncate(0)
                processed_img.save(output, format=target_format, quality=quality, optimize=True)
                compressed_data = output.getvalue()

            # Nếu chất lượng giảm xuống mức tối thiểu vẫn quá lớn, thử giảm kích thước
            if len(compressed_data) > self.MAX_FILE_SIZE:
                # Giảm kích thước từng bước
                scale_factor = 0.9
                while len(compressed_data) > self.MAX_FILE_SIZE and scale_factor > 0.3:
                    new_width = int(processed_img.width * scale_factor)
                    new_height = int(processed_img.height * scale_factor)
                    resized_img = processed_img.resize((new_width, new_height), Image.Resampling.LANCZOS)

                    output.seek(0)
                    output.truncate(0)
                    resized_img.save(output, format=target_format, quality=85, optimize=True)
                    compressed_data = output.getvalue()

                    scale_factor -= 0.1

            return compressed_data, target_format


# Instance toàn cục
image_processor = ImageProcessor()


def process_uploaded_image(image_data: bytes, filename: str = "") -> dict:
    """
    Xử lý hình ảnh đã upload (hàm tiện ích)

    Args:
        image_data: Dữ liệu binary của hình ảnh
        filename: Tên file

    Returns:
        dict: Kết quả xử lý
    """
    return image_processor.process_image(image_data, filename)
