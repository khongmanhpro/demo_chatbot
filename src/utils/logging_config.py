import os

from loguru import logger as loguru_logger

from src.utils.datetime_utils import shanghai_now

SAVE_DIR = os.getenv("SAVE_DIR") or "saves"
DATETIME = shanghai_now().strftime("%Y-%m-%d")
LOG_FILE = f"{SAVE_DIR}/logs/yuxi-{DATETIME}.log"


def setup_logger(name, level="DEBUG", console=True):
    """Thiết lập logger sử dụng loguru"""
    os.makedirs(f"{SAVE_DIR}/logs", exist_ok=True)  # Tạo thư mục logs

    # Xóa handler mặc định
    loguru_logger.remove()

    # Thêm file log (không màu)
    loguru_logger.add(
        LOG_FILE,
        level=level,
        format="{time:YYYY-MM-DD HH:mm:ss} - {level} - {file}:{line} - {message}",
        encoding="utf-8",
        rotation="10 MB",  # Rotate khi file đạt 10MB
        retention="30 days",  # Giữ logs trong 30 ngày
        compression="zip",  # Nén các file log cũ
    )

    # Thêm console log (có màu)
    if console:
        loguru_logger.add(
            lambda msg: print(msg, end=""),
            level=level,
            format=(
                "<green>{time:MM-DD HH:mm:ss}</green> "
                "<level>{level}</level> "
                "<cyan>{file}:{line}</cyan>: "
                "<level>{message}</level>"
            ),
            colorize=True,
        )

    return loguru_logger


# Thiết lập root logger
logger = setup_logger("Yuxi")

__all__ = ["logger"]

# If you want to disable logging from external libraries
# logging.getLogger('some_external_library').setLevel(logging.CRITICAL)
