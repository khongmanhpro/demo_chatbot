"""
Mindmap router module

Cung cấp các API interface liên quan đến mindmap, bao gồm:
- Lấy danh sách file knowledge base
- AI tạo mindmap
- Lưu và tải cấu hình mindmap
"""

import json
import traceback
import textwrap

from fastapi import APIRouter, Body, Depends, HTTPException

from src.storage.db.models import User
from server.utils.auth_middleware import get_admin_user
from src import knowledge_base
from src.models import select_model
from src.utils import logger

mindmap = APIRouter(prefix="/mindmap", tags=["mindmap"])


# =============================================================================
# === Lấy danh sách file knowledge base ===
# =============================================================================
MINDMAP_SYSTEM_PROMPT = """Bạn là một trợ lý chuyên nghiệp trong việc tổ chức kiến thức.

Nhiệm vụ của bạn là phân tích danh sách file mà người dùng cung cấp, tạo ra một cấu trúc mindmap có phân cấp rõ ràng.

**Quy tắc cốt lõi: Mỗi tên file chỉ được xuất hiện một lần! Không được lặp lại!**

Yêu cầu:
1. Mindmap phải có cấu trúc phân cấp rõ ràng (2-4 tầng)
2. Node gốc là tên knowledge base
3. Tầng đầu tiên là các phân loại chính (ví dụ: tài liệu kỹ thuật, quy định, tài nguyên dữ liệu, v.v.)
4. Tầng thứ hai là các phân loại con
5. **Các node lá phải là tên file cụ thể**
6. **Mỗi tên file trong toàn bộ mindmap chỉ được xuất hiện một lần, không được lặp lại!**
7. Nếu một file có thể thuộc nhiều phân loại, chỉ chọn một phân loại phù hợp nhất để đặt
8. Sử dụng emoji phù hợp để tăng khả năng đọc
9. Trả về định dạng JSON, tuân theo cấu trúc sau:

```json
{
  "content": "Tên knowledge base",
  "children": [
    {
      "content": "🎯 Phân loại chính 1",
      "children": [
        {
          "content": "Phân loại con 1.1",
          "children": [
            {"content": "Tên file 1.txt", "children": []},
            {"content": "Tên file 2.pdf", "children": []}
          ]
        }
      ]
    },
    {
      "content": "💻 Phân loại chính 2",
      "children": [
        {"content": "Tên file 3.docx", "children": []},
        {"content": "Tên file 4.md", "children": []}
      ]
    }
  ]
}
```

**Ràng buộc quan trọng:**
- Mỗi tên file trong toàn bộ JSON chỉ được xuất hiện một lần
- Không phân loại theo nhiều chiều dẫn đến file bị lặp lại
- Chọn chiều phân loại chính và phù hợp nhất
- children của mỗi node lá phải là mảng rỗng []
- Tên phân loại phải ngắn gọn, rõ ràng
- Sử dụng emoji để tăng hiệu ứng trực quan
"""


