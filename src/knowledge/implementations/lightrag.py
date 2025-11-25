import asyncio
import os
import traceback

# CRITICAL: Set Milvus URI BEFORE importing LightRAG
# This ensures LightRAG uses the correct URI from the start
# Force localhost if not explicitly set by user
if not os.environ.get('MILVUS_URI'):
    os.environ['MILVUS_URI'] = 'http://localhost:19530'
if not os.environ.get('MILVUS_TOKEN'):
    os.environ['MILVUS_TOKEN'] = ''

from lightrag import LightRAG, QueryParam
from lightrag.kg.shared_storage import initialize_pipeline_status
from lightrag.llm.openai import openai_complete_if_cache, openai_embed
from lightrag.utils import EmbeddingFunc, setup_logger
from neo4j import GraphDatabase
from pymilvus import connections, utility

from src import config
from src.knowledge.base import KnowledgeBase
from src.knowledge.indexing import process_file_to_markdown, process_url_to_markdown
from src.knowledge.utils.kb_utils import get_embedding_config, prepare_item_metadata
from src.utils import hashstr, logger
from src.utils.datetime_utils import shanghai_now


class LightRagKB(KnowledgeBase):
    """Triển khai knowledge base dựa trên LightRAG"""

    def __init__(self, work_dir: str, **kwargs):
        """
        Khởi tạo knowledge base LightRAG

        Args:
            work_dir: Thư mục làm việc
            **kwargs: Các tham số cấu hình khác
        """
        super().__init__(work_dir)

        # Lưu trữ mapping instance LightRAG {db_id: LightRAG}
        self.instances: dict[str, LightRAG] = {}

        # Thiết lập log LightRAG
        log_dir = os.path.join(work_dir, "logs", "lightrag")
        os.makedirs(log_dir, exist_ok=True)
        setup_logger(
            "lightrag",
            log_file_path=os.path.join(log_dir, f"lightrag_{shanghai_now().strftime('%Y-%m-%d')}.log"),
        )

        logger.info("LightRagKB initialized")

    @property
    def kb_type(self) -> str:
        """Nhận dạng loại knowledge base"""
        return "lightrag"

    def delete_database(self, db_id: str) -> dict:
        """Xóa database, đồng thời xóa dữ liệu trong Milvus và Neo4j"""
        # Drop Milvus collection
        try:
            milvus_uri = os.getenv("MILVUS_URI") or "http://localhost:19530"
            milvus_token = os.getenv("MILVUS_TOKEN") or ""
            connection_alias = f"lightrag_{hashstr(db_id, 6)}"

            connections.connect(alias=connection_alias, uri=milvus_uri, token=milvus_token)

            # Xóa ba collection được tạo bởi LightRAG
            collection_names = [f"{db_id}_chunks", f"{db_id}_relationships", f"{db_id}_entities"]
            for collection_name in collection_names:
                if utility.has_collection(collection_name, using=connection_alias):
                    utility.drop_collection(collection_name, using=connection_alias)
                    logger.info(f"Dropped Milvus collection {collection_name}")
                else:
                    logger.info(f"Milvus collection {collection_name} does not exist, skipping")

            connections.disconnect(connection_alias)
        except Exception as e:
            logger.error(f"Failed to drop Milvus collection {db_id}: {e}")

        # Delete Neo4j data
        neo4j_uri = os.getenv("NEO4J_URI") or "bolt://localhost:7687"
        neo4j_username = os.getenv("NEO4J_USERNAME") or "neo4j"
        neo4j_password = os.getenv("NEO4J_PASSWORD") or "0123456789"

        try:
            driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_username, neo4j_password))
            with driver.session() as session:
                # Xóa các node và relationship có label db_id cụ thể
                session.run(
                    """
                    MATCH (n:`"""
                    + db_id
                    + """`)
                    DETACH DELETE n
                """
                )

                logger.info(f"Deleted Neo4j nodes and relationships for workspace {db_id}")
        except Exception as e:
            logger.error(f"Failed to delete Neo4j data for {db_id}: {e}")
        finally:
            if "driver" in locals():
                driver.close()

        # Delete local files and metadata
        return super().delete_database(db_id)

    async def _create_kb_instance(self, db_id: str, kb_config: dict) -> LightRAG:
        """Tạo instance LightRAG"""
        logger.info(f"Creating LightRAG instance for {db_id}")

        if db_id not in self.databases_meta:
            raise ValueError(f"Database {db_id} not found")

        llm_info = self.databases_meta[db_id].get("llm_info", {})
        embed_info = self.databases_meta[db_id].get("embed_info", {})
        # Đọc các tham số bổ sung được truyền qua khi tạo database (bao gồm ngôn ngữ)
        metadata = self.databases_meta[db_id].get("metadata", {}) or {}
        addon_params = {}
        if isinstance(metadata.get("addon_params"), dict):
            addon_params.update(metadata.get("addon_params", {}))
        # Tương thích với language đặt trực tiếp trong metadata
        if isinstance(metadata.get("language"), str) and metadata.get("language"):
            addon_params.setdefault("language", metadata.get("language"))
        # Ngôn ngữ mặc định đọc từ biến môi trường, mặc định English
        addon_params.setdefault("language", os.getenv("SUMMARY_LANGUAGE") or "English")
        
        
        # Milvus URI is already set at module level
        milvus_uri = os.environ.get('MILVUS_URI', 'http://localhost:19530')
        milvus_token = os.environ.get('MILVUS_TOKEN', '')
        logger.info(f"Using Milvus URI: {milvus_uri} for LightRAG instance")

        # Tạo thư mục làm việc
        working_dir = os.path.join(self.work_dir, db_id)
        os.makedirs(working_dir, exist_ok=True)

        # Tạo instance LightRAG
        rag = LightRAG(
            working_dir=working_dir,
            workspace=db_id,
            llm_model_func=self._get_llm_func(llm_info),
            embedding_func=self._get_embedding_func(embed_info),
            vector_storage="MilvusVectorDBStorage",
            kv_storage="JsonKVStorage",
            graph_storage="Neo4JStorage",
            doc_status_storage="JsonDocStatusStorage",
            log_file_path=os.path.join(working_dir, "lightrag.log"),
            addon_params=addon_params,
        )

        return rag

    async def _initialize_kb_instance(self, instance: LightRAG) -> None:
        """Khởi tạo instance LightRAG"""
        logger.info(f"Initializing LightRAG instance for {instance.working_dir}")
        await instance.initialize_storages()
        await initialize_pipeline_status()

    async def _get_lightrag_instance(self, db_id: str) -> LightRAG | None:
        """Lấy hoặc tạo instance LightRAG"""
        if db_id in self.instances:
            return self.instances[db_id]

        if db_id not in self.databases_meta:
            return None

        try:
            # Tạo instance
            rag = await self._create_kb_instance(db_id, {})

            # Khởi tạo storage bất đồng bộ
            await self._initialize_kb_instance(rag)

            self.instances[db_id] = rag
            return rag

        except Exception as e:
            logger.error(f"Failed to create LightRAG instance for {db_id}: {e}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            return None

    def _get_llm_func(self, llm_info: dict):
        """Lấy hàm LLM"""
        from src.models import select_model

        # Nếu người dùng đã chọn LLM, sử dụng LLM người dùng chọn; nếu không thì dùng giá trị mặc định từ biến môi trường
        if llm_info and llm_info.get("model_spec"):
            model_spec = llm_info["model_spec"]
            logger.info(f"Using user-selected LLM spec: {model_spec}")
        elif llm_info and llm_info.get("provider") and llm_info.get("model_name"):
            model_spec = f"{llm_info['provider']}/{llm_info['model_name']}"
            logger.info(f"Using user-selected LLM: {model_spec}")
        else:
            model_spec = config.default_model
            logger.info(f"Using default LLM from environment: {model_spec}")

        model = select_model(model_spec=model_spec)

        async def llm_model_func(prompt, system_prompt=None, history_messages=[], **kwargs):
            return await openai_complete_if_cache(
                model=model.model_name,
                prompt=prompt,
                system_prompt=system_prompt,
                history_messages=history_messages,
                api_key=model.api_key,
                base_url=model.base_url,
                **kwargs,
            )

        return llm_model_func

    def _get_embedding_func(self, embed_info: dict):
        """Lấy hàm embedding"""
        config_dict = get_embedding_config(embed_info)

        return EmbeddingFunc(
            embedding_dim=config_dict["dimension"],
            max_token_size=4096,
            func=lambda texts: openai_embed(
                texts=texts,
                model=config_dict["model"],
                api_key=config_dict["api_key"],
                base_url=config_dict["base_url"].replace("/embeddings", ""),
            ),
        )

    async def add_content(self, db_id: str, items: list[str], params: dict | None = None) -> list[dict]:
        """Thêm nội dung (file/URL)"""
        if db_id not in self.databases_meta:
            raise ValueError(f"Database {db_id} not found")

        rag = await self._get_lightrag_instance(db_id)
        if not rag:
            raise ValueError(f"Failed to get LightRAG instance for {db_id}")

        content_type = params.get("content_type", "file") if params else "file"
        processed_items_info = []

        for item in items:
            # Chuẩn bị metadata file
            metadata = prepare_item_metadata(item, content_type, db_id, params=params)
            file_id = metadata["file_id"]
            item_path = metadata["path"]

            # Thêm bản ghi file
            file_record = metadata.copy()
            self.files_meta[file_id] = file_record
            self._save_metadata()

            self._add_to_processing_queue(file_id)
            try:
                # Đảm bảo params chứa db_id (cần cho xử lý file ZIP)
                if params is None:
                    params = {}
                params["db_id"] = db_id

                # Xử lý nội dung theo loại
                if content_type == "file":
                    markdown_content = await process_file_to_markdown(item, params=params)
                    markdown_content_lines = markdown_content[:100].replace("\n", " ")
                    logger.info(f"Markdown content: {markdown_content_lines}...")
                else:  # URL
                    markdown_content = await process_url_to_markdown(item, params=params)

                # Sử dụng LightRAG để chèn nội dung với timeout protection
                # Timeout: 10 phút cho document processing (có thể cần LLM calls, embedding, graph operations)
                insert_timeout = 600  # 10 phút
                try:
                    await asyncio.wait_for(
                        rag.ainsert(input=markdown_content, ids=file_id, file_paths=item_path),
                        timeout=insert_timeout
                    )
                    logger.info(f"Inserted {content_type} {item} into LightRAG. Done.")
                except asyncio.TimeoutError:
                    error_msg = f"LightRAG insert timeout sau {insert_timeout}s - có thể do document quá lớn hoặc network issue"
                    logger.error(f"Lỗi timeout khi xử lý {content_type} {item}: {error_msg}")
                    raise TimeoutError(error_msg)

                # Cập nhật trạng thái thành hoàn tất
                self.files_meta[file_id]["status"] = "done"
                self._save_metadata()
                file_record["status"] = "done"

            except Exception as e:
                error_msg = str(e)
                logger.error(f"Lỗi khi xử lý {content_type} {item}: {error_msg}, {traceback.format_exc()}")
                self.files_meta[file_id]["status"] = "failed"
                self.files_meta[file_id]["error"] = error_msg
                self._save_metadata()
                file_record["status"] = "failed"
                file_record["error"] = error_msg
            finally:
                self._remove_from_processing_queue(file_id)

            processed_items_info.append(file_record)

        return processed_items_info

    async def update_content(self, db_id: str, file_ids: list[str], params: dict | None = None) -> list[dict]:
        """Cập nhật nội dung - Phân tích lại file theo file_ids và cập nhật vector database"""
        if db_id not in self.databases_meta:
            raise ValueError(f"Database {db_id} not found")

        rag = await self._get_lightrag_instance(db_id)
        if not rag:
            raise ValueError(f"Failed to get LightRAG instance for {db_id}")

        # Xử lý tham số mặc định
        if params is None:
            params = {}
        content_type = params.get("content_type", "file")
        processed_items_info = []

        for file_id in file_ids:
            # Lấy thông tin file từ metadata
            if file_id not in self.files_meta:
                logger.warning(f"File {file_id} not found in metadata, skipping")
                continue

            file_meta = self.files_meta[file_id]
            file_path = file_meta.get("path")

            if not file_path:
                logger.warning(f"File path not found for {file_id}, skipping")
                continue

            # Thêm vào hàng đợi xử lý
            self._add_to_processing_queue(file_id)

            try:
                # Cập nhật trạng thái thành đang xử lý
                self.files_meta[file_id]["processing_params"] = params.copy()
                self.files_meta[file_id]["status"] = "processing"
                self._save_metadata()

                # Phân tích lại file thành markdown
                if content_type == "file":
                    markdown_content = await process_file_to_markdown(file_path, params=params)
                    markdown_content_lines = markdown_content[:100].replace("\n", " ")
                    logger.info(f"Markdown content: {markdown_content_lines}...")
                else:
                    markdown_content = await process_url_to_markdown(file_path, params=params)

                # Xóa dữ liệu LightRAG hiện có trước (chỉ xóa chunks, giữ lại metadata)
                await self.delete_file_chunks_only(db_id, file_id)

                # Sử dụng LightRAG để chèn lại nội dung với timeout protection
                insert_timeout = 600  # 10 phút
                try:
                    await asyncio.wait_for(
                        rag.ainsert(input=markdown_content, ids=file_id, file_paths=file_path),
                        timeout=insert_timeout
                    )
                    logger.info(f"Updated {content_type} {file_path} in LightRAG. Done.")
                except asyncio.TimeoutError:
                    error_msg = f"LightRAG insert timeout sau {insert_timeout}s - có thể do document quá lớn hoặc network issue"
                    logger.error(f"Lỗi timeout khi cập nhật {content_type} {file_path}: {error_msg}")
                    raise TimeoutError(error_msg)

                # Cập nhật trạng thái metadata
                self.files_meta[file_id]["status"] = "done"
                self._save_metadata()

                # Xóa khỏi hàng đợi xử lý
                self._remove_from_processing_queue(file_id)

                # Trả về thông tin file sau khi cập nhật
                updated_file_meta = file_meta.copy()
                updated_file_meta["status"] = "done"
                updated_file_meta["file_id"] = file_id
                processed_items_info.append(updated_file_meta)

            except Exception as e:
                error_msg = str(e)
                logger.error(f"Lỗi khi cập nhật {content_type} {file_path}: {error_msg}, {traceback.format_exc()}")
                self.files_meta[file_id]["status"] = "failed"
                self.files_meta[file_id]["error"] = error_msg
                self._save_metadata()

                # Xóa khỏi hàng đợi xử lý
                self._remove_from_processing_queue(file_id)

                # Trả về thông tin file thất bại
                failed_file_meta = file_meta.copy()
                failed_file_meta["status"] = "failed"
                failed_file_meta["file_id"] = file_id
                failed_file_meta["error"] = error_msg
                processed_items_info.append(failed_file_meta)

        return processed_items_info

    async def aquery(self, query_text: str, db_id: str, **kwargs) -> str:
        """Truy vấn knowledge base bất đồng bộ"""
        rag = await self._get_lightrag_instance(db_id)
        if not rag:
            raise ValueError(f"Database {db_id} not found")

        try:
            # Thiết lập tham số truy vấn
            # Giảm top_k từ 10 xuống 5 để giảm context size
            params_dict = {
                "mode": "mix",
                "only_need_context": True,
                "top_k": kwargs.get("top_k", 5),  # Giảm từ 10 xuống 5 mặc định
            } | kwargs
            param = QueryParam(**params_dict)

            # Thực thi truy vấn
            response = await rag.aquery(query_text, param)
            logger.debug(f"Query response length: {len(response) if response else 0} chars")

            # Giới hạn độ dài response để tránh vượt quá context window
            # Ước tính: 1 token ≈ 4 characters, giới hạn ~20000 tokens ≈ 80000 chars
            # Nhưng để an toàn, giới hạn ở 50000 chars (~12500 tokens)
            max_response_length = kwargs.get("max_response_length", 50000)
            if response and len(response) > max_response_length:
                truncated_response = response[:max_response_length]
                truncated_response += f"\n\n[Lưu ý: Kết quả đã được cắt ngắn do vượt quá giới hạn độ dài. Chỉ hiển thị {max_response_length} ký tự đầu tiên trong tổng số {len(response)} ký tự.]"
                logger.warning(f"LightRAG response truncated from {len(response)} to {max_response_length} chars")
                return truncated_response

            return response

        except Exception as e:
            logger.error(f"Query error: {e}, {traceback.format_exc()}")
            return ""

    async def delete_file_chunks_only(self, db_id: str, file_id: str) -> None:
        """Chỉ xóa dữ liệu chunks của file, giữ lại metadata (dùng cho thao tác cập nhật)"""
        rag = await self._get_lightrag_instance(db_id)
        if rag:
            try:
                # Sử dụng LightRAG để xóa tài liệu
                await rag.adelete_by_doc_id(file_id)
                logger.info(f"Deleted chunks for file {file_id} from LightRAG")
            except Exception as e:
                logger.error(f"Error deleting file {file_id} from LightRAG: {e}")
        # Lưu ý: Ở đây không xóa files_meta[file_id], giữ lại metadata cho các thao tác tiếp theo

    async def delete_file(self, db_id: str, file_id: str) -> None:
        """Xóa file (bao gồm metadata)"""
        # Xóa dữ liệu chunks trong LightRAG trước
        await self.delete_file_chunks_only(db_id, file_id)

        # Xóa bản ghi file
        if file_id in self.files_meta:
            del self.files_meta[file_id]
            self._save_metadata()

    async def get_file_basic_info(self, db_id: str, file_id: str) -> dict:
        """Lấy thông tin cơ bản file (chỉ metadata)"""
        if file_id not in self.files_meta:
            raise Exception(f"File not found: {file_id}")

        return {"meta": self.files_meta[file_id]}

    async def get_file_content(self, db_id: str, file_id: str) -> dict:
        """Lấy thông tin nội dung file (chunks và lines)"""
        if file_id not in self.files_meta:
            raise Exception(f"File not found: {file_id}")

        # Sử dụng LightRAG để lấy chunks
        content_info = {"lines": []}
        rag = await self._get_lightrag_instance(db_id)
        if rag:
            try:
                # Lấy tất cả chunks của tài liệu
                # LightRAG v1.4+ sử dụng JsonKVStorage, truy cập tất cả dữ liệu qua thuộc tính _data
                if hasattr(rag.text_chunks, "_data"):
                    all_chunks = dict(rag.text_chunks._data)
                else:
                    logger.warning("text_chunks does not have _data attribute, cannot get file content")
                    return content_info

                # Lọc các chunks thuộc về tài liệu này
                doc_chunks = []
                for chunk_id, chunk_data in all_chunks.items():
                    if isinstance(chunk_data, dict) and chunk_data.get("full_doc_id") == file_id:
                        chunk_data["id"] = chunk_id
                        chunk_data["content_vector"] = []
                        doc_chunks.append(chunk_data)

                # Sắp xếp theo chunk_order_index
                doc_chunks.sort(key=lambda x: x.get("chunk_order_index", 0))
                content_info["lines"] = doc_chunks
                return content_info

            except Exception as e:
                logger.error(f"Failed to get file content from LightRAG: {e}")
                content_info["lines"] = []
                return content_info

        return content_info

    async def get_file_info(self, db_id: str, file_id: str) -> dict:
        """Lấy thông tin đầy đủ file (thông tin cơ bản + thông tin nội dung) - Giữ tương thích ngược"""
        if file_id not in self.files_meta:
            raise Exception(f"File not found: {file_id}")

        # Hợp nhất thông tin cơ bản và thông tin nội dung
        basic_info = await self.get_file_basic_info(db_id, file_id)
        content_info = await self.get_file_content(db_id, file_id)

        return {**basic_info, **content_info}

    async def export_data(self, db_id: str, format: str = "csv", **kwargs) -> str:
        """
        Sử dụng chức năng export gốc của LightRAG để export dữ liệu knowledge base.
        [Lưu ý] Chức năng này hiện đã bị vô hiệu hóa.
        """
        # TODO: Sửa lỗi không tương thích giữa thư viện LightRAG và Milvus backend
        # Hiện tại gọi aexport_data sẽ gây lỗi "'MilvusVectorDBStorage' object has no attribute 'client_storage'".
        # Tạm thời vô hiệu hóa chức năng này cho đến khi thư viện lightrag sửa lỗi.
        raise NotImplementedError("Do không tương thích giữa thư viện LightRAG và Milvus backend, chức năng export gốc hiện không khả dụng. Đang chờ thư viện upstream sửa lỗi.")

        # --- Code dưới đây sẽ được bật lại sau khi sửa lỗi ---
        # logger.info(f"Exporting data for db_id {db_id} in format {format} with options {kwargs}")

        # rag = await self._get_lightrag_instance(db_id)
        # if not rag:
        #     raise ValueError(f"Failed to get LightRAG instance for {db_id}")

        # export_dir = os.path.join(self.work_dir, db_id, "exports")
        # os.makedirs(export_dir, exist_ok=True)

        # timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        # output_filename = f"export_{db_id}_{timestamp}.{format}"
        # output_filepath = os.path.join(export_dir, output_filename)

        # include_vectors = kwargs.get('include_vectors', False)

        # # Gọi trực tiếp chức năng export bất đồng bộ của lightrag
        # # Các test trước đó cho thấy aexport_data thực sự tồn tại, và to_thread sẽ gây vấn đề loop
        # await rag.aexport_data(
        #     output_path=output_filepath,
        #     file_format=format,
        #     include_vector_data=include_vectors
        # )

        # logger.info(f"Successfully created export file: {output_filepath}")
        # return output_filepath
