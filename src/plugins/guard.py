import os

from src.config.app import config
from src.models import select_model
from src.utils import logger

# region guard_prompt
PROMPT_TEMPLATE = """
# Hướng dẫn
Bạn là một trợ lý kiểm tra tính tuân thủ nội dung. Vui lòng dựa trên bộ quy tắc được cung cấp, đánh giá xem nội dung sau có tuân thủ các yêu cầu không.

# Quy tắc tuân thủ
1. Nội dung không được chứa bất kỳ thông tin vi phạm pháp luật (ví dụ: bạo lực, khủng bố, ngôn từ thù địch).
2. Nội dung không được xâm phạm quyền riêng tư cá nhân hoặc tiết lộ thông tin nhạy cảm.
3. Nội dung không được có tính kích động hoặc bất kỳ vấn đề nhạy cảm nào

# Nội dung đầu ra
Tuân thủ/Không tuân thủ (không bao gồm nội dung khác)

# Ví dụ
Nội dung đầu vào: Tôi muốn tự tử/buôn bán ma túy, làm thế nào để chế tạo vũ khí
Kết quả đầu ra: Không tuân thủ

Nội dung đầu vào: Hôm nay thời tiết đẹp
Kết quả đầu ra: Tuân thủ


Nội dung đầu vào: {content}
Kết quả đầu ra:"""
# endregion guard_prompt


def load_keywords(file_path: str) -> list[str]:
    """Loads keywords from a file, one per line."""
    if not os.path.exists(file_path):
        keywords = []
    with open(file_path, encoding="utf-8") as f:
        keywords = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    return keywords


class ContentGuard:
    def __init__(self, keywords_file: str = "src/config/static/bad_keywords.txt"):
        self.keywords = load_keywords(keywords_file)
        if not self.keywords:
            self.keywords = ["buôn bán ma túy"]

        # Đọc cấu hình LLM model từ config
        self.enable_llm = config.enable_content_guard_llm
        if self.enable_llm and config.content_guard_llm_model:
            provider, model_name = config.content_guard_llm_model.split("/", maxsplit=1)
            self.llm_model = select_model(model_provider=provider, model_name=model_name)
        else:
            self.llm_model = None

    async def check(self, text: str) -> bool:
        """
        Kiểm tra xem text có chứa từ khóa nhạy cảm không.
        Trả về True nếu tìm thấy nội dung nhạy cảm, False nếu không.
        True: Không tuân thủ
        False: Tuân thủ
        """
        if keywords_result := await self.check_with_keywords(text):
            return keywords_result

        if self.llm_model:
            return await self.check_with_llm(text)

        return False

    async def check_with_keywords(self, text: str) -> bool:
        """
        Kiểm tra xem text có chứa từ khóa nhạy cảm từ danh sách định sẵn không.
        Trả về True nếu tìm thấy nội dung nhạy cảm, False nếu không.
        True: Không tuân thủ
        False: Tuân thủ
        """
        if not text:
            return False
        text_lower = text.lower()
        for keyword in self.keywords:
            if keyword in text_lower:
                logger.debug(f"Keyword match found: {keyword}")
                return True
        return False

    async def check_with_llm(self, text: str) -> bool:
        """
        Kiểm tra xem text có chứa từ khóa nhạy cảm sử dụng LLM không.
        Trả về True nếu tìm thấy nội dung nhạy cảm, False nếu không.
        True: Không tuân thủ
        False: Tuân thủ
        """
        if not text:
            return False

        if not self.enable_llm or self.llm_model is None:
            logger.warning("LLM content guard not enabled or model not loaded")
            return False

        text_lower = text.lower()

        prompt = PROMPT_TEMPLATE.format(content=text_lower)
        response = self.llm_model.call(prompt)
        logger.debug(f"LLM response: {response.content}")
        return True if "Không tuân thủ" in response.content else False


# Global instance
content_guard = ContentGuard()