@mindmap.get("/databases/{db_id}/files")
async def get_database_files(db_id: str, current_user: User = Depends(get_admin_user)):
    """
    Lấy danh sách tất cả các file của knowledge base được chỉ định

    Args:
        db_id: ID knowledge base

    Returns:
        Thông tin danh sách file
    """
    try:
        # Lấy thông tin chi tiết knowledge base
        db_info = knowledge_base.get_database_info(db_id)

        if not db_info:
            raise HTTPException(status_code=404, detail=f"Knowledge base {db_id} không tồn tại")

        # Trích xuất thông tin file
        files = db_info.get("files", {})

        # Chuyển đổi sang định dạng danh sách
        file_list = []
        for file_id, file_info in files.items():
            file_list.append(
                {
                    "file_id": file_id,
                    "filename": file_info.get("filename", ""),
                    "type": file_info.get("type", ""),
                    "status": file_info.get("status", ""),
                    "created_at": file_info.get("created_at", ""),
                }
            )

        return {
            "message": "success",
            "db_id": db_id,
            "db_name": db_info.get("name", ""),
            "files": file_list,
            "total": len(file_list),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Lấy danh sách file knowledge base thất bại: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lấy danh sách file thất bại: {str(e)}")


# =============================================================================
# === AI tạo mindmap ===
# =============================================================================


@mindmap.post("/generate")
async def generate_mindmap(
    db_id: str = Body(..., description="Knowledge base ID"),
    file_ids: list[str] = Body(default=[], description="Danh sách file ID được chọn"),
    user_prompt: str = Body(default="", description="Prompt tùy chỉnh của người dùng"),
    current_user: User = Depends(get_admin_user),
):
    """
    Sử dụng AI phân tích file knowledge base, tạo cấu trúc mindmap

    Args:
        db_id: ID knowledge base
        file_ids: Danh sách file ID được chọn (rỗng thì sử dụng tất cả file)
        user_prompt: Prompt tùy chỉnh của người dùng

    Returns:
        Dữ liệu mindmap định dạng Markmap
    """
    try:
        # Lấy thông tin knowledge base
        db_info = knowledge_base.get_database_info(db_id)

        if not db_info:
            raise HTTPException(status_code=404, detail=f"Knowledge base {db_id} không tồn tại")

        db_name = db_info.get("name", "Knowledge base")
        all_files = db_info.get("files", {})

        # Nếu không chỉ định file, sử dụng tất cả file
        if not file_ids:
            file_ids = list(all_files.keys())

        if not file_ids:
            raise HTTPException(status_code=400, detail="Knowledge base không có file")

        # Giới hạn số lượng file không quá 20, nếu vượt quá thì chọn 20 file đầu tiên
        if len(file_ids) > 20:
            original_count = len(file_ids)
            file_ids = file_ids[:20]
            logger.info(f"Số lượng file vượt quá giới hạn, đã chọn 20 file đầu tiên từ {original_count} file để tạo mindmap")

        # Thu thập thông tin file
        files_info = []
        for file_id in file_ids:
            if file_id in all_files:
                file_info = all_files[file_id]
                files_info.append(
                    {
                        "filename": file_info.get("filename", ""),
                        "type": file_info.get("type", ""),
                    }
                )

        if not files_info:
            raise HTTPException(status_code=400, detail="Các file được chọn không tồn tại")

        # Xây dựng prompt cho AI
        system_prompt = MINDMAP_SYSTEM_PROMPT

        # Xây dựng tin nhắn người dùng
        files_text = "\n".join([f"- {f['filename']} ({f['type']})" for f in files_info])

        user_message = textwrap.dedent(f"""Hãy tạo cấu trúc mindmap cho knowledge base "{db_name}".

            Danh sách file (tổng cộng {len(files_info)} file):
            {files_text}

            {f"Bổ sung từ người dùng: {user_prompt}" if user_prompt else ""}

            **Lưu ý quan trọng:**
            1. Knowledge base này có tổng cộng {len(files_info)} file
            2. Mỗi tên file chỉ được xuất hiện một lần trong mindmap
            3. Không để cùng một file xuất hiện ở nhiều phân loại
            4. Chọn phân loại duy nhất phù hợp nhất cho mỗi file

            Hãy tạo cấu trúc mindmap hợp lý.""")

        # Gọi AI để tạo
        logger.info(f"Bắt đầu tạo mindmap, knowledge base: {db_name}, số lượng file: {len(files_info)}")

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

            mindmap_data = json.loads(content)

            # Xác thực cấu trúc
            if not isinstance(mindmap_data, dict) or "content" not in mindmap_data:
                raise ValueError("Cấu trúc mindmap không đúng")

            logger.info("Tạo mindmap thành công")

            # Lưu mindmap vào metadata knowledge base
            try:
                async with knowledge_base._metadata_lock:
                    if db_id in knowledge_base.global_databases_meta:
                        knowledge_base.global_databases_meta[db_id]["mindmap"] = mindmap_data
                        knowledge_base._save_global_metadata()
                        logger.info(f"Mindmap đã được lưu vào knowledge base: {db_id}")
            except Exception as save_error:
                logger.error(f"Lưu mindmap thất bại: {save_error}")
                # Không ảnh hưởng kết quả trả về, chỉ ghi log lỗi

            return {
                "message": "success",
                "mindmap": mindmap_data,
                "db_id": db_id,
                "db_name": db_name,
                "file_count": len(files_info),
                "original_file_count": original_count if "original_count" in locals() else len(files_info),
                "truncated": len(files_info) < (original_count if "original_count" in locals() else len(files_info)),
            }

        except json.JSONDecodeError as e:
            logger.error(f"Parse JSON trả về từ AI thất bại: {e}, nội dung gốc: {content}")
            raise HTTPException(status_code=500, detail=f"Định dạng trả về từ AI sai: {str(e)}")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Tạo mindmap thất bại: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Tạo mindmap thất bại: {str(e)}")


# =============================================================================
# === Lấy tổng quan tất cả knowledge base (để chọn) ===
# =============================================================================


@mindmap.get("/databases")
async def get_databases_overview(current_user: User = Depends(get_admin_user)):
    """
    Lấy thông tin tổng quan của tất cả knowledge base, dùng để chọn trong giao diện mindmap

    Returns:
        Danh sách knowledge base
    """
    try:
        databases = knowledge_base.get_databases()

        # databases["databases"] là một danh sách, mỗi phần tử đã chứa thông tin cơ bản
        db_list_raw = databases.get("databases", [])

        db_list = []
        for db_info in db_list_raw:
            db_id = db_info.get("db_id")
            if not db_id:
                continue

            # Lấy thông tin chi tiết để lấy số lượng file
            detail_info = knowledge_base.get_database_info(db_id)
            file_count = len(detail_info.get("files", {})) if detail_info else 0

            db_list.append(
                {
                    "db_id": db_id,
                    "name": db_info.get("name", ""),
                    "description": db_info.get("description", ""),
                    "kb_type": db_info.get("kb_type", ""),
                    "file_count": file_count,
                }
            )

        return {
            "message": "success",
            "databases": db_list,
            "total": len(db_list),
        }

    except Exception as e:
        logger.error(f"Lấy danh sách knowledge base thất bại: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lấy danh sách knowledge base thất bại: {str(e)}")


# =============================================================================
# === Quản lý mindmap liên kết với knowledge base ===
# =============================================================================


@mindmap.get("/database/{db_id}")
async def get_database_mindmap(db_id: str, current_user: User = Depends(get_admin_user)):
    """
    Lấy mindmap liên kết với knowledge base

    Args:
        db_id: ID knowledge base

    Returns:
        Dữ liệu mindmap
    """
    try:
        # Đọc trực tiếp mindmap từ global metadata
        if db_id not in knowledge_base.global_databases_meta:
            raise HTTPException(status_code=404, detail=f"Knowledge base {db_id} không tồn tại")

        db_meta = knowledge_base.global_databases_meta[db_id]
        mindmap_data = db_meta.get("mindmap")

        if not mindmap_data:
            raise HTTPException(status_code=404, detail="Knowledge base này chưa tạo mindmap")

        return {
            "message": "success",
            "mindmap": mindmap_data,
            "db_id": db_id,
            "db_name": db_meta.get("name", ""),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Lấy mindmap knowledge base thất bại: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lấy mindmap thất bại: {str(e)}")


@mindmap.post("/database/{db_id}")
async def save_database_mindmap(
    db_id: str,
    mindmap: dict = Body(..., description="Dữ liệu mindmap"),
    current_user: User = Depends(get_admin_user),
):
    """
    Lưu mindmap vào knowledge base

    Args:
        db_id: ID knowledge base
        mindmap: Dữ liệu mindmap

    Returns:
        Kết quả lưu
    """
    try:
        # Kiểm tra knowledge base có tồn tại không
        db_info = knowledge_base.get_database_info(db_id)
        if not db_info:
            raise HTTPException(status_code=404, detail=f"Knowledge base {db_id} không tồn tại")

        # TODO: Lưu mindmap vào metadata knowledge base
        # Cần implement một phương thức để cập nhật metadata knowledge base

        return {
            "message": "success",
            "db_id": db_id,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Lưu mindmap thất bại: {e}, {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lưu mindmap thất bại: {str(e)}")
