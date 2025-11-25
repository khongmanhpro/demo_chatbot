import asyncio
import json
import os
import shutil
import tempfile

from src.knowledge.base import KBNotFoundError, KnowledgeBase
from src.knowledge.factory import KnowledgeBaseFactory
from src.utils import logger
from src.utils.datetime_utils import coerce_any_to_utc_datetime, utc_isoformat


class KnowledgeBaseManager:
    """
    Knowledge base manager

    Quản lý thống nhất các instance knowledge base thuộc nhiều loại, cung cấp interface thống nhất cho bên ngoài
    """

    def __init__(self, work_dir: str):
        """
        Khởi tạo knowledge base manager

        Args:
            work_dir: Thư mục làm việc
        """
        self.work_dir = work_dir
        os.makedirs(work_dir, exist_ok=True)

        # Cache instance knowledge base {kb_type: kb_instance}
        self.kb_instances: dict[str, KnowledgeBase] = {}

        # Metadata database toàn cục {db_id: metadata_with_kb_type}
        self.global_databases_meta: dict[str, dict] = {}

        # Lock metadata
        self._metadata_lock = asyncio.Lock()

        # Tải metadata toàn cục
        self._load_global_metadata()
        self._normalize_global_metadata()

        # Khởi tạo các instance knowledge base đã tồn tại
        self._initialize_existing_kbs()

        logger.info("KnowledgeBaseManager initialized")

        # Chạy kiểm tra tính nhất quán dữ liệu ở background (không chặn khởi tạo)
        # try:
        #     # Thử lấy event loop hiện tại, nếu không có thì tạo mới
        #     try:
        #         loop = asyncio.get_event_loop()
        #         if loop.is_running():
        #             # Nếu đã trong event loop, tạo task
        #             asyncio.create_task(self.detect_data_inconsistencies())
        #         else:
        #             # Nếu event loop chưa chạy, chạy trực tiếp
        #             loop.run_until_complete(self.detect_data_inconsistencies())
        #     except RuntimeError:
        #         # Không có event loop, tạo một cái để chạy kiểm tra
        #         asyncio.run(self.detect_data_inconsistencies())
        # except Exception as e:
        #     logger.warning(f"Lỗi khi chạy kiểm tra tính nhất quán dữ liệu lúc khởi tạo: {e}")

    def _load_global_metadata(self):
        """Tải metadata toàn cục"""
        meta_file = os.path.join(self.work_dir, "global_metadata.json")

        if os.path.exists(meta_file):
            try:
                with open(meta_file, encoding="utf-8") as f:
                    data = json.load(f)
                    self.global_databases_meta = data.get("databases", {})
                logger.info(f"Loaded global metadata for {len(self.global_databases_meta)} databases")
            except Exception as e:
                logger.error(f"Failed to load global metadata: {e}")
                # Thử khôi phục từ backup
                backup_file = f"{meta_file}.backup"
                if os.path.exists(backup_file):
                    try:
                        with open(backup_file, encoding="utf-8") as f:
                            data = json.load(f)
                            self.global_databases_meta = data.get("databases", {})
                        logger.info("Loaded global metadata from backup")
                        # Khôi phục file backup
                        shutil.copy2(backup_file, meta_file)
                        return
                    except Exception as backup_e:
                        logger.error(f"Failed to load backup: {backup_e}")

                # Nếu tải thất bại, khởi tạo trạng thái rỗng
                logger.warning("Initializing empty global metadata")
                self.global_databases_meta = {}

    def _save_global_metadata(self):
        """Lưu metadata toàn cục"""
        self._normalize_global_metadata()
        meta_file = os.path.join(self.work_dir, "global_metadata.json")
        backup_file = f"{meta_file}.backup"

        try:
            # Tạo backup đơn giản
            if os.path.exists(meta_file):
                shutil.copy2(meta_file, backup_file)

            # Chuẩn bị dữ liệu
            data = {"databases": self.global_databases_meta, "updated_at": utc_isoformat(), "version": "2.0"}

            # Ghi atomic (sử dụng file tạm)
            with tempfile.NamedTemporaryFile(
                mode="w", dir=os.path.dirname(meta_file), prefix=".tmp_", suffix=".json", delete=False
            ) as tmp_file:
                json.dump(data, tmp_file, ensure_ascii=False, indent=2)
                temp_path = tmp_file.name

            os.replace(temp_path, meta_file)
            logger.debug("Saved global metadata")

        except Exception as e:
            logger.error(f"Failed to save global metadata: {e}")
            # Thử khôi phục backup
            if os.path.exists(backup_file):
                try:
                    shutil.copy2(backup_file, meta_file)
                    logger.info("Restored global metadata from backup")
                except Exception as restore_e:
                    logger.error(f"Failed to restore backup: {restore_e}")
            raise e

    def _normalize_global_metadata(self) -> None:
        """Normalize stored timestamps within the global metadata cache."""
        for meta in self.global_databases_meta.values():
            if "created_at" in meta:
                try:
                    dt_value = coerce_any_to_utc_datetime(meta.get("created_at"))
                    if dt_value:
                        meta["created_at"] = utc_isoformat(dt_value)
                        continue
                except Exception as exc:  # noqa: BLE001
                    logger.warning(f"Failed to normalize database metadata timestamp {meta.get('created_at')!r}: {exc}")

    def _initialize_existing_kbs(self):
        """Khởi tạo các instance knowledge base đã tồn tại"""
        kb_types_in_use = set()
        for db_meta in self.global_databases_meta.values():
            kb_type = db_meta.get("kb_type", "lightrag")  # Mặc định là lightrag
            kb_types_in_use.add(kb_type)

        # Tạo instance cho mỗi loại knowledge base đang được sử dụng
        for kb_type in kb_types_in_use:
            try:
                self._get_or_create_kb_instance(kb_type)
            except Exception as e:
                logger.error(f"Failed to initialize {kb_type} knowledge base: {e}")

    def _get_or_create_kb_instance(self, kb_type: str) -> KnowledgeBase:
        """
        Lấy hoặc tạo instance knowledge base

        Args:
            kb_type: Loại knowledge base

        Returns:
            Instance knowledge base
        """
        if kb_type in self.kb_instances:
            return self.kb_instances[kb_type]

        # Tạo instance knowledge base mới
        kb_work_dir = os.path.join(self.work_dir, f"{kb_type}_data")
        kb_instance = KnowledgeBaseFactory.create(kb_type, kb_work_dir)

        self.kb_instances[kb_type] = kb_instance
        logger.info(f"Created {kb_type} knowledge base instance")
        return kb_instance

    def _get_kb_for_database(self, db_id: str) -> KnowledgeBase:
        """
        Lấy instance knowledge base tương ứng theo ID database

        Args:
            db_id: ID database

        Returns:
            Instance knowledge base

        Raises:
            KBNotFoundError: Database không tồn tại hoặc loại knowledge base không được hỗ trợ
        """
        if db_id not in self.global_databases_meta:
            raise KBNotFoundError(f"Database {db_id} not found")

        kb_type = self.global_databases_meta[db_id].get("kb_type", "lightrag")

        if not KnowledgeBaseFactory.is_type_supported(kb_type):
            raise KBNotFoundError(f"Unsupported knowledge base type: {kb_type}")

        return self._get_or_create_kb_instance(kb_type)

    # =============================================================================
    # Interface thống nhất cho bên ngoài - Tương thích với LightRagBasedKB gốc
    # =============================================================================

    def get_kb(self, db_id: str) -> KnowledgeBase:
        """Public accessor to fetch the underlying knowledge base instance by database id.

        This provides a simple compatibility layer for callers that expect a
        `get_kb` method on the manager.
        """
        return self._get_kb_for_database(db_id)

    def get_databases(self) -> dict:
        """Lấy thông tin tất cả database"""
        all_databases = []

        # Thu thập thông tin database từ tất cả knowledge base
        for kb_type, kb_instance in self.kb_instances.items():
            kb_databases = kb_instance.get_databases()["databases"]
            all_databases.extend(kb_databases)

        return {"databases": all_databases}

    async def create_database(
        self, database_name: str, description: str, kb_type: str, embed_info: dict | None = None, **kwargs
    ) -> dict:
        """
        Tạo database

        Args:
            database_name: Tên database
            description: Mô tả database
            kb_type: Loại knowledge base, mặc định là lightrag
            embed_info: Thông tin embedding model
            **kwargs: Các tham số cấu hình khác, bao gồm chunk_size và chunk_overlap

        Returns:
            Từ điển thông tin database
        """
        if not KnowledgeBaseFactory.is_type_supported(kb_type):
            available_types = list(KnowledgeBaseFactory.get_available_types().keys())
            raise ValueError(f"Unsupported knowledge base type: {kb_type}. Available types: {available_types}")

        kb_instance = self._get_or_create_kb_instance(kb_type)

        db_info = kb_instance.create_database(database_name, description, embed_info, **kwargs)
        db_id = db_info["db_id"]

        async with self._metadata_lock:
            self.global_databases_meta[db_id] = {
                "name": database_name,
                "description": description,
                "kb_type": kb_type,
                "created_at": utc_isoformat(),
                "additional_params": kwargs.copy(),
            }
            self._save_global_metadata()

        logger.info(f"Created {kb_type} database: {database_name} ({db_id}) with {kwargs}")
        return db_info

    async def delete_database(self, db_id: str) -> dict:
        """Xóa database"""
        try:
            kb_instance = self._get_kb_for_database(db_id)
            result = kb_instance.delete_database(db_id)

            async with self._metadata_lock:
                if db_id in self.global_databases_meta:
                    del self.global_databases_meta[db_id]
                    self._save_global_metadata()

            return result
        except KBNotFoundError as e:
            logger.warning(f"Database {db_id} not found during deletion: {e}")
            return {"message": "Xóa thành công"}

    async def add_content(self, db_id: str, items: list[str], params: dict | None = None) -> list[dict]:
        """Thêm nội dung (file/URL)"""
        kb_instance = self._get_kb_for_database(db_id)
        return await kb_instance.add_content(db_id, items, params or {})

    async def aquery(self, query_text: str, db_id: str, **kwargs) -> str:
        """Truy vấn knowledge base bất đồng bộ"""
        kb_instance = self._get_kb_for_database(db_id)
        return await kb_instance.aquery(query_text, db_id, **kwargs)

    async def export_data(self, db_id: str, format: str = "zip", **kwargs) -> str:
        """Export dữ liệu knowledge base"""
        kb_instance = self._get_kb_for_database(db_id)
        return await kb_instance.export_data(db_id, format=format, **kwargs)

    def query(self, query_text: str, db_id: str, **kwargs) -> str:
        """Truy vấn knowledge base đồng bộ (phương thức tương thích)"""
        kb_instance = self._get_kb_for_database(db_id)
        return kb_instance.query(query_text, db_id, **kwargs)

    def get_database_info(self, db_id: str) -> dict | None:
        """Lấy thông tin chi tiết database"""
        try:
            kb_instance = self._get_kb_for_database(db_id)
            db_info = kb_instance.get_database_info(db_id)

            # Thêm thông tin additional_params từ metadata toàn cục
            if db_info and db_id in self.global_databases_meta:
                global_meta = self.global_databases_meta[db_id]
                additional_params = global_meta.get("additional_params", {})
                if additional_params:
                    db_info["additional_params"] = additional_params

            return db_info
        except KBNotFoundError:
            return None

    async def delete_file(self, db_id: str, file_id: str) -> None:
        """Xóa file"""
        kb_instance = self._get_kb_for_database(db_id)
        await kb_instance.delete_file(db_id, file_id)

    async def update_content(self, db_id: str, file_ids: list[str], params: dict | None = None) -> list[dict]:
        """Cập nhật nội dung (chia lại khối)"""
        kb_instance = self._get_kb_for_database(db_id)
        return await kb_instance.update_content(db_id, file_ids, params or {})

    async def get_file_basic_info(self, db_id: str, file_id: str) -> dict:
        """Lấy thông tin cơ bản file (chỉ metadata)"""
        kb_instance = self._get_kb_for_database(db_id)
        return await kb_instance.get_file_basic_info(db_id, file_id)

    async def get_file_content(self, db_id: str, file_id: str) -> dict:
        """Lấy thông tin nội dung file (chunks và lines)"""
        kb_instance = self._get_kb_for_database(db_id)
        return await kb_instance.get_file_content(db_id, file_id)

    async def get_file_info(self, db_id: str, file_id: str) -> dict:
        """Lấy thông tin đầy đủ file (thông tin cơ bản + thông tin nội dung) - Giữ tương thích ngược"""
        kb_instance = self._get_kb_for_database(db_id)
        return await kb_instance.get_file_info(db_id, file_id)

    def get_db_upload_path(self, db_id: str | None = None) -> str:
        """Lấy đường dẫn upload database"""
        if db_id:
            try:
                kb_instance = self._get_kb_for_database(db_id)
                return kb_instance.get_db_upload_path(db_id)
            except KBNotFoundError:
                # Nếu database không tồn tại, tạo đường dẫn upload chung
                pass

        # Đường dẫn upload chung
        general_uploads = os.path.join(self.work_dir, "uploads")
        os.makedirs(general_uploads, exist_ok=True)
        return general_uploads

    def file_existed_in_db(self, db_id: str | None, content_hash: str | None) -> bool:
        """Kiểm tra xem có file có cùng content hash trong database được chỉ định không"""
        if not db_id or not content_hash:
            return False

        try:
            kb_instance = self._get_kb_for_database(db_id)
        except KBNotFoundError:
            return False

        for file_info in kb_instance.files_meta.values():
            if file_info.get("database_id") != db_id:
                continue
            if file_info.get("status") == "failed":
                continue
            if file_info.get("content_hash") == content_hash:
                return True

        return False

    async def update_database(self, db_id: str, name: str, description: str, llm_info: dict = None) -> dict:
        """Cập nhật database"""
        kb_instance = self._get_kb_for_database(db_id)
        result = kb_instance.update_database(db_id, name, description, llm_info)

        async with self._metadata_lock:
            if db_id in self.global_databases_meta:
                self.global_databases_meta[db_id]["name"] = name
                self.global_databases_meta[db_id]["description"] = description
                self._save_global_metadata()

        return result

    def get_retrievers(self) -> dict[str, dict]:
        """Lấy tất cả các retriever"""
        all_retrievers = {}

        # Thu thập các retriever từ tất cả knowledge base
        for kb_instance in self.kb_instances.values():
            retrievers = kb_instance.get_retrievers()
            all_retrievers.update(retrievers)

        return all_retrievers

    # =============================================================================
    # Các phương thức đặc thù của manager
    # =============================================================================

    def get_supported_kb_types(self) -> dict[str, dict]:
        """Lấy các loại knowledge base được hỗ trợ"""
        return KnowledgeBaseFactory.get_available_types()

    def get_kb_instance_info(self) -> dict[str, dict]:
        """Lấy thông tin instance knowledge base"""
        info = {}
        for kb_type, kb_instance in self.kb_instances.items():
            info[kb_type] = {
                "work_dir": kb_instance.work_dir,
                "database_count": len(kb_instance.databases_meta),
                "file_count": len(kb_instance.files_meta),
            }
        return info

    def get_statistics(self) -> dict:
        """Lấy thông tin thống kê"""
        stats = {"total_databases": len(self.global_databases_meta), "kb_types": {}, "total_files": 0}

        # Thống kê theo loại knowledge base
        for db_meta in self.global_databases_meta.values():
            kb_type = db_meta.get("kb_type", "lightrag")
            if kb_type not in stats["kb_types"]:
                stats["kb_types"][kb_type] = 0
            stats["kb_types"][kb_type] += 1

        # Thống kê tổng số file
        for kb_instance in self.kb_instances.values():
            stats["total_files"] += len(kb_instance.files_meta)

        return stats

    # =============================================================================
    # Phương thức tương thích - Để hỗ trợ graph_router.py hiện có
    # =============================================================================

    async def _get_lightrag_instance(self, db_id: str):
        """
        Lấy instance LightRAG (phương thức tương thích)

        Args:
            db_id: ID database

        Returns:
            Instance LightRAG, trả về None nếu database không phải loại lightrag

        Raises:
            ValueError: Nếu database không tồn tại hoặc không phải loại lightrag
        """
        try:
            # Kiểm tra database có tồn tại không
            if db_id not in self.global_databases_meta:
                logger.error(f"Database {db_id} not found in global metadata")
                return None

            # Kiểm tra xem có phải loại LightRAG không
            kb_type = self.global_databases_meta[db_id].get("kb_type", "lightrag")
            if kb_type != "lightrag":
                logger.error(f"Database {db_id} is not a LightRAG type (actual type: {kb_type})")
                raise ValueError(f"Database {db_id} is not a LightRAG knowledge base")

            # Lấy instance knowledge base LightRAG
            kb_instance = self._get_kb_for_database(db_id)

            # Nếu không phải instance LightRagKB, trả về lỗi
            if not hasattr(kb_instance, "_get_lightrag_instance"):
                logger.error(f"Knowledge base instance for {db_id} is not LightRagKB")
                return None

            # Gọi phương thức của LightRagKB để lấy instance LightRAG
            return await kb_instance._get_lightrag_instance(db_id)

        except Exception as e:
            logger.error(f"Failed to get LightRAG instance for {db_id}: {e}")
            return None

    def is_lightrag_database(self, db_id: str) -> bool:
        """
        Kiểm tra xem database có phải loại LightRAG không

        Args:
            db_id: ID database

        Returns:
            Database có phải loại LightRAG không
        """
        if db_id not in self.global_databases_meta:
            return False

        kb_type = self.global_databases_meta[db_id].get("kb_type", "lightrag")
        return kb_type == "lightrag"

    def get_lightrag_databases(self) -> list[dict]:
        """
        Lấy tất cả các database loại LightRAG

        Returns:
            Danh sách database LightRAG
        """
        lightrag_databases = []

        all_databases = self.get_databases()["databases"]
        for db in all_databases:
            if db.get("kb_type", "lightrag") == "lightrag":
                lightrag_databases.append(db)

        return lightrag_databases

    # =============================================================================
    # Phương thức kiểm tra tính nhất quán dữ liệu
    # =============================================================================

    async def detect_data_inconsistencies(self) -> dict:
        """
        Phát hiện dữ liệu tồn tại trong vector database nhưng thiếu trong metadata

        Returns:
            Từ điển chứa thông tin không nhất quán, nhóm theo loại knowledge base
        """
        inconsistencies = {
            "chroma": {"missing_collections": [], "missing_files": []},
            "milvus": {"missing_collections": [], "missing_files": []},
            "total_missing_collections": 0,
            "total_missing_files": 0,
        }

        logger.info("Bắt đầu kiểm tra tính nhất quán giữa vector database và metadata...")

        # Phát hiện dữ liệu không nhất quán trong ChromaDB
        if "chroma" in self.kb_instances:
            try:
                chroma_inconsistencies = await self._detect_chroma_inconsistencies()
                inconsistencies["chroma"] = chroma_inconsistencies
                inconsistencies["total_missing_collections"] += len(chroma_inconsistencies["missing_collections"])
                inconsistencies["total_missing_files"] += len(chroma_inconsistencies["missing_files"])
            except Exception as e:
                logger.error(f"Lỗi khi phát hiện dữ liệu không nhất quán trong ChromaDB: {e}")

        # Phát hiện dữ liệu không nhất quán trong Milvus
        if "milvus" in self.kb_instances:
            try:
                milvus_inconsistencies = await self._detect_milvus_inconsistencies()
                inconsistencies["milvus"] = milvus_inconsistencies
                inconsistencies["total_missing_collections"] += len(milvus_inconsistencies["missing_collections"])
                inconsistencies["total_missing_files"] += len(milvus_inconsistencies["missing_files"])
            except Exception as e:
                logger.error(f"Lỗi khi phát hiện dữ liệu không nhất quán trong Milvus: {e}")

        # Xuất kết quả kiểm tra ra log
        self._log_inconsistencies(inconsistencies)

        return inconsistencies

    async def _detect_chroma_inconsistencies(self) -> dict:
        """Phát hiện dữ liệu không nhất quán trong ChromaDB"""
        inconsistencies = {"missing_collections": [], "missing_files": []}

        chroma_kb = self.kb_instances["chroma"]

        # Lấy tất cả các collection thực tế trong ChromaDB
        try:
            actual_collections = chroma_kb.chroma_client.list_collections()
            actual_collection_names = {col.name for col in actual_collections}

            # Lấy các ID database được ghi trong metadata
            metadata_collection_names = set()
            for db_id, db_meta in chroma_kb.databases_meta.items():
                metadata_collection_names.add(db_id)

            # Tìm các collection tồn tại trong ChromaDB nhưng không có trong metadata
            missing_collections = actual_collection_names - metadata_collection_names
            for collection_name in missing_collections:
                # Bỏ qua một số collection hệ thống
                if not collection_name.startswith("kb_"):
                    continue

                collection_info = {"collection_name": collection_name, "detected_at": utc_isoformat()}

                # Thử lấy thông tin cơ bản của collection
                try:
                    collection = chroma_kb.chroma_client.get_collection(name=collection_name)
                    collection_info["count"] = collection.count()
                    collection_info["metadata"] = collection.metadata
                except Exception as e:
                    logger.warning(f"Không thể lấy thông tin chi tiết của collection {collection_name}: {e}")
                    collection_info["count"] = "unknown"

                inconsistencies["missing_collections"].append(collection_info)
                logger.warning(
                    f"Phát hiện collection tồn tại trong ChromaDB nhưng thiếu trong metadata: {collection_name} "
                    f"(Số tài liệu: {collection_info['count']})"
                )

            # Kiểm tra không nhất quán ở cấp file (đối với các database đã biết)
            for db_id in metadata_collection_names:
                try:
                    collection = chroma_kb.chroma_client.get_collection(name=db_id)
                    actual_count = collection.count()

                    # Lấy số lượng file được ghi trong metadata
                    metadata_files_count = sum(
                        1 for file_info in chroma_kb.files_meta.values() if file_info.get("database_id") == db_id
                    )

                    # Nếu vector database có dữ liệu nhưng metadata không có bản ghi file, có thể thiếu file
                    if actual_count > 0 and metadata_files_count == 0:
                        inconsistencies["missing_files"].append(
                            {
                                "database_id": db_id,
                                "vector_count": actual_count,
                                "metadata_files_count": metadata_files_count,
                                "detected_at": utc_isoformat(),
                            }
                        )
                        logger.warning(
                            f"Phát hiện database {db_id} có {actual_count} vector trong ChromaDB, nhưng metadata không có bản ghi file"
                        )

                except Exception as e:
                    logger.debug(f"Lỗi khi kiểm tra tính nhất quán file của database {db_id}: {e}")

        except Exception as e:
            logger.error(f"Lỗi khi phát hiện dữ liệu không nhất quán trong ChromaDB: {e}")

        return inconsistencies

    async def _detect_milvus_inconsistencies(self) -> dict:
        """Phát hiện dữ liệu không nhất quán trong Milvus"""
        inconsistencies = {"missing_collections": [], "missing_files": []}

        milvus_kb = self.kb_instances["milvus"]

        try:
            from pymilvus import utility

            # Lấy tất cả các collection thực tế trong Milvus
            actual_collection_names = set(utility.list_collections(using=milvus_kb.connection_alias))

            # Lấy các ID database được ghi trong metadata
            metadata_collection_names = set(milvus_kb.databases_meta.keys())

            # Tìm các collection tồn tại trong Milvus nhưng không có trong metadata
            missing_collections = actual_collection_names - metadata_collection_names
            for collection_name in missing_collections:
                # Bỏ qua một số collection hệ thống
                if not collection_name.startswith("kb_"):
                    continue

                collection_info = {"collection_name": collection_name, "detected_at": utc_isoformat()}

                # Thử lấy thông tin cơ bản của collection
                try:
                    from pymilvus import Collection

                    collection = Collection(name=collection_name, using=milvus_kb.connection_alias)
                    collection_info["count"] = collection.num_entities
                    collection_info["description"] = collection.description
                except Exception as e:
                    logger.warning(f"Không thể lấy thông tin chi tiết của collection {collection_name}: {e}")
                    collection_info["count"] = "unknown"

                inconsistencies["missing_collections"].append(collection_info)
                logger.warning(
                    f"Phát hiện collection tồn tại trong Milvus nhưng thiếu trong metadata: {collection_name} "
                    f"(Số entity: {collection_info['count']})"
                )

            # Kiểm tra không nhất quán ở cấp file (đối với các database đã biết)
            for db_id in metadata_collection_names:
                try:
                    if utility.has_collection(db_id, using=milvus_kb.connection_alias):
                        from pymilvus import Collection

                        collection = Collection(name=db_id, using=milvus_kb.connection_alias)
                        actual_count = collection.num_entities

                        # Lấy số lượng file được ghi trong metadata
                        metadata_files_count = sum(
                            1 for file_info in milvus_kb.files_meta.values() if file_info.get("database_id") == db_id
                        )

                        # Nếu vector database có dữ liệu nhưng metadata không có bản ghi file, có thể thiếu file
                        if actual_count > 0 and metadata_files_count == 0:
                            inconsistencies["missing_files"].append(
                                {
                                    "database_id": db_id,
                                    "vector_count": actual_count,
                                    "metadata_files_count": metadata_files_count,
                                    "detected_at": utc_isoformat(),
                                }
                            )
                            logger.warning(
                                f"Phát hiện database {db_id} có {actual_count} vector trong Milvus, "
                                "nhưng metadata không có bản ghi file"
                            )

                except Exception as e:
                    logger.debug(f"Lỗi khi kiểm tra tính nhất quán file của database {db_id}: {e}")

        except Exception as e:
            logger.error(f"Lỗi khi phát hiện dữ liệu không nhất quán trong Milvus: {e}")

        return inconsistencies

    def _log_inconsistencies(self, inconsistencies: dict) -> None:
        """Xuất kết quả phát hiện không nhất quán ra log"""
        total_missing_collections = inconsistencies["total_missing_collections"]
        total_missing_files = inconsistencies["total_missing_files"]

        if total_missing_collections == 0 and total_missing_files == 0:
            logger.info("Kiểm tra tính nhất quán dữ liệu hoàn tất, không phát hiện trường hợp không nhất quán")
            return

        logger.warning("=" * 80)
        logger.warning("Kiểm tra tính nhất quán dữ liệu hoàn tất, phát hiện các trường hợp không nhất quán sau:")
        logger.warning("=" * 80)

        # Trường hợp không nhất quán ChromaDB
        chroma_missing = inconsistencies["chroma"]["missing_collections"]
        chroma_files_missing = inconsistencies["chroma"]["missing_files"]
        if chroma_missing or chroma_files_missing:
            logger.warning("Trường hợp không nhất quán ChromaDB:")
            logger.warning(f"  Số lượng collection thiếu: {len(chroma_missing)}")
            for collection_info in chroma_missing:
                logger.warning(f"    - Collection: {collection_info['collection_name']}, Số vector: {collection_info['count']}")
            logger.warning(f"  Số lượng bản ghi file thiếu: {len(chroma_files_missing)}")
            for file_info in chroma_files_missing:
                logger.warning(
                    f"    - Database: {file_info['database_id']}, Số vector: {file_info['vector_count']}, "
                    f"Số file metadata: {file_info['metadata_files_count']}"
                )

        # Trường hợp không nhất quán Milvus
        milvus_missing = inconsistencies["milvus"]["missing_collections"]
        milvus_files_missing = inconsistencies["milvus"]["missing_files"]
        if milvus_missing or milvus_files_missing:
            logger.warning("Trường hợp không nhất quán Milvus:")
            logger.warning(f"  Số lượng collection thiếu: {len(milvus_missing)}")
            for collection_info in milvus_missing:
                logger.warning(f"    - Collection: {collection_info['collection_name']}, Số entity: {collection_info['count']}")
            logger.warning(f"  Số lượng bản ghi file thiếu: {len(milvus_files_missing)}")
            for file_info in milvus_files_missing:
                logger.warning(
                    f"    - Database: {file_info['database_id']}, Số vector: {file_info['vector_count']}, "
                    f"Số file metadata: {file_info['metadata_files_count']}"
                )

        logger.warning("=" * 80)
        logger.warning(f"Tổng cộng: Thiếu {total_missing_collections} collection, thiếu {total_missing_files} bản ghi file")
        logger.warning("Gợi ý: Kiểm tra các dữ liệu không nhất quán này, nếu cần thì thực hiện dọn dẹp dữ liệu hoặc sửa metadata")
        logger.warning("=" * 80)

    async def manual_consistency_check(self) -> dict:
        """
        Kích hoạt thủ công kiểm tra tính nhất quán dữ liệu

        Returns:
            Từ điển kết quả kiểm tra
        """
        logger.info("Kích hoạt thủ công kiểm tra tính nhất quán dữ liệu...")
        return await self.detect_data_inconsistencies()
