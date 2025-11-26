import hashlib
import os
import time
from pathlib import Path

from langchain_text_splitters import MarkdownTextSplitter

from src import config
from src.utils import hashstr, logger
from src.utils.datetime_utils import utc_isoformat


def validate_file_path(file_path: str, db_id: str = None) -> str:
    """
    Xác thực tính an toàn của đường dẫn file, ngăn chặn tấn công path traversal

    Args:
        file_path: Đường dẫn file cần xác thực
        db_id: ID database, dùng để lấy thư mục upload cụ thể của knowledge base

    Returns:
        str: Đường dẫn an toàn đã được chuẩn hóa

    Raises:
        ValueError: Nếu đường dẫn không an toàn
    """
    try:
        # Chuẩn hóa đường dẫn
        normalized_path = os.path.abspath(os.path.realpath(file_path))

        # Lấy các thư mục gốc được phép
        from src.knowledge import knowledge_base

        allowed_dirs = [
            os.path.abspath(os.path.realpath(config.save_dir)),
        ]

        # Nếu chỉ định db_id, thêm thư mục upload cụ thể của knowledge base
        if db_id:
            try:
                allowed_dirs.append(os.path.abspath(os.path.realpath(knowledge_base.get_db_upload_path(db_id))))
            except Exception:
                # Nếu không thể lấy đường dẫn db, sử dụng thư mục upload chung
                allowed_dirs.append(
                    os.path.abspath(os.path.realpath(os.path.join(config.save_dir, "database", "uploads")))
                )

        # Kiểm tra đường dẫn có nằm trong thư mục được phép không
        is_safe = False
        for allowed_dir in allowed_dirs:
            try:
                if normalized_path.startswith(allowed_dir):
                    is_safe = True
                    break
            except Exception:
                continue

        if not is_safe:
            logger.warning(f"Path traversal attempt detected: {file_path} (normalized: {normalized_path})")
            raise ValueError(f"Access denied: Invalid file path: {file_path}")

        return normalized_path

    except Exception as e:
        logger.error(f"Path validation failed for {file_path}: {e}")
        raise ValueError(f"Invalid file path: {file_path}")


def split_text_into_chunks(text: str, file_id: str, filename: str, params: dict = {}) -> list[dict]:
    """
    Chia văn bản thành các chunk, sử dụng MarkdownTextSplitter của LangChain để chia thông minh
    """
    chunks = []
    chunk_size = params.get("chunk_size", 1000)
    chunk_overlap = params.get("chunk_overlap", 200)

    # Sử dụng MarkdownTextSplitter để chia thông minh
    # MarkdownTextSplitter sẽ cố gắng chia dọc theo các tiêu đề định dạng Markdown
    text_splitter = MarkdownTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    text_chunks = text_splitter.split_text(text)

    # Chuyển đổi sang định dạng chuẩn
    for chunk_index, chunk_content in enumerate(text_chunks):
        if chunk_content.strip():  # Bỏ qua chunk rỗng
            chunks.append(
                {
                    "id": f"{file_id}_chunk_{chunk_index}",
                    "content": chunk_content.strip(),
                    "file_id": file_id,
                    "filename": filename,
                    "chunk_index": chunk_index,
                    "source": filename,
                    "chunk_id": f"{file_id}_chunk_{chunk_index}",
                }
            )

    logger.debug(f"Successfully split text into {len(chunks)} chunks using MarkdownTextSplitter")
    return chunks


