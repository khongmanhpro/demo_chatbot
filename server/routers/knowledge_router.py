import aiofiles
import asyncio
import os
import traceback
import textwrap
from collections.abc import Mapping
from urllib.parse import quote, unquote

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from starlette.responses import FileResponse as StarletteFileResponse

from src.storage.db.models import User
from server.utils.auth_middleware import get_admin_user
from server.services.tasker import TaskContext, tasker
from src import config, knowledge_base
from src.knowledge.indexing import SUPPORTED_FILE_EXTENSIONS, is_supported_file_extension, process_file_to_markdown
from src.knowledge.utils import calculate_content_hash, merge_processing_params
from src.models.embed import test_embedding_model_status, test_all_embedding_models_status
from src.utils import hashstr, logger

knowledge = APIRouter(prefix="/knowledge", tags=["knowledge"])

# =============================================================================
# === Nhóm quản lý database ===
# =============================================================================


@knowledge.get("/databases")
async def get_databases(current_user: User = Depends(get_admin_user)):
    """Lấy tất cả knowledge base"""
    try:
        database = knowledge_base.get_databases()
        return database
    except Exception as e:
        logger.error(f"Lỗi khi lấy danh sách database {e}, {traceback.format_exc()}")
        return {"message": f"Lỗi khi lấy danh sách database {e}", "databases": []}


@knowledge.post("/databases")
async def create_database(
    database_name: str = Body(...),
    description: str = Body(...),
    embed_model_name: str = Body(...),
    kb_type: str = Body("lightrag"),
    additional_params: dict = Body({}),
    llm_info: dict = Body(None),
    current_user: User = Depends(get_admin_user),
):
    """Tạo knowledge base"""
    logger.debug(
        f"Create database {database_name} with kb_type {kb_type}, "
        f"additional_params {additional_params}, llm_info {llm_info}"
    )
    try:
        additional_params = {**(additional_params or {})}

        def normalize_reranker_config(kb: str, params: dict) -> None:
            reranker_cfg = params.get("reranker_config")
            if kb not in {"chroma", "milvus"}:
                if kb == "lightrag" and reranker_cfg:
                    logger.warning("LightRAG does not support reranker, ignoring reranker_config")
                    params.pop("reranker_config", None)
                return

            if not reranker_cfg:
                params["reranker_config"] = {
                    "enabled": False,
                    "model": "",
                    "recall_top_k": 50,
                    "final_top_k": 10,
                }
                return

            if not isinstance(reranker_cfg, Mapping):
                raise HTTPException(status_code=400, detail="reranker_config must be an object")

            enabled = bool(reranker_cfg.get("enabled", False))
            model = (reranker_cfg.get("model") or "").strip()
            recall_top_k = max(1, int(reranker_cfg.get("recall_top_k", 50)))
            final_top_k = max(1, int(reranker_cfg.get("final_top_k", 10)))

            if enabled:
                if not model:
                    raise HTTPException(status_code=400, detail="reranker_config.model is required when enabled")
                if model not in config.reranker_names:
                    raise HTTPException(status_code=400, detail=f"Unsupported reranker model: {model}")
                if final_top_k > recall_top_k:
                    logger.warning(
                        f"final_top_k ({final_top_k}) cannot exceed recall_top_k ({recall_top_k}); "
                        "adjusting recall_top_k to match final_top_k"
                    )
                    recall_top_k = final_top_k
            else:
                model = model if model in config.reranker_names else ""

            params["reranker_config"] = {
                "enabled": enabled,
                "model": model,
                "recall_top_k": recall_top_k,
                "final_top_k": final_top_k,
            }

        normalize_reranker_config(kb_type, additional_params)

        embed_info = config.embed_model_names[embed_model_name]
        database_info = await knowledge_base.create_database(
            database_name, description, kb_type=kb_type, embed_info=embed_info, llm_info=llm_info, **additional_params
        )

        # Cần tải lại tất cả agent vì công cụ đã được làm mới
        from src.agents import agent_manager

        await agent_manager.reload_all()

        return database_info
    except Exception as e:
        logger.error(f"Lỗi khi tạo database {e}, {traceback.format_exc()}")
        return {"message": f"Lỗi khi tạo database {e}", "status": "failed"}


@knowledge.get("/databases/{db_id}")
async def get_database_info(db_id: str, current_user: User = Depends(get_admin_user)):
    """Lấy thông tin chi tiết knowledge base"""
    database = knowledge_base.get_database_info(db_id)
    if database is None:
        raise HTTPException(status_code=404, detail="Database not found")
    return database


