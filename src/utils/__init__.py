import hashlib
import os
import time

from src.utils.logging_config import logger


def is_text_pdf(pdf_path):
    import fitz

    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    if total_pages == 0:
        return False

    text_pages = 0
    for page_num in range(total_pages):
        page = doc.load_page(page_num)
        text = page.get_text()
        if text.strip():  # Kiểm tra xem có nội dung text không
            text_pages += 1

    # Tính tỷ lệ trang có nội dung text
    text_ratio = text_pages / total_pages
    # Nếu hơn 50% trang có nội dung text, thì coi là PDF text
    return text_ratio > 0.5


def hashstr(input_string, length=None, with_salt=False):
    """Tạo hash của chuỗi
    Args:
        input_string: Chuỗi đầu vào
        length: Độ dài cắt, mặc định là None, nghĩa là không cắt
        with_salt: Có thêm salt không, mặc định là False
    """
    try:
        # Thử encode trực tiếp
        encoded_string = str(input_string).encode("utf-8")
    except UnicodeEncodeError:
        # Nếu encode thất bại, thay thế các ký tự không hợp lệ
        encoded_string = str(input_string).encode("utf-8", errors="replace")

    if with_salt:
        salt = str(time.time())
        encoded_string = (encoded_string.decode("utf-8") + salt).encode("utf-8")

    hash = hashlib.md5(encoded_string).hexdigest()
    if length:
        return hash[:length]
    return hash


def get_docker_safe_url(base_url):
    if not base_url:
        return base_url

    if os.getenv("RUNNING_IN_DOCKER") == "true":
        # Thay thế tất cả các dạng địa chỉ local có thể có
        base_url = base_url.replace("http://localhost", "http://host.docker.internal")
        base_url = base_url.replace("http://127.0.0.1", "http://host.docker.internal")
        logger.info(f"Running in docker, using {base_url} as base url")
    return base_url
