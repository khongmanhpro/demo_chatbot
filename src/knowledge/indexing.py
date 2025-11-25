import asyncio
import os
import re
import zipfile
from pathlib import Path

from langchain_community.document_loaders import (
    CSVLoader,
    JSONLoader,
    PyPDFLoader,
    TextLoader,
    UnstructuredHTMLLoader,
    UnstructuredMarkdownLoader,
    UnstructuredWordDocumentLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.knowledge.utils import calculate_content_hash
from src.storage.minio import get_minio_client
from src.utils import hashstr, logger

SUPPORTED_FILE_EXTENSIONS: tuple[str, ...] = (
    ".txt",
    ".md",
    ".doc",
    ".docx",
    ".html",
    ".htm",
    ".json",
    ".csv",
    ".xls",
    ".xlsx",
    ".pdf",
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".tiff",
    ".tif",
    ".zip",
)


def is_supported_file_extension(file_name: str | os.PathLike[str]) -> bool:
    """Check whether the given file path has a supported extension."""
    return Path(file_name).suffix.lower() in SUPPORTED_FILE_EXTENSIONS


def _extract_word_text(file_path: Path) -> str:
    """
    Parse Word documents (.doc/.docx) into plain text.

    Try python-docx first for docx files and fall back to the unstructured
    loader so legacy .doc files are still parsed when possible.
    """
    try:
        from docx import Document  # type: ignore

        doc = Document(file_path)
        text = "\n".join(paragraph.text for paragraph in doc.paragraphs).strip()
        if text:
            return text
    except Exception as docx_error:  # noqa: BLE001
        logger.warning(f"python-docx failed to parse {file_path.name}: {docx_error}")

    try:
        loader = UnstructuredWordDocumentLoader(str(file_path))
        docs = loader.load()
        return "\n".join(doc.page_content for doc in docs).strip()
    except Exception as unstructured_error:  # noqa: BLE001
        logger.error(f"Unstructured failed to parse {file_path.name}: {unstructured_error}")
        raise ValueError(f"Không thể phân tích tài liệu Word: {file_path.name}") from unstructured_error


def chunk_with_parser(file_path, params=None):
    """
    Sử dụng file parser để chia file thành các khối có kích thước cố định

    Args:
        file_path: Đường dẫn file
        params: Tham số
    """
    params = params or {}
    chunk_size = int(params.get("chunk_size", 500))
    chunk_overlap = int(params.get("chunk_overlap", 100))

    file_type = Path(file_path).suffix.lower()

    # Chọn loader phù hợp
    if file_type in [".txt"]:
        loader = TextLoader(file_path)

    elif file_type in [".md"]:
        loader = UnstructuredMarkdownLoader(file_path)

    elif file_type in [".docx", ".doc"]:
        loader = UnstructuredWordDocumentLoader(file_path)

    elif file_type in [".html", ".htm"]:
        loader = UnstructuredHTMLLoader(file_path)

    elif file_type in [".json"]:
        loader = JSONLoader(file_path, jq_schema=".")

    elif file_type in [".csv"]:
        loader = CSVLoader(file_path)

    else:
        raise ValueError(f"Loại file không được hỗ trợ: {file_type}")

    # Tải tài liệu
    docs = loader.load()

    # Tạo text splitter
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ".", " ", ""],
    )

    # Chia tài liệu
    nodes = text_splitter.split_documents(docs)

    # Thêm thông tin số thứ tự vào metadata
    for i, node in enumerate(nodes):
        if node.metadata is None:
            node.metadata = {}
        node.metadata["chunk_idx"] = i

    return nodes


def chunk_text(text, params=None):
    """
    Chia văn bản thành các khối có kích thước cố định
    """
    params = params or {}
    chunk_size = int(params.get("chunk_size", 500))
    chunk_overlap = int(params.get("chunk_overlap", 100))

    # Tạo text splitter
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap, separators=["\n\n", "\n", ".", " ", ""]
    )

    # Chia tài liệu
    nodes = text_splitter.split_text(text)

    # Thêm thông tin số thứ tự vào metadata
    nodes = [{"text": node, "metadata": {"chunk_idx": i}} for i, node in enumerate(nodes)]
    return nodes


def chunk(text_or_path, params=None):
    raise NotImplementedError("chunk is deprecated, use chunk_with_parser or chunk_text instead")


def pdfreader(file_path, params=None):
    """Đọc file PDF và trả về văn bản text"""
    if isinstance(file_path, str):
        file_path = Path(file_path)

    assert file_path.exists(), "File not found"
    assert file_path.suffix.lower() == ".pdf", "File format not supported"

    # Sử dụng PDF loader của LangChain
    loader = PyPDFLoader(str(file_path))
    docs = loader.load()

    # Nối đơn giản rồi trả về văn bản thuần
    text = "\n\n".join([d.page_content for d in docs])
    return text