@knowledge.put("/databases/{db_id}")
async def update_database_info(
    db_id: str,
    name: str = Body(...),
    description: str = Body(...),
    llm_info: dict = Body(None),
    current_user: User = Depends(get_admin_user),
):
    """Cập nhật thông tin knowledge base"""
    logger.debug(f"Update database {db_id} info: {name}, {description}, llm_info: {llm_info}")
    try:
        database = await knowledge_base.update_database(db_id, name, description, llm_info)
        return {"message": "Cập nhật thành công", "database": database}
    except Exception as e:
        logger.error(f"Lỗi khi cập nhật database {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=400, detail=f"Lỗi khi cập nhật database: {e}")


@knowledge.delete("/databases/{db_id}")
async def delete_database(db_id: str, current_user: User = Depends(get_admin_user)):
    """Xóa knowledge base"""
    logger.debug(f"Delete database {db_id}")
    try:
        await knowledge_base.delete_database(db_id)

        # Cần tải lại tất cả agent vì công cụ đã được làm mới
        from src.agents import agent_manager

        await agent_manager.reload_all()

        return {"message": "Xóa thành công"}
    except Exception as e:
        logger.error(f"Lỗi khi xóa database {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=400, detail=f"Lỗi khi xóa database: {e}")


@knowledge.get("/databases/{db_id}/export")
async def export_database(
    db_id: str,
    format: str = Query("csv", enum=["csv", "xlsx", "md", "txt"]),
    include_vectors: bool = Query(False, description="Có bao gồm dữ liệu vector trong export không"),
    current_user: User = Depends(get_admin_user),
):
    """Export dữ liệu knowledge base"""
    logger.debug(f"Exporting database {db_id} with format {format}")
    try:
        file_path = await knowledge_base.export_data(db_id, format=format, include_vectors=include_vectors)

        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="Exported file not found.")

        media_types = {
            "csv": "text/csv",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "md": "text/markdown",
            "txt": "text/plain",
        }
        media_type = media_types.get(format, "application/octet-stream")

        return FileResponse(path=file_path, filename=os.path.basename(file_path), media_type=media_type)
    except NotImplementedError as e:
        logger.warning(f"A disabled feature was accessed: {e}")
        raise HTTPException(status_code=501, detail=str(e))
    except Exception as e:
        logger.error(f"Lỗi khi export database {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lỗi khi export database: {e}")


# =============================================================================
# === Nhóm quản lý tài liệu ===
# =============================================================================


@knowledge.post("/databases/{db_id}/documents")
async def add_documents(
    db_id: str, items: list[str] = Body(...), params: dict = Body(...), current_user: User = Depends(get_admin_user)
):
    """Thêm tài liệu vào knowledge base"""
    logger.debug(f"Add documents for db_id {db_id}: {items} {params=}")

    content_type = params.get("content_type", "file")

    # Kiểm tra an toàn: Xác thực đường dẫn file
    if content_type == "file":
        from src.knowledge.utils.kb_utils import validate_file_path

        for item in items:
            try:
                validate_file_path(item, db_id)
            except ValueError as e:
                raise HTTPException(status_code=403, detail=str(e))

    async def run_ingest(context: TaskContext):
        await context.set_message("Khởi tạo task")
        await context.set_progress(5.0, "Chuẩn bị xử lý tài liệu")

        total = len(items)
        processed_items = []

        try:
            # Xử lý từng tài liệu và cập nhật tiến độ
            for idx, item in enumerate(items, 1):
                await context.raise_if_cancelled()

                # Cập nhật tiến độ
                progress = 5.0 + (idx / total) * 90.0  # 5% ~ 95%
                await context.set_progress(progress, f"Đang xử lý tài liệu {idx}/{total}")

                try:
                    result = await knowledge_base.add_content(db_id, [item], params=params)
                    processed_items.extend(result)
                except Exception as doc_error:
                    logger.error(f"Document processing failed for {item}: {doc_error}")
                    error_type = "timeout" if isinstance(doc_error, TimeoutError) else "processing_error"
                    error_msg = "Xử lý quá thời gian" if isinstance(doc_error, TimeoutError) else "Xử lý thất bại"
                    processed_items.append(
                        {
                            "item": item,
                            "status": "failed",
                            "error": f"{error_msg}: {str(doc_error)}",
                            "error_type": error_type,
                        }
                    )

        except asyncio.CancelledError:
            await context.set_progress(100.0, "Task đã bị hủy")
            raise
        except Exception as task_error:
            # Xử lý các exception khác của task tổng thể (như thiếu bộ nhớ, lỗi mạng, v.v.)
            logger.exception(f"Task processing failed: {task_error}")
            await context.set_progress(100.0, f"Xử lý task thất bại: {str(task_error)}")
            # Đánh dấu tất cả các tài liệu chưa xử lý là thất bại
            for item in items[len(processed_items) :]:
                processed_items.append(
                    {
                        "item": item,
                        "status": "failed",
                        "error": f"Task thất bại: {str(task_error)}",
                        "error_type": "task_failed",
                    }
                )
            raise

        item_type = "URL" if content_type == "url" else "File"
        failed_count = len([_p for _p in processed_items if _p.get("status") == "failed"])
        summary = {
            "db_id": db_id,
            "item_type": item_type,
            "submitted": len(processed_items),
            "failed": failed_count,
        }
        message = f"{item_type} xử lý hoàn tất, thất bại {failed_count} cái" if failed_count else f"{item_type} xử lý hoàn tất"
        await context.set_result(summary | {"items": processed_items})
        await context.set_progress(100.0, message)
        return summary | {"items": processed_items}

    try:
        task = await tasker.enqueue(
            name=f"Xử lý tài liệu knowledge base({db_id})",
            task_type="knowledge_ingest",
            payload={
                "db_id": db_id,
                "items": items,
                "params": params,
                "content_type": content_type,
            },
            coroutine=run_ingest,
        )
        return {
            "message": "Task đã được gửi, vui lòng xem tiến độ trong task center",
            "status": "queued",
            "task_id": task.id,
        }
    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to enqueue {content_type}s: {e}, {traceback.format_exc()}")
        return {"message": f"Failed to enqueue task: {e}", "status": "failed"}


@knowledge.get("/databases/{db_id}/documents/{doc_id}")
async def get_document_info(db_id: str, doc_id: str, current_user: User = Depends(get_admin_user)):
    """Lấy thông tin chi tiết tài liệu (bao gồm thông tin cơ bản và thông tin nội dung)"""
    logger.debug(f"GET document {doc_id} info in {db_id}")

    try:
        info = await knowledge_base.get_file_info(db_id, doc_id)
        return info
    except Exception as e:
        logger.error(f"Failed to get file info, {e}, {db_id=}, {doc_id=}, {traceback.format_exc()}")
        return {"message": "Failed to get file info", "status": "failed"}


@knowledge.get("/databases/{db_id}/documents/{doc_id}/basic")
async def get_document_basic_info(db_id: str, doc_id: str, current_user: User = Depends(get_admin_user)):
    """Lấy thông tin cơ bản tài liệu (chỉ metadata)"""
    logger.debug(f"GET document {doc_id} basic info in {db_id}")

    try:
        info = await knowledge_base.get_file_basic_info(db_id, doc_id)
        return info
    except Exception as e:
        logger.error(f"Failed to get file basic info, {e}, {db_id=}, {doc_id=}, {traceback.format_exc()}")
        return {"message": "Failed to get file basic info", "status": "failed"}


@knowledge.get("/databases/{db_id}/documents/{doc_id}/content")
async def get_document_content(db_id: str, doc_id: str, current_user: User = Depends(get_admin_user)):
    """Lấy thông tin nội dung tài liệu (chunks và lines)"""
    logger.debug(f"GET document {doc_id} content in {db_id}")

    try:
        info = await knowledge_base.get_file_content(db_id, doc_id)
        return info
    except Exception as e:
        logger.error(f"Failed to get file content, {e}, {db_id=}, {doc_id=}, {traceback.format_exc()}")
        return {"message": "Failed to get file content", "status": "failed"}


@knowledge.delete("/databases/{db_id}/documents/{doc_id}")
async def delete_document(db_id: str, doc_id: str, current_user: User = Depends(get_admin_user)):
    """Xóa tài liệu"""
    logger.debug(f"DELETE document {doc_id} info in {db_id}")
    try:
        await knowledge_base.delete_file(db_id, doc_id)
        return {"message": "Xóa thành công"}
    except Exception as e:
        logger.error(f"Lỗi khi xóa tài liệu {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=400, detail=f"Lỗi khi xóa tài liệu: {e}")


@knowledge.post("/databases/{db_id}/documents/rechunks")
async def rechunks_documents(
    db_id: str, file_ids: list[str] = Body(...), params: dict = Body(...), current_user: User = Depends(get_admin_user)
):
    """Chia lại khối tài liệu"""
    logger.debug(f"Rechunks documents for db_id {db_id}: {file_ids} {params=}")

    async def run_rechunks(context: TaskContext):
        await context.set_message("Khởi tạo task")
        await context.set_progress(5.0, "Chuẩn bị chia lại khối tài liệu")

        total = len(file_ids)
        processed_items = []

        try:
            # Xử lý từng document và cập nhật tiến độ
            for idx, file_id in enumerate(file_ids, 1):
                await context.raise_if_cancelled()

                # Cập nhật tiến độ
                progress = 5.0 + (idx / total) * 90.0  # 5% ~ 95%
                await context.set_progress(progress, f"Đang chia lại khối document {idx}/{total}")

                # Lấy tham số xử lý từ metadata của document
                metadata_params = None
                try:
                    file_info = await knowledge_base.get_file_basic_info(db_id, file_id)
                    metadata_params = file_info.get("meta", {}).get("processing_params")
                except Exception as meta_error:
                    logger.warning(f"Failed to get metadata for file {file_id}: {meta_error}")

                # Gộp tham số: ưu tiên tham số từ request, thiếu thì dùng tham số từ metadata
                merged_params = merge_processing_params(metadata_params, params)

                # Xử lý từng document
                try:
                    result = await knowledge_base.update_content(db_id, [file_id], params=merged_params)
                    processed_items.extend(result)
                except Exception as doc_error:
                    # Xử lý tất cả exception khi xử lý từng document (bao gồm timeout)
                    logger.error(f"Document rechunking failed for {file_id}: {doc_error}")

                    # Kiểm tra xem có phải exception timeout không
                    error_type = "timeout" if isinstance(doc_error, TimeoutError) else "processing_error"
                    error_msg = "Xử lý timeout" if isinstance(doc_error, TimeoutError) else "Xử lý thất bại"

                    processed_items.append(
                        {
                            "file_id": file_id,
                            "status": "failed",
                            "error": f"{error_msg}: {str(doc_error)}",
                            "error_type": error_type,
                        }
                    )

        except asyncio.CancelledError:
            await context.set_progress(100.0, "Task đã bị hủy")
            raise
        except Exception as task_error:
            # Xử lý các exception khác của toàn bộ task (như thiếu bộ nhớ, lỗi mạng, v.v.)
            logger.exception(f"Task rechunking failed: {task_error}")
            await context.set_progress(100.0, f"Xử lý task thất bại: {str(task_error)}")
            # Đánh dấu tất cả các document chưa xử lý là thất bại
            for file_id in file_ids[len(processed_items) :]:
                processed_items.append(
                    {
                        "file_id": file_id,
                        "status": "failed",
                        "error": f"Task thất bại: {str(task_error)}",
                        "error_type": "task_failed",
                    }
                )
            raise

        failed_count = len([_p for _p in processed_items if _p.get("status") == "failed"])
        summary = {
            "db_id": db_id,
            "submitted": len(processed_items),
            "failed": failed_count,
        }
        message = f"Chia lại khối document hoàn tất, thất bại {failed_count} file" if failed_count else "Chia lại khối document hoàn tất"
        await context.set_result(summary | {"items": processed_items})
        await context.set_progress(100.0, message)
        return summary | {"items": processed_items}

    try:
        task = await tasker.enqueue(
            name=f"Chia lại khối document({db_id})",
            task_type="knowledge_rechunks",
            payload={
                "db_id": db_id,
                "file_ids": file_ids,
                "params": params,
            },
            coroutine=run_rechunks,
        )
        return {
            "message": "Task đã được gửi, vui lòng xem tiến độ trong task center",
            "status": "queued",
            "task_id": task.id,
        }
    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to enqueue rechunks task: {e}, {traceback.format_exc()}")
        return {"message": f"Failed to enqueue task: {e}", "status": "failed"}


@knowledge.get("/databases/{db_id}/documents/{doc_id}/download")
async def download_document(db_id: str, doc_id: str, request: Request, current_user: User = Depends(get_admin_user)):
    """Tải file gốc"""
    logger.debug(f"Download document {doc_id} from {db_id}")
    try:
        file_info = await knowledge_base.get_file_basic_info(db_id, doc_id)
        if not file_info:
            raise HTTPException(status_code=404, detail="File not found")

        file_path = file_info.get("meta", {}).get("path")
        if not file_path:
            raise HTTPException(status_code=404, detail="File path not found in metadata")

        # Kiểm tra an toàn: xác thực đường dẫn file
        from src.knowledge.utils.kb_utils import validate_file_path

        try:
            normalized_path = validate_file_path(file_path, db_id)
        except ValueError as e:
            raise HTTPException(status_code=403, detail=str(e))

        if not os.path.exists(normalized_path):
            raise HTTPException(status_code=404, detail=f"File not found on disk: {file_info=}")

        # Lấy extension file và MIME type, decode tên file được URL encode
        filename = file_info.get("meta", {}).get("filename", "file")
        logger.debug(f"Original filename from database: {filename}")

        # Decode tên file được URL encode (nếu có)
        try:
            decoded_filename = unquote(filename, encoding="utf-8")
            logger.debug(f"Decoded filename: {decoded_filename}")
        except Exception as e:
            logger.debug(f"Failed to decode filename {filename}: {e}")
            decoded_filename = filename  # Nếu decode thất bại, sử dụng tên file gốc

        _, ext = os.path.splitext(decoded_filename)

        media_types = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".doc": "application/msword",
            ".txt": "text/plain",
            ".md": "text/markdown",
            ".json": "application/json",
            ".csv": "text/csv",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".xls": "application/vnd.ms-excel",
            ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            ".ppt": "application/vnd.ms-powerpoint",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".bmp": "image/bmp",
            ".svg": "image/svg+xml",
            ".zip": "application/zip",
            ".rar": "application/x-rar-compressed",
            ".7z": "application/x-7z-compressed",
            ".tar": "application/x-tar",
            ".gz": "application/gzip",
            ".html": "text/html",
            ".htm": "text/html",
            ".xml": "text/xml",
            ".css": "text/css",
            ".js": "application/javascript",
            ".py": "text/x-python",
            ".java": "text/x-java-source",
            ".cpp": "text/x-c++src",
            ".c": "text/x-csrc",
            ".h": "text/x-chdr",
            ".hpp": "text/x-c++hdr",
        }
        media_type = media_types.get(ext.lower(), "application/octet-stream")

        # Tạo FileResponse tùy chỉnh, tránh vấn đề encoding tên file
        response = StarletteFileResponse(path=normalized_path, media_type=media_type)

        # Xử lý đúng HTTP header cho tên file tiếng Việt/Trung
        # HTTP header chỉ có thể chứa ký tự ASCII, nên cần encode tên file tiếng Việt/Trung
        try:
            # Thử sử dụng ASCII encoding (phù hợp với tên file tiếng Anh)
            decoded_filename.encode("ascii")
            # Nếu thành công, sử dụng trực tiếp định dạng đơn giản
            response.headers["Content-Disposition"] = f'attachment; filename="{decoded_filename}"'
        except UnicodeEncodeError:
            # Nếu chứa ký tự non-ASCII (như tiếng Việt/Trung), sử dụng định dạng RFC 2231
            encoded_filename = quote(decoded_filename.encode("utf-8"))
            response.headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{encoded_filename}"

        return response
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Download file thất bại: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Download thất bại: {e}")


# =============================================================================
# === Nhóm query ===
# =============================================================================


@knowledge.post("/databases/{db_id}/query")
async def query_knowledge_base(
    db_id: str, query: str = Body(...), meta: dict = Body(...), current_user: User = Depends(get_admin_user)
):
    """Query knowledge base"""
    logger.debug(f"Query knowledge base {db_id}: {query}")
    try:
        result = await knowledge_base.aquery(query, db_id=db_id, **meta)
        return {"result": result, "status": "success"}
    except Exception as e:
        logger.error(f"Query knowledge base thất bại {e}, {traceback.format_exc()}")
        return {"message": f"Query knowledge base thất bại: {e}", "status": "failed"}


@knowledge.post("/databases/{db_id}/query-test")
async def query_test(
    db_id: str, query: str = Body(...), meta: dict = Body(...), current_user: User = Depends(get_admin_user)
):
    """Test query knowledge base"""
    logger.debug(f"Query test in {db_id}: {query}")
    try:
        result = await knowledge_base.aquery(query, db_id=db_id, **meta)
        return result
    except Exception as e:
        logger.error(f"Test query thất bại {e}, {traceback.format_exc()}")
        return {"message": f"Test query thất bại: {e}", "status": "failed"}


@knowledge.get("/databases/{db_id}/query-params")
async def get_knowledge_base_query_params(db_id: str, current_user: User = Depends(get_admin_user)):
    """Lấy query params cụ thể theo loại knowledge base"""
    try:
        # Lấy thông tin database
        db_info = knowledge_base.get_database_info(db_id)
        if not db_info:
            raise HTTPException(status_code=404, detail="Database not found")

        kb_type = db_info.get("kb_type", "lightrag")
        metadata = db_info.get("metadata", {}) or {}
        reranker_config = metadata.get("reranker_config", {}) or {}
        reranker_enabled = bool(reranker_config.get("enabled", False))

        # Trả về query params khác nhau tùy theo loại knowledge base
        if kb_type == "lightrag":
            params = {
                "type": "lightrag",
                "options": [
                    {
                        "key": "mode",
                        "label": "Chế độ retrieval",
                        "type": "select",
                        "default": "mix",
                        "options": [
                            {"value": "local", "label": "Local", "description": "Thông tin liên quan đến context"},
                            {"value": "global", "label": "Global", "description": "Kiến thức toàn cục"},
                            {"value": "hybrid", "label": "Hybrid", "description": "Kết hợp local và global"},
                            {"value": "naive", "label": "Naive", "description": "Tìm kiếm cơ bản"},
                            {"value": "mix", "label": "Mix", "description": "Kết hợp knowledge graph và vector retrieval"},
                        ],
                    },
                    {
                        "key": "only_need_context",
                        "label": "Chỉ sử dụng context",
                        "type": "boolean",
                        "default": True,
                        "description": "Chỉ trả về context, không tạo câu trả lời",
                    },
                    {
                        "key": "only_need_prompt",
                        "label": "Chỉ sử dụng prompt",
                        "type": "boolean",
                        "default": False,
                        "description": "Chỉ trả về prompt, không thực hiện retrieval",
                    },
                    {
                        "key": "top_k",
                        "label": "TopK",
                        "type": "number",
                        "default": 10,
                        "min": 1,
                        "max": 100,
                        "description": "Số lượng kết quả tối đa trả về",
                    },
                ],
            }
        elif kb_type == "chroma":
            top_k_default = reranker_config.get("final_top_k", 10)
            params_list = [
                {
                    "key": "top_k",
                    "label": "TopK",
                    "type": "number",
                    "default": top_k_default,
                    "min": 1,
                    "max": 100,
                    "description": "Số lượng kết quả tối đa trả về",
                },
                {
                    "key": "similarity_threshold",
                    "label": "Ngưỡng similarity",
                    "type": "number",
                    "default": 0.0,
                    "min": 0.0,
                    "max": 1.0,
                    "step": 0.1,
                    "description": "Lọc các kết quả có similarity thấp hơn giá trị này",
                },
                {
                    "key": "include_distances",
                    "label": "Hiển thị similarity",
                    "type": "boolean",
                    "default": True,
                    "description": "Hiển thị điểm similarity trong kết quả",
                },
                {
                    "key": "use_reranker",
                    "label": "Bật reranker",
                    "type": "boolean",
                    "default": reranker_enabled,
                    "description": "Có sử dụng reranker model để sắp xếp lại kết quả retrieval không",
                },
                {
                    "key": "recall_top_k",
                    "label": "Số lượng recall",
                    "type": "number",
                    "default": reranker_config.get("recall_top_k", 50),
                    "min": 10,
                    "max": 200,
                    "description": "Số lượng candidate từ vector retrieval khi bật reranker",
                },
            ]

            if config.reranker_names:
                params_list.append(
                    {
                        "key": "reranker_model",
                        "label": "Reranker model",
                        "type": "select",
                        "default": reranker_config.get("model", ""),
                        "options": [
                            {"label": info.name, "value": model_id} for model_id, info in config.reranker_names.items()
                        ],
                        "description": "Ghi đè cấu hình mặc định, chọn reranker model cho query này",
                    }
                )

            params = {"type": "chroma", "options": params_list}
        elif kb_type == "milvus":
            top_k_default = reranker_config.get("final_top_k", 10)
            params_list = [
                {
                    "key": "top_k",
                    "label": "TopK",
                    "type": "number",
                    "default": top_k_default,
                    "min": 1,
                    "max": 100,
                    "description": "Số lượng kết quả tối đa trả về",
                },
                {
                    "key": "similarity_threshold",
                    "label": "Ngưỡng similarity",
                    "type": "number",
                    "default": 0.0,
                    "min": 0.0,
                    "max": 1.0,
                    "step": 0.1,
                    "description": "Lọc các kết quả có similarity thấp hơn giá trị này",
                },
                {
                    "key": "include_distances",
                    "label": "Hiển thị similarity",
                    "type": "boolean",
                    "default": True,
                    "description": "Hiển thị điểm similarity trong kết quả",
                },
                {
                    "key": "metric_type",
                    "label": "Loại distance metric",
                    "type": "select",
                    "default": "COSINE",
                    "options": [
                        {"value": "COSINE", "label": "Cosine similarity", "description": "Phù hợp với semantic similarity của text"},
                        {"value": "L2", "label": "Euclidean distance", "description": "Phù hợp với dữ liệu số"},
                        {"value": "IP", "label": "Inner product", "description": "Phù hợp với vector đã chuẩn hóa"},
                    ],
                    "description": "Phương pháp tính vector similarity",
                },
                {
                    "key": "use_reranker",
                    "label": "Bật reranker",
                    "type": "boolean",
                    "default": reranker_enabled,
                    "description": "Có sử dụng reranker model để sắp xếp lại kết quả retrieval không",
                },
                {
                    "key": "recall_top_k",
                    "label": "Số lượng recall",
                    "type": "number",
                    "default": reranker_config.get("recall_top_k", 50),
                    "min": 10,
                    "max": 200,
                    "description": "Số lượng candidate từ vector retrieval khi bật reranker",
                },
            ]

            if config.reranker_names:
                params_list.append(
                    {
                        "key": "reranker_model",
                        "label": "Reranker model",
                        "type": "select",
                        "default": reranker_config.get("model", ""),
                        "options": [
                            {"label": info.name, "value": model_id} for model_id, info in config.reranker_names.items()
                        ],
                        "description": "Ghi đè cấu hình mặc định, chọn reranker model cho query này",
                    }
                )

            params = {"type": "milvus", "options": params_list}
        elif kb_type == "llamaindex":
            params = {
                "type": "llamaindex",
                "options": [
                    {
                        "key": "top_k",
                        "label": "TopK",
                        "type": "number",
                        "default": 10,
                        "min": 1,
                        "max": 100,
                        "description": "Số lượng kết quả tối đa trả về",
                    },
                ],
            }
        else:
            # Loại không xác định, trả về params cơ bản
            params = {
                "type": "unknown",
                "options": [
                    {
                        "key": "top_k",
                        "label": "TopK",
                        "type": "number",
                        "default": 10,
                        "min": 1,
                        "max": 100,
                        "description": "Số lượng kết quả tối đa trả về",
                    }
                ],
            }

        return {"params": params, "message": "success"}

    except Exception as e:
        logger.error(f"Lấy query params của knowledge base thất bại {e}, {traceback.format_exc()}")
        return {"message": f"Lấy query params của knowledge base thất bại {e}", "params": {}}


# =============================================================================
# === AI tạo câu hỏi mẫu ===
# =============================================================================


SAMPLE_QUESTIONS_SYSTEM_PROMPT = """Bạn là một chuyên gia test QA cho knowledge base.

Nhiệm vụ của bạn là tạo các câu hỏi test có giá trị dựa trên danh sách file trong knowledge base.

Yêu cầu:
1. Câu hỏi phải cụ thể, có mục tiêu, dựa trên tên file và loại file để suy đoán nội dung có thể có
2. Câu hỏi phải bao quát các khía cạnh và độ khó khác nhau
3. Câu hỏi phải ngắn gọn, rõ ràng, phù hợp cho test retrieval
4. Câu hỏi phải đa dạng, bao gồm truy vấn sự kiện, giải thích khái niệm, hướng dẫn thao tác, v.v.
5. Độ dài câu hỏi từ 10-30 từ
6. Trả về trực tiếp định dạng JSON array, không cần giải thích khác

Định dạng trả về:
```json
{
  "questions": [
    "Câu hỏi 1?",
    "Câu hỏi 2?",
    "Câu hỏi 3?"
  ]
}
```
"""


@knowledge.post("/databases/{db_id}/sample-questions")
async def generate_sample_questions(
    db_id: str,
    request_body: dict = Body(...),
    current_user: User = Depends(get_admin_user),
):
    """
    AI tạo câu hỏi test cho knowledge base

    Args:
        db_id: ID knowledge base
        request_body: Request body, chứa field count

    Returns:
        Danh sách câu hỏi được tạo
    """
    try:
        from src.models import select_model
        import json

        # Trích xuất tham số từ request body
        count = request_body.get("count", 10)

        # Lấy thông tin knowledge base
        db_info = knowledge_base.get_database_info(db_id)
        if not db_info:
            raise HTTPException(status_code=404, detail=f"Knowledge base {db_id} không tồn tại")

        db_name = db_info.get("name", "")
        all_files = db_info.get("files", {})

        if not all_files:
            raise HTTPException(status_code=400, detail="Knowledge base không có file")

        # Thu thập thông tin file
        files_info = []
        for file_id, file_info in all_files.items():
            files_info.append(
                {
                    "filename": file_info.get("filename", ""),
                    "type": file_info.get("type", ""),
                }
            )

        # Xây dựng AI prompt
        system_prompt = SAMPLE_QUESTIONS_SYSTEM_PROMPT

        # Xây dựng user message
        files_text = "\n".join(
            [
                f"- {f['filename']} ({f['type']})"
                for f in files_info[:20]  # Liệt kê tối đa 20 file
            ]
        )

        file_count_text = f" (tổng cộng {len(files_info)} file)" if len(files_info) > 20 else ""

        user_message = textwrap.dedent(f"""Vui lòng tạo {count} câu hỏi test cho knowledge base "{db_name}".

            Danh sách file trong knowledge base{file_count_text}:
            {files_text}

            Vui lòng dựa trên tên và loại của các file này, tạo {count} câu hỏi test có giá trị.""")

        # Gọi AI để tạo
        logger.info(f"Bắt đầu tạo câu hỏi cho knowledge base, knowledge base: {db_name}, số file: {len(files_info)}, số câu hỏi: {count}")

        # Chọn model và gọi
        model = select_model()
        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_message}]
        response = model.call(messages, stream=False)

        # Parse JSON trả về từ AI
        try:
            # Trích xuất nội dung JSON
            content = response.content if hasattr(response, "content") else str(response)

            # Thử trích xuất JSON từ markdown code block
            if "```json" in content:
                json_start = content.find("```json") + 7
                json_end = content.find("```", json_start)
                content = content[json_start:json_end].strip()
            elif "```" in content:
                json_start = content.find("```") + 3
                json_end = content.find("```", json_start)
                content = content[json_start:json_end].strip()

            questions_data = json.loads(content)
            questions = questions_data.get("questions", [])

            if not questions or not isinstance(questions, list):
                raise ValueError("Định dạng câu hỏi AI trả về không đúng")

            logger.info(f"Đã tạo thành công {len(questions)} câu hỏi")

            # Lưu câu hỏi vào metadata của knowledge base
            try:
                async with knowledge_base._metadata_lock:
                    # Đảm bảo metadata của knowledge base tồn tại
                    if db_id not in knowledge_base.global_databases_meta:
                        knowledge_base.global_databases_meta[db_id] = {}
                    # Lưu câu hỏi vào knowledge base tương ứng
                    knowledge_base.global_databases_meta[db_id]["sample_questions"] = questions
                    knowledge_base._save_global_metadata()
                    logger.info(f"Đã lưu thành công {len(questions)} câu hỏi vào knowledge base {db_id}")
            except Exception as save_error:
                logger.error(f"Lưu câu hỏi thất bại: {save_error}")

            return {
                "message": "success",
                "questions": questions,
                "count": len(questions),
                "db_id": db_id,
                "db_name": db_name,
            }

        except json.JSONDecodeError as e:
            logger.error(f"Parse JSON từ AI thất bại: {e}, nội dung gốc: {content}")
            raise HTTPException(status_code=500, detail=f"Định dạng AI trả về sai: {str(e)}")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Tạo câu hỏi cho knowledge base thất bại: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Tạo câu hỏi thất bại: {str(e)}")


