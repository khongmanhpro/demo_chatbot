import json
import os
import shutil
import tempfile
from abc import ABC, abstractmethod
from typing import Any

from src.utils import logger
from src.utils.datetime_utils import coerce_any_to_utc_datetime, utc_isoformat


from src.utils.exceptions import (
    KnowledgeBaseException,
    KnowledgeBaseNotFoundError,
    DocumentProcessingError,
    is_recoverable_error,
)
# Alias for backward compatibility
KBNotFoundError = KnowledgeBaseNotFoundError
KBOperationError = KnowledgeBaseException  # Map to generic KB exception or specific one

from src.utils.retry import retry_with_backoff, ExponentialBackoff




class KnowledgeBase(ABC):
    """Lớp cơ bản trừu tượng cho knowledge base, định nghĩa giao diện thống nhất"""

    # Hàng đợi xử lý cấp class, theo dõi tất cả các file đang được xử lý
    _processing_files = set()
    _processing_lock = None

    def __init__(self, work_dir: str):
        """
        Khởi tạo knowledge base

        Args:
            work_dir: Thư mục làm việc
        """
        import threading

        self.work_dir = work_dir
        self.databases_meta: dict[str, dict] = {}
        self.files_meta: dict[str, dict] = {}

        # Khởi tạo lock cấp class
        if KnowledgeBase._processing_lock is None:
            KnowledgeBase._processing_lock = threading.Lock()

        os.makedirs(work_dir, exist_ok=True)

        # Tự động tải metadata
        self._load_metadata()
        self._normalize_metadata_state()

    @staticmethod
    def _normalize_timestamp(value: Any) -> str | None:
        """Convert persisted timestamps to a normalized UTC ISO string."""
        try:
            dt_value = coerce_any_to_utc_datetime(value)
        except (TypeError, ValueError) as exc:  # noqa: BLE001
            logger.warning(f"Invalid timestamp encountered: {value!r} ({exc})")
            return None

        if not dt_value:
            return None
        return utc_isoformat(dt_value)

    def _normalize_metadata_state(self) -> None:
        """Ensure in-memory metadata uses normalized timestamp formats."""
        for meta in self.databases_meta.values():
            if "created_at" in meta:
                normalized = self._normalize_timestamp(meta.get("created_at"))
                if normalized:
                    meta["created_at"] = normalized

        for file_info in self.files_meta.values():
            if "created_at" in file_info:
                normalized = self._normalize_timestamp(file_info.get("created_at"))
                if normalized:
                    file_info["created_at"] = normalized

    @property
    @abstractmethod
    def kb_type(self) -> str:
        """Nhận dạng loại knowledge base"""
        pass

    @abstractmethod
    async def _create_kb_instance(self, db_id: str, config: dict) -> Any:
        """
        Tạo instance knowledge base cấp thấp

        Args:
            db_id: ID database
            config: Thông tin cấu hình

        Returns:
            Instance knowledge base cấp thấp
        """
        pass

    @abstractmethod
    async def _initialize_kb_instance(self, instance: Any) -> None:
        """
        Khởi tạo instance knowledge base cấp thấp

        Args:
            instance: Instance knowledge base cấp thấp
        """
        pass

    def create_database(
        self,
        database_name: str,
        description: str,
        embed_info: dict | None = None,
        llm_info: dict | None = None,
        **kwargs,
    ) -> dict:
        """
        Tạo database

        Args:
            database_name: Tên database
            description: Mô tả database
            embed_info: Thông tin model embedding
            **kwargs: Các tham số cấu hình khác

        Returns:
            Dictionary thông tin database
        """
        from src.utils import hashstr

        # Check for duplicate name
        for existing_id, meta in self.databases_meta.items():
            if meta.get("name") == database_name:
                raise KnowledgeBaseException(
                    message=f"Database '{database_name}' already exists",
                    code="KB_ALREADY_EXISTS",
                    details={"db_id": existing_id, "name": database_name}
                )

        # Lấy cấu hình is_private từ kwargs
        is_private = kwargs.get("is_private", False)
        prefix = "kb_private_" if is_private else "kb_"
        db_id = f"{prefix}{hashstr(database_name, with_salt=True)}"
        
        # Double check ID collision (rare but possible)
        if db_id in self.databases_meta:
            raise KnowledgeBaseException(
                message=f"Database ID collision for '{database_name}'",
                code="KB_ID_COLLISION",
                details={"db_id": db_id}
            )



        # Tạo bản ghi database
        # Đảm bảo model Pydantic được chuyển đổi thành dictionary để JSON serialization
        self.databases_meta[db_id] = {
            "name": database_name,
            "description": description,
            "kb_type": self.kb_type,
            "embed_info": embed_info.model_dump() if hasattr(embed_info, "model_dump") else embed_info,
            "llm_info": llm_info.model_dump() if hasattr(llm_info, "model_dump") else llm_info,
            "metadata": kwargs,
            "created_at": utc_isoformat(),
        }
        self._save_metadata()

        # Tạo thư mục làm việc
        working_dir = os.path.join(self.work_dir, db_id)
        os.makedirs(working_dir, exist_ok=True)

        # Trả về thông tin database
        db_dict = self.databases_meta[db_id].copy()
        db_dict["db_id"] = db_id
        db_dict["files"] = {}

        return db_dict

    def delete_database(self, db_id: str) -> dict:
        """
        Xóa database

        Args:
            db_id: ID database

        Returns:
            Kết quả thao tác
        """
        if db_id not in self.databases_meta:
            raise KnowledgeBaseNotFoundError(db_id)
            
        if db_id in self.databases_meta:

            # Xóa các bản ghi file liên quan
            files_to_delete = [fid for fid, finfo in self.files_meta.items() if finfo.get("database_id") == db_id]
            for file_id in files_to_delete:
                del self.files_meta[file_id]

            # Xóa bản ghi database
            del self.databases_meta[db_id]
            self._save_metadata()

        # Xóa thư mục làm việc
        working_dir = os.path.join(self.work_dir, db_id)
        if os.path.exists(working_dir):
            import shutil

            try:
                shutil.rmtree(working_dir)
            except Exception as e:
                logger.error(f"Error deleting working directory {working_dir}: {e}")

        return {"message": "Xóa thành công"}

    @abstractmethod
    async def add_content(self, db_id: str, items: list[str], params: dict | None = None) -> list[dict]:
        """
        Thêm nội dung (file/URL)

        Args:
            db_id: ID database
            items: Danh sách đường dẫn file hoặc URL
            params: Tham số xử lý

        Returns:
            Danh sách kết quả xử lý
        """
        pass

    @abstractmethod
    async def update_content(self, db_id: str, file_ids: list[str], params: dict | None = None) -> list[dict]:
        """
        Cập nhật nội dung - Phân tích lại file theo file_ids và cập nhật vector database

        Args:
            db_id: ID database
            file_ids: Danh sách ID file
            params: Tham số xử lý

        Returns:
            Danh sách kết quả cập nhật
        """
        pass

    @abstractmethod
    async def aquery(self, query_text: str, db_id: str, **kwargs) -> list[dict]:
        """
        Truy vấn knowledge base bất đồng bộ

        Args:
            query_text: Văn bản truy vấn
            db_id: ID database
            **kwargs: Tham số truy vấn

        Returns:
            Một danh sách chứa các dictionary, mỗi dictionary đại diện cho một chunk tài liệu được truy xuất.
        """
        pass

    async def export_data(self, db_id: str, format: str = "zip", **kwargs) -> str:
        pass

    def query(self, query_text: str, db_id: str, **kwargs) -> list[dict]:
        """
        Truy vấn knowledge base đồng bộ (phương thức tương thích)

        Args:
            query_text: Văn bản truy vấn
            db_id: ID database
            **kwargs: Tham số truy vấn

        Returns:
            Một danh sách chứa các dictionary, mỗi dictionary đại diện cho một chunk tài liệu được truy xuất.
        """
        import asyncio

        logger.warning("query is deprecated, use aquery instead")
        return asyncio.run(self.aquery(query_text, db_id, **kwargs))

    def get_database_info(self, db_id: str) -> dict | None:
        """
        Lấy thông tin chi tiết database

        Args:
            db_id: ID database

        Returns:
            Thông tin database hoặc None
        """
        if db_id not in self.databases_meta:
            return None

        meta = self.databases_meta[db_id].copy()
        meta["db_id"] = db_id

        # Kiểm tra và sửa trạng thái processing bất thường
        self._check_and_fix_processing_status(db_id)

        # Lấy thông tin file
        db_files = {}
        for file_id, file_info in self.files_meta.items():
            if file_info.get("database_id") == db_id:
                created_at = self._normalize_timestamp(file_info.get("created_at"))
                db_files[file_id] = {
                    "file_id": file_id,
                    "filename": file_info.get("filename", ""),
                    "path": file_info.get("path", ""),
                    "type": file_info.get("file_type", ""),
                    "status": file_info.get("status", "done"),
                    "created_at": created_at,
                    "processing_params": file_info.get("processing_params", None),
                }

        # Sắp xếp danh sách file theo thời gian tạo giảm dần
        sorted_files = dict(
            sorted(
                db_files.items(),
                key=lambda item: item[1].get("created_at") or "",
                reverse=True,
            )
        )

        meta["files"] = sorted_files
        meta["row_count"] = len(sorted_files)
        meta["status"] = "Đã kết nối"
        return meta

    def get_databases(self) -> dict:
        """
        Lấy thông tin tất cả database

        Returns:
            Danh sách database
        """
        databases = []
        for db_id, meta in self.databases_meta.items():
            # Kiểm tra và sửa trạng thái processing bất thường
            self._check_and_fix_processing_status(db_id)

            db_dict = meta.copy()
            db_dict["db_id"] = db_id

            # Lấy thông tin file
            db_files = {}
            for file_id, file_info in self.files_meta.items():
                if file_info.get("database_id") == db_id:
                    created_at = self._normalize_timestamp(file_info.get("created_at"))
                    db_files[file_id] = {
                        "file_id": file_id,
                        "filename": file_info.get("filename", ""),
                        "path": file_info.get("path", ""),
                        "type": file_info.get("file_type", ""),
                        "status": file_info.get("status", "done"),
                        "created_at": created_at,
                    }

            # Sắp xếp danh sách file theo thời gian tạo giảm dần
            sorted_files = dict(
                sorted(
                    db_files.items(),
                    key=lambda item: item[1].get("created_at") or "",
                    reverse=True,
                )
            )

            db_dict["files"] = sorted_files
            db_dict["row_count"] = len(sorted_files)
            db_dict["status"] = "Đã kết nối"
            databases.append(db_dict)

        return {"databases": databases}

    @classmethod
    def _add_to_processing_queue(cls, file_id: str) -> None:
        """
        Thêm file vào hàng đợi xử lý

        Args:
            file_id: ID file
        """
        with cls._processing_lock:
            cls._processing_files.add(file_id)
            logger.debug(f"Added file {file_id} to processing queue")

    @classmethod
    def _remove_from_processing_queue(cls, file_id: str) -> None:
        """
        Xóa file khỏi hàng đợi xử lý

        Args:
            file_id: ID file
        """
        with cls._processing_lock:
            cls._processing_files.discard(file_id)
            logger.debug(f"Removed file {file_id} from processing queue")

    @classmethod
    def _is_file_in_processing_queue(cls, file_id: str) -> bool:
        """
        Kiểm tra xem file có trong hàng đợi xử lý không

        Args:
            file_id: ID file

        Returns:
            bool: File có trong hàng đợi xử lý không
        """
        with cls._processing_lock:
            return file_id in cls._processing_files

    def _check_and_fix_processing_status(self, db_id: str) -> None:
        """
        Kiểm tra và sửa trạng thái processing bất thường
        Nếu trạng thái file là processing nhưng thực tế không có trong hàng đợi xử lý, thì sửa thành trạng thái error

        Args:
            db_id: ID database
        """
        try:
            status_changed = False

            # Kiểm tra tất cả các file có trạng thái processing trong database này
            for file_id, file_info in self.files_meta.items():
                if file_info.get("database_id") == db_id and file_info.get("status") == "processing":
                    # Kiểm tra xem file có thực sự trong hàng đợi xử lý không
                    if not self._is_file_in_processing_queue(file_id):
                        logger.warning(
                            f"File {file_id} has processing status but is not in processing queue, marking as error"
                        )
                        self.files_meta[file_id]["status"] = "error"
                        self.files_meta[file_id]["error"] = (
                            "Processing interrupted - file not found in processing queue"
                        )
                        status_changed = True

            # Nếu có thay đổi trạng thái, lưu metadata
            if status_changed:
                self._save_metadata()
                logger.info(f"Fixed processing status for database {db_id}")

        except Exception as e:
            logger.error(f"Error checking processing status for database {db_id}: {e}")

    @abstractmethod
    async def delete_file(self, db_id: str, file_id: str) -> None:
        """
        Xóa file

        Args:
            db_id: ID database
            file_id: ID file
        """
        pass

    @abstractmethod
    async def get_file_basic_info(self, db_id: str, file_id: str) -> dict:
        """
        Lấy thông tin cơ bản của file (chỉ metadata)

        Args:
            db_id: ID database
            file_id: ID file

        Returns:
            dict: Dictionary chứa thông tin cơ bản của file
        """
        pass

    @abstractmethod
    async def get_file_content(self, db_id: str, file_id: str) -> dict:
        """
        Lấy thông tin nội dung file (chunks và lines)

        Args:
            db_id: ID database
            file_id: ID file

        Returns:
            dict: Dictionary chứa thông tin nội dung file
        """
        pass

    @abstractmethod
    async def get_file_info(self, db_id: str, file_id: str) -> dict:
        """
        Lấy thông tin đầy đủ của file (thông tin cơ bản + thông tin nội dung) - Giữ tương thích ngược

        Args:
            db_id: ID database
            file_id: ID file

        Returns:
            dict: Dictionary chứa thông tin file và chunks
        """
        pass

    def get_db_upload_path(self, db_id: str | None = None) -> str:
        """
        Lấy đường dẫn upload của database

        Args:
            db_id: ID database, tùy chọn

        Returns:
            Đường dẫn upload
        """
        if db_id:
            uploads_folder = os.path.join(self.work_dir, db_id, "uploads")
            os.makedirs(uploads_folder, exist_ok=True)
            return uploads_folder

        general_uploads = os.path.join(self.work_dir, "uploads")
        os.makedirs(general_uploads, exist_ok=True)
        return general_uploads

    def update_database(self, db_id: str, name: str, description: str, llm_info: dict = None) -> dict:
        """
        Cập nhật database

        Args:
            db_id: ID database
            name: Tên mới
            description: Mô tả mới
            llm_info: Thông tin cấu hình LLM (tùy chọn, chỉ dùng cho knowledge base loại LightRAG)

        Returns:
            Thông tin database sau khi cập nhật
        """
        if db_id not in self.databases_meta:
            raise KnowledgeBaseNotFoundError(db_id)


        self.databases_meta[db_id]["name"] = name
        self.databases_meta[db_id]["description"] = description

        # Nếu cung cấp llm_info, thì cập nhật (chỉ dành cho loại LightRAG)
        if llm_info is not None:
            self.databases_meta[db_id]["llm_info"] = llm_info

        self._save_metadata()

        return self.get_database_info(db_id)

    def get_retrievers(self) -> dict[str, dict]:
        """
        Lấy tất cả các retriever

        Returns:
            Dictionary retriever
        """
        retrievers = {}
        for db_id, meta in self.databases_meta.items():

            def make_retriever(db_id):
                async def retriever(query_text):
                    # Increased top_k from 10 to 20 for better diversity across multiple files
                    return await self.aquery(query_text, db_id, top_k=20)

                return retriever

            retrievers[db_id] = {
                "name": meta["name"],
                "description": meta["description"],
                "retriever": make_retriever(db_id),
                "metadata": meta,
            }
        return retrievers

    def _load_metadata(self):
        """Tải metadata"""
        meta_file = os.path.join(self.work_dir, f"metadata_{self.kb_type}.json")

        if os.path.exists(meta_file):
            try:
                with open(meta_file, encoding="utf-8") as f:
                    data = json.load(f)
                    self.databases_meta = data.get("databases", {})
                    self.files_meta = data.get("files", {})
                logger.info(f"Loaded {self.kb_type} metadata for {len(self.databases_meta)} databases")
            except Exception as e:
                logger.error(f"Failed to load {self.kb_type} metadata: {e}")
                # Thử khôi phục từ backup
                backup_file = f"{meta_file}.backup"
                if os.path.exists(backup_file):
                    try:
                        with open(backup_file, encoding="utf-8") as f:
                            data = json.load(f)
                            self.databases_meta = data.get("databases", {})
                            self.files_meta = data.get("files", {})
                        logger.info(f"Loaded {self.kb_type} metadata from backup")
                        # Khôi phục file backup
                        shutil.copy2(backup_file, meta_file)
                        return
                    except Exception as backup_e:
                        logger.error(f"Failed to load backup: {backup_e}")

                # Nếu tải thất bại, khởi tạo trạng thái rỗng
                logger.warning(f"Initializing empty {self.kb_type} metadata")
                self.databases_meta = {}
                self.files_meta = {}

    def _serialize_metadata(self, obj):
        """Đệ quy serialize các model Pydantic trong metadata"""
        if hasattr(obj, "dict"):
            return obj.dict()
        elif isinstance(obj, dict):
            return {k: self._serialize_metadata(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._serialize_metadata(item) for item in obj]
        else:
            return obj

    @retry_with_backoff(
        max_attempts=3,
        strategy=ExponentialBackoff(base=0.1, max_wait=1.0),
        retry_on=(IOError, OSError),
    )
    def _save_metadata(self):

        """Lưu metadata"""
        self._normalize_metadata_state()
        meta_file = os.path.join(self.work_dir, f"metadata_{self.kb_type}.json")
        backup_file = f"{meta_file}.backup"

        try:
            # Tạo backup đơn giản
            if os.path.exists(meta_file):
                shutil.copy2(meta_file, backup_file)

            # Chuẩn bị dữ liệu và serialize các model Pydantic
            data = {
                "databases": self._serialize_metadata(self.databases_meta),
                "files": self._serialize_metadata(self.files_meta),
                "kb_type": self.kb_type,
                "updated_at": utc_isoformat(),
            }

            # Ghi nguyên tử (sử dụng file tạm)
            with tempfile.NamedTemporaryFile(
                mode="w", dir=os.path.dirname(meta_file), prefix=".tmp_", suffix=".json", delete=False
            ) as tmp_file:
                json.dump(data, tmp_file, ensure_ascii=False, indent=2)
                temp_path = tmp_file.name

            os.replace(temp_path, meta_file)
            logger.debug(f"Saved {self.kb_type} metadata")

        except Exception as e:
            logger.error(f"Failed to save {self.kb_type} metadata: {e}")
            # Thử khôi phục backup
            if os.path.exists(backup_file):
                try:
                    shutil.copy2(backup_file, meta_file)
                    logger.info("Restored metadata from backup")
                except Exception as restore_e:
                    logger.error(f"Failed to restore backup: {restore_e}")
            raise e