def plainreader(file_path):
    """Đọc file văn bản thông thường và trả về văn bản text"""
    assert os.path.exists(file_path), "File not found"

    # Sử dụng text loader của LangChain
    loader = TextLoader(str(file_path))
    docs = loader.load()
    text = "\n\n".join([d.page_content for d in docs])
    return text


def parse_pdf(file, params=None):
    """
    Phân tích file PDF, hỗ trợ nhiều cách OCR

    Args:
        file: Đường dẫn file PDF
        params: Từ điển tham số, chứa cài đặt enable_ocr

    Returns:
        str: Văn bản được phân tích

    Raises:
        DocumentProcessorException: Ném ra khi xử lý thất bại
    """
    from src.plugins.document_processor_base import DocumentProcessorException
    from src.plugins.document_processor_factory import DocumentProcessorFactory

    params = params or {}
    opt_ocr = params.get("enable_ocr", "disable")

    if opt_ocr == "disable":
        return pdfreader(file, params=params)

    try:
        return DocumentProcessorFactory.process_file(opt_ocr, file, params)

    except DocumentProcessorException as e:
        logger.error(f"Xử lý tài liệu thất bại: {e.service_name} - {str(e)}")
        raise
    except Exception as e:
        logger.error(f"Phân tích PDF thất bại: {str(e)}")
        raise DocumentProcessorException(f"Phân tích PDF thất bại: {str(e)}", opt_ocr, "parsing_failed")


def parse_image(file, params=None):
    """
    Phân tích file hình ảnh, hỗ trợ nhiều cách OCR

    Args:
        file: Đường dẫn file hình ảnh
        params: Từ điển tham số, chứa cài đặt enable_ocr

    Returns:
        str: Văn bản được phân tích

    Raises:
        DocumentProcessorException: Ném ra khi xử lý thất bại
        ValueError: Ném ra khi file hình ảnh bị vô hiệu hóa OCR
    """
    from src.plugins.document_processor_base import DocumentProcessorException
    from src.plugins.document_processor_factory import DocumentProcessorFactory

    params = params or {}
    opt_ocr = params.get("enable_ocr", "disable")

    # File hình ảnh phải sử dụng OCR, không thể vô hiệu hóa
    if opt_ocr == "disable":
        raise ValueError(
            "File hình ảnh phải bật OCR để trích xuất nội dung văn bản. "
            "Vui lòng chọn phương thức OCR (onnx_rapid_ocr/mineru_ocr/mineru_official/paddlex_ocr) hoặc xóa file này."
        )

    try:
        return DocumentProcessorFactory.process_file(opt_ocr, file, params)

    except DocumentProcessorException as e:
        logger.error(f"Xử lý hình ảnh thất bại: {e.service_name} - {str(e)}")
        raise
    except Exception as e:
        logger.error(f"Phân tích hình ảnh thất bại: {str(e)}")
        raise DocumentProcessorException(f"Phân tích hình ảnh thất bại: {str(e)}", opt_ocr, "parsing_failed")


async def parse_pdf_async(file, params=None):
    return await asyncio.to_thread(parse_pdf, file, params=params)


async def parse_image_async(file, params=None):
    return await asyncio.to_thread(parse_image, file, params=params)