@knowledge.get("/databases/{db_id}/sample-questions")
async def get_sample_questions(db_id: str, current_user: User = Depends(get_admin_user)):
    """
    Lấy câu hỏi test của knowledge base

    Args:
        db_id: ID knowledge base

    Returns:
        Danh sách câu hỏi
    """
    try:
        # Đọc trực tiếp từ global metadata
        if db_id not in knowledge_base.global_databases_meta:
            raise HTTPException(status_code=404, detail=f"Knowledge base {db_id} không tồn tại")

        db_meta = knowledge_base.global_databases_meta[db_id]
        questions = db_meta.get("sample_questions", [])

        if not questions:
            raise HTTPException(status_code=404, detail="Knowledge base này chưa có câu hỏi test")

        return {
            "message": "success",
            "questions": questions,
            "count": len(questions),
            "db_id": db_id,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Lấy câu hỏi của knowledge base thất bại: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lấy câu hỏi thất bại: {str(e)}")


# =============================================================================
# === Nhóm quản lý file ===
# =============================================================================


@knowledge.post("/files/upload")
async def upload_file(
    file: UploadFile = File(...),
    db_id: str | None = Query(None),
    allow_jsonl: bool = Query(False),
    current_user: User = Depends(get_admin_user),
):
    """Upload file"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No selected file")

    logger.debug(f"Received upload file with filename: {file.filename}")

    ext = os.path.splitext(file.filename)[1].lower()

    if ext == ".jsonl":
        if allow_jsonl is not True or db_id is not None:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")
    elif not (is_supported_file_extension(file.filename) or ext == ".zip"):
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    # Lấy đường dẫn upload dựa trên db_id, nếu db_id là None thì dùng đường dẫn mặc định
    if db_id:
        upload_dir = knowledge_base.get_db_upload_path(db_id)
    else:
        upload_dir = os.path.join(config.save_dir, "database", "uploads")

    basename, ext = os.path.splitext(file.filename)
    filename = f"{basename}_{hashstr(basename, 4, with_salt=True)}{ext}".lower()
    file_path = os.path.join(upload_dir, filename)

    # Thực thi thao tác file system đồng bộ trong thread pool, tránh block event loop
    await asyncio.to_thread(os.makedirs, upload_dir, exist_ok=True)

    file_bytes = await file.read()

    # Thực thi thao tác tính toán nặng trong thread pool, tránh block event loop
    content_hash = await asyncio.to_thread(calculate_content_hash, file_bytes)

    # Thực thi database query đồng bộ trong thread pool, tránh block event loop
    file_exists = await asyncio.to_thread(knowledge_base.file_existed_in_db, db_id, content_hash)
    if file_exists:
        raise HTTPException(
            status_code=409,
            detail="File có cùng nội dung đã tồn tại trong database, File with the same content already exists in this database",
        )

    # Sử dụng async file write, tránh block event loop
    async with aiofiles.open(file_path, "wb") as buffer:
        await buffer.write(file_bytes)

    return {
        "message": "File successfully uploaded",
        "file_path": file_path,
        "db_id": db_id,
        "content_hash": content_hash,
    }


@knowledge.get("/files/supported-types")
async def get_supported_file_types(current_user: User = Depends(get_admin_user)):
    """Lấy các loại file được hỗ trợ hiện tại"""
    return {"message": "success", "file_types": sorted(SUPPORTED_FILE_EXTENSIONS)}


@knowledge.post("/files/markdown")
async def mark_it_down(file: UploadFile = File(...), current_user: User = Depends(get_admin_user)):
    """Gọi process_file_to_markdown từ src.knowledge.indexing để parse thành markdown, tham số là file, cần quyền admin"""
    try:
        content = await file.read()
        markdown_content = await process_file_to_markdown(content)
        return {"markdown_content": markdown_content, "message": "success"}
    except Exception as e:
        logger.error(f"Parse file thất bại {e}, {traceback.format_exc()}")
        return {"message": f"Parse file thất bại {e}", "markdown_content": ""}


# =============================================================================
# === Nhóm loại knowledge base ===
# =============================================================================


@knowledge.get("/types")
async def get_knowledge_base_types(current_user: User = Depends(get_admin_user)):
    """Lấy các loại knowledge base được hỗ trợ"""
    try:
        kb_types = knowledge_base.get_supported_kb_types()
        return {"kb_types": kb_types, "message": "success"}
    except Exception as e:
        logger.error(f"Lấy loại knowledge base thất bại {e}, {traceback.format_exc()}")
        return {"message": f"Lấy loại knowledge base thất bại {e}", "kb_types": {}}


@knowledge.get("/stats")
async def get_knowledge_base_statistics(current_user: User = Depends(get_admin_user)):
    """Lấy thống kê knowledge base"""
    try:
        stats = knowledge_base.get_statistics()
        return {"stats": stats, "message": "success"}
    except Exception as e:
        logger.error(f"Lấy thống kê knowledge base thất bại {e}, {traceback.format_exc()}")
        return {"message": f"Lấy thống kê knowledge base thất bại {e}", "stats": {}}


# =============================================================================
# === Nhóm kiểm tra trạng thái Embedding model ===
# =============================================================================


@knowledge.get("/embedding-models/{model_id}/status")
async def get_embedding_model_status(model_id: str, current_user: User = Depends(get_admin_user)):
    """Lấy trạng thái của embedding model được chỉ định"""
    logger.debug(f"Checking embedding model status: {model_id}")
    try:
        status = await test_embedding_model_status(model_id)
        return {"status": status, "message": "success"}
    except Exception as e:
        logger.error(f"Lấy trạng thái embedding model thất bại {model_id}: {e}, {traceback.format_exc()}")
        return {
            "message": f"Lấy trạng thái embedding model thất bại: {e}",
            "status": {"model_id": model_id, "status": "error", "message": str(e)},
        }


@knowledge.get("/embedding-models/status")
async def get_all_embedding_models_status(current_user: User = Depends(get_admin_user)):
    """Lấy trạng thái của tất cả embedding models"""
    logger.debug("Checking all embedding models status")
    try:
        status = await test_all_embedding_models_status()
        return {"status": status, "message": "success"}
    except Exception as e:
        logger.error(f"Lấy trạng thái tất cả embedding models thất bại: {e}, {traceback.format_exc()}")
        return {"message": f"Lấy trạng thái tất cả embedding models thất bại: {e}", "status": {"models": {}, "total": 0, "available": 0}}