def calculate_content_hash(data: bytes | bytearray | str | os.PathLike[str] | Path) -> str:
    """
    Tính giá trị hash SHA-256 của nội dung file.

    Args:
        data: Dữ liệu binary của nội dung file hoặc đường dẫn file

    Returns:
        str: Giá trị hash dạng hex
    """
    sha256 = hashlib.sha256()

    if isinstance(data, (bytes, bytearray)):
        sha256.update(data)
        return sha256.hexdigest()

    if isinstance(data, (str, os.PathLike, Path)):
        path = Path(data)
        with path.open("rb") as file_handle:
            for chunk in iter(lambda: file_handle.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    raise TypeError(f"Unsupported data type for hashing: {type(data)!r}")


def prepare_item_metadata(item: str, content_type: str, db_id: str, params: dict | None = None) -> dict:
    """
    Chuẩn bị metadata cho file hoặc URL

    Args:
        item: Đường dẫn file hoặc URL
        content_type: Loại nội dung ("file" hoặc "url")
        db_id: ID database
        params: Tham số xử lý, tùy chọn
    """
    if content_type == "file":
        file_path = Path(item)
        file_id = f"file_{hashstr(str(file_path) + str(time.time()), 6)}"
        file_type = file_path.suffix.lower().replace(".", "")
        filename = file_path.name
        item_path = os.path.relpath(file_path, Path.cwd())
        content_hash = None
        try:
            if file_path.exists():
                content_hash = calculate_content_hash(file_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning(f"Failed to calculate content hash for {file_path}: {exc}")
    else:  # URL
        file_id = f"url_{hashstr(item + str(time.time()), 6)}"
        file_type = "url"
        filename = f"webpage_{hashstr(item, 6)}.md"
        item_path = item
        content_hash = None

    metadata = {
        "database_id": db_id,
        "filename": filename,
        "path": item_path,
        "file_type": file_type,
        "status": "processing",
        "created_at": utc_isoformat(),
        "file_id": file_id,
        "content_hash": content_hash,
    }

    # Lưu tham số xử lý vào metadata
    if params:
        metadata["processing_params"] = params.copy()

    return metadata


def split_text_into_qa_chunks(
    text: str, file_id: str, filename: str, qa_separator: None | str = None, params: dict = {}
) -> list[dict]:
    """
    Chia văn bản thành các chunk theo cặp QA, sử dụng CharacterTextSplitter của LangChain để chia"""
    qa_separator = qa_separator or "\n\n"
    text_chunks = text.split(qa_separator)

    # Chuyển đổi sang định dạng chuẩn
    chunks = []
    for chunk_index, chunk_content in enumerate(text_chunks):
        if chunk_content.strip():  # Bỏ qua chunk rỗng
            chunk_content = chunk_content.strip()[:4096]
            chunks.append(
                {
                    "id": f"{file_id}_qa_chunk_{chunk_index}",
                    "content": chunk_content.strip(),
                    "file_id": file_id,
                    "filename": filename,
                    "chunk_index": chunk_index,
                    "source": filename,
                    "chunk_id": f"{file_id}_qa_chunk_{chunk_index}",
                    "chunk_type": "qa",  # Đánh dấu là chunk loại QA
                }
            )

    logger.debug(f"QA chunks: {chunks[0]}")
    logger.debug(
        f"Successfully split QA text into {len(chunks)} chunks using CharacterTextSplitter with `{qa_separator=}`"
    )
    return chunks


def merge_processing_params(metadata_params: dict | None, request_params: dict | None) -> dict:
    """
    Hợp nhất tham số xử lý: ưu tiên sử dụng tham số request, thiếu thì dùng tham số trong metadata

    Args:
        metadata_params: Tham số được lưu trong metadata
        request_params: Tham số được cung cấp trong request

    Returns:
        dict: Tham số đã được hợp nhất
    """
    merged_params = {}

    # Trước tiên sử dụng tham số trong metadata làm giá trị mặc định
    if metadata_params:
        merged_params.update(metadata_params)

    # Sau đó sử dụng tham số request để ghi đè (nếu được cung cấp)
    if request_params:
        merged_params.update(request_params)

    logger.debug(f"Merged processing params: {metadata_params=}, {request_params=}, {merged_params=}")
    return merged_params


def get_embedding_config(embed_info: dict) -> dict:
    """
    Lấy cấu hình embedding model

    Args:
        embed_info: Dictionary thông tin embedding

    Returns:
        dict: Cấu hình embedding đã được chuẩn hóa
    """
    config_dict = {}

    try:
        if embed_info:
            # Xử lý trường hợp embed_info có thể là dictionary hoặc object EmbedModelInfo
            if hasattr(embed_info, "name"):
                # Object EmbedModelInfo
                config_dict["model"] = embed_info.name
                config_dict["api_key"] = os.getenv(embed_info.api_key) or embed_info.api_key
                config_dict["base_url"] = os.getenv(embed_info.base_url) or embed_info.base_url
                config_dict["dimension"] = embed_info.dimension
            else:
                # Dạng dictionary
                config_dict["model"] = embed_info["name"]
                config_dict["api_key"] = os.getenv(embed_info["api_key"]) or embed_info["api_key"]
                config_dict["base_url"] = os.getenv(embed_info["base_url"]) or embed_info["base_url"]
                config_dict["dimension"] = embed_info.get("dimension", 1024)
        else:
            from src.models import select_embedding_model

            default_model = select_embedding_model(config.embed_model)
            config_dict["model"] = default_model.model
            config_dict["api_key"] = default_model.api_key
            config_dict["base_url"] = default_model.base_url
            config_dict["dimension"] = getattr(default_model, "dimension", 1024)

    except Exception as e:
        logger.error(f"Error in get_embedding_config: {e}, {embed_info}")
        raise ValueError(f"Error in get_embedding_config: {e}")

    logger.debug(f"Embedding config: {config_dict}")
    return config_dict