async def process_file_to_markdown(file_path: str, params: dict | None = None) -> str:
    """
    Chuyển đổi các loại file khác nhau sang định dạng markdown

    Args:
        file_path: Đường dẫn file
        params: Tham số xử lý, đối với file ZIP cần chứa db_id

    Returns:
        Nội dung định dạng markdown

    Note:
        Đối với file ZIP, sẽ lưu kết quả xử lý vào params để bên gọi sử dụng:
        - params['_zip_images_info']: Danh sách thông tin hình ảnh
        - params['_zip_content_hash']: Giá trị hash nội dung
    """
    file_path_obj = Path(file_path)
    file_ext = file_path_obj.suffix.lower()

    if file_ext == ".pdf":
        # Sử dụng OCR để xử lý PDF
        text = await parse_pdf_async(str(file_path_obj), params=params)
        return f"# {file_path_obj.name}\n\n{text}"

    elif file_ext in [".txt", ".md"]:
        # Đọc trực tiếp file văn bản
        with open(file_path_obj, encoding="utf-8") as f:
            content = f.read()
        return f"# {file_path_obj.name}\n\n{content}"

    elif file_ext in [".doc", ".docx"]:
        # Xử lý tài liệu Word
        text = _extract_word_text(file_path_obj)
        return f"# {file_path_obj.name}\n\n{text}"

    elif file_ext in [".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"]:
        # Sử dụng OCR để xử lý hình ảnh
        text = await parse_image_async(str(file_path_obj), params=params)
        return f"# {file_path_obj.name}\n\n{text}"

    elif file_ext in [".html", ".htm"]:
        # Sử dụng BeautifulSoup để xử lý file HTML
        from markdownify import markdownify as md

        with open(file_path_obj, encoding="utf-8") as f:
            content = f.read()
        text = md(content, heading_style="ATX")
        return f"# {file_path_obj.name}\n\n{text}"

    elif file_ext == ".csv":
        # Xử lý file CSV
        import pandas as pd

        df = pd.read_csv(file_path_obj)
        # Kết hợp mỗi dòng dữ liệu với header thành bảng độc lập
        markdown_content = f"# {file_path_obj.name}\n\n"

        for index, row in df.iterrows():
            # Tạo bảng nhỏ chứa header và dòng hiện tại
            row_df = pd.DataFrame([row], columns=df.columns)
            markdown_table = row_df.to_markdown(index=False)
            markdown_content += f"{markdown_table}\n\n"

        return markdown_content.strip()

    elif file_ext in [".xls", ".xlsx"]:
        # Xử lý file Excel
        import pandas as pd

        # Đọc tất cả các sheet
        excel_file = pd.ExcelFile(file_path_obj)
        markdown_content = f"# {file_path_obj.name}\n\n"

        for sheet_name in excel_file.sheet_names:
            df = pd.read_excel(file_path_obj, sheet_name=sheet_name)
            markdown_content += f"## {sheet_name}\n\n"

            # Kết hợp mỗi dòng dữ liệu với header thành bảng độc lập
            for index, row in df.iterrows():
                # Tạo bảng nhỏ chứa header và dòng hiện tại
                row_df = pd.DataFrame([row], columns=df.columns)
                markdown_table = row_df.to_markdown(index=False)
                markdown_content += f"{markdown_table}\n\n"

        return markdown_content.strip()

    elif file_ext == ".json":
        # Xử lý file JSON
        import json

        with open(file_path_obj, encoding="utf-8") as f:
            data = json.load(f)
        # Định dạng dữ liệu JSON thành code block markdown
        json_str = json.dumps(data, ensure_ascii=False, indent=2)
        return f"# {file_path_obj.name}\n\n```json\n{json_str}\n```"

    elif file_ext == ".zip":
        if not params or "db_id" not in params:
            raise ValueError("Xử lý file ZIP cần cung cấp tham số db_id trong params")

        result = await asyncio.to_thread(_process_zip_file, str(file_path_obj), params["db_id"])

        # Lưu kết quả xử lý vào params để bên gọi sử dụng
        params["_zip_images_info"] = result["images_info"]
        params["_zip_content_hash"] = result["content_hash"]

        return result["markdown_content"]

    else:
        # Thử đọc như file văn bản
        raise ValueError(f"Unsupported file type: {file_ext}")


def _process_zip_file(zip_path: str, db_id: str) -> dict:
    """
    Xử lý file ZIP, trích xuất nội dung markdown và hình ảnh (hàm nội bộ)

    Args:
        zip_path: Đường dẫn file ZIP
        db_id: ID database

    Returns:
        dict: {
            "markdown_content": str,      # Nội dung markdown
            "content_hash": str,         # Giá trị hash nội dung
            "images_info": list[dict]    # Danh sách thông tin hình ảnh
        }

    Raises:
        FileNotFoundError: File ZIP không tồn tại
        ValueError: Định dạng file ZIP sai hoặc nội dung không đáp ứng yêu cầu
    """
    # 1. Kiểm tra an toàn
    if not os.path.exists(zip_path):
        raise FileNotFoundError(f"File ZIP không tồn tại: {zip_path}")

    # 2. Giải nén ZIP và trích xuất nội dung
    with zipfile.ZipFile(zip_path, "r") as zf:
        # Kiểm tra an toàn: Ngăn chặn tấn công path traversal
        for name in zf.namelist():
            if name.startswith("/") or name.startswith("\\"):
                raise ValueError(f"ZIP chứa đường dẫn không an toàn: {name}")
            if ".." in Path(name).parts:
                raise ValueError(f"Đường dẫn ZIP chứa tham chiếu lên cấp trên: {name}")

        # Tìm file markdown
        md_files = [n for n in zf.namelist() if n.lower().endswith(".md")]
        if not md_files:
            raise ValueError("Không tìm thấy file .md trong file nén")

        # Ưu tiên sử dụng full.md, nếu không thì dùng file md đầu tiên
        md_file = next((n for n in md_files if Path(n).name == "full.md"), md_files[0])

        # Đọc nội dung markdown
        with zf.open(md_file) as f:
            markdown_content = f.read().decode("utf-8")

        # 3. Xử lý hình ảnh
        images_info = []
        images_dir = _find_images_directory(zf, md_file)

        if images_dir:
            images_info = _process_images(zf, images_dir, db_id, md_file)
            markdown_content = _replace_image_links(markdown_content, images_info)

    # 4. Tạo kết quả
    content_hash = calculate_content_hash(markdown_content.encode("utf-8"))

    return {
        "markdown_content": markdown_content,
        "content_hash": content_hash,
        "images_info": images_info,
    }


def _find_images_directory(zip_file: zipfile.ZipFile, md_file_path: str) -> str | None:
    """Tìm thư mục images"""
    md_parent = Path(md_file_path).parent

    # Các thư mục ứng viên
    candidates = []
    if str(md_parent) != ".":
        candidates.extend([str(md_parent / "images"), str(md_parent.parent / "images")])
    candidates.append("images")

    # Tìm thư mục tồn tại
    for cand in candidates:
        cand_clean = cand.rstrip("/")
        if any(n.startswith(cand_clean + "/") for n in zip_file.namelist()):
            return cand_clean

    return None


def _process_images(zip_file: zipfile.ZipFile, images_dir: str, db_id: str, md_file_path: str) -> list[dict]:
    """Xử lý hình ảnh: Tải lên MinIO và trả về thông tin"""
    # Các định dạng hình ảnh được hỗ trợ
    SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
    CONTENT_TYPE_MAP = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
    }

    images = []
    image_names = [n for n in zip_file.namelist() if n.startswith(images_dir + "/")]

    # Tải hình ảnh lên MinIO
    minio_client = get_minio_client()
    bucket_name = "kb-images"
    minio_client.ensure_bucket_exists(bucket_name)

    file_id = hashstr(Path(md_file_path).name, length=16)

    for img_name in image_names:
        suffix = Path(img_name).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            continue

        try:
            # Đọc dữ liệu hình ảnh
            with zip_file.open(img_name) as f:
                data = f.read()

            # Tải lên MinIO
            object_name = f"{db_id}/{file_id}/images/{Path(img_name).name}"
            content_type = CONTENT_TYPE_MAP.get(suffix, "image/jpeg")

            result = minio_client.upload_file(
                bucket_name=bucket_name,
                object_name=object_name,
                data=data,
                content_type=content_type,
            )

            # Ghi lại thông tin hình ảnh
            img_info = {"name": Path(img_name).name, "url": result.url, "path": f"images/{Path(img_name).name}"}
            images.append(img_info)

            logger.debug(f"Hình ảnh tải lên thành công: {Path(img_name).name} -> {result.url}")

        except Exception as e:
            logger.error(f"Tải lên hình ảnh thất bại {Path(img_name).name}: {e}")
            continue

    return images


def _replace_image_links(markdown_content: str, images: list[dict]) -> str:
    """Thay thế link hình ảnh trong markdown bằng URL MinIO"""
    if not images:
        return markdown_content

    # Xây dựng mapping đường dẫn
    image_map = {}
    for img in images:
        path = img["path"]
        url = img["url"]
        image_map[path] = url
        image_map[f"/{path}"] = url
        image_map[img["name"]] = url

    def replace_link(match):
        alt_text = match.group(1) or ""
        img_path = match.group(2)

        # Thử khớp các định dạng đường dẫn khác nhau
        for pattern, url in image_map.items():
            if img_path.endswith(pattern) or img_path == pattern:
                return f"![{alt_text}]({url})"

        # Thử khớp tên file
        filename = os.path.basename(img_path)
        if filename in image_map:
            return f"![{alt_text}]({image_map[filename]})"

        return match.group(0)

    # Sử dụng regex để thay thế link hình ảnh
    pattern = r"!\[([^\]]*)\]\(([^)]+)\)"
    return re.sub(pattern, replace_link, markdown_content)


async def process_url_to_markdown(url: str, params: dict | None = None) -> str:
    """
    Chuyển đổi URL sang định dạng markdown

    Args:
        url: Địa chỉ URL
        params: Tham số xử lý

    Returns:
        Nội dung định dạng markdown
    """
    import requests
    from bs4 import BeautifulSoup

    try:
        response = requests.get(url, timeout=30)
        soup = BeautifulSoup(response.content, "html.parser")
        text_content = soup.get_text()
        return f"# {url}\n\n{text_content}"
    except Exception as e:
        logger.error(f"Failed to process URL {url}: {e}")
        return f"# {url}\n\nFailed to process URL: {e}"
