import os
from collections import deque
from pathlib import Path

import yaml
from fastapi import APIRouter, Body, Depends, HTTPException

from src.storage.db.models import User
from server.utils.auth_middleware import get_admin_user
from src import config
from src.models.chat import test_chat_model_status, test_all_chat_models_status
from src.utils.logging_config import logger

system = APIRouter(prefix="/system", tags=["system"])

# =============================================================================
# === Nhóm kiểm tra sức khỏe ===
# =============================================================================


@system.get("/health")
async def health_check():
    """API kiểm tra sức khỏe hệ thống (public interface)"""
    return {"status": "ok", "message": "Dịch vụ đang chạy bình thường"}


# =============================================================================
# === Nhóm quản lý cấu hình ===
# =============================================================================


@system.get("/config")
def get_config(current_user: User = Depends(get_admin_user)):
    """Lấy cấu hình hệ thống"""
    return config.dump_config()


@system.post("/config")
async def update_config_single(key=Body(...), value=Body(...), current_user: User = Depends(get_admin_user)) -> dict:
    """Cập nhật một mục cấu hình"""
    config[key] = value
    config.save()
    return config.dump_config()


@system.post("/config/update")
async def update_config_batch(items: dict = Body(...), current_user: User = Depends(get_admin_user)) -> dict:
    """Cập nhật hàng loạt các mục cấu hình"""
    config.update(items)
    config.save()
    return config.dump_config()


@system.get("/logs")
def get_system_logs(current_user: User = Depends(get_admin_user)):
    """Lấy log hệ thống"""
    try:
        from src.utils.logging_config import LOG_FILE

        with open(LOG_FILE) as f:
            last_lines = deque(f, maxlen=1000)

        log = "".join(last_lines)
        return {"log": log, "message": "success", "log_file": LOG_FILE}
    except Exception as e:
        logger.error(f"Lấy log hệ thống thất bại: {e}")
        raise HTTPException(status_code=500, detail=f"Lấy log hệ thống thất bại: {str(e)}")


# =============================================================================
# === Nhóm quản lý thông tin ===
# =============================================================================


def load_info_config():
    """Tải file cấu hình thông tin"""
    try:
        # Đường dẫn file cấu hình
        brand_file_path = os.environ.get("YUXI_BRAND_FILE_PATH", "src/config/static/info.local.yaml")
        config_path = Path(brand_file_path)

        # Kiểm tra file có tồn tại không
        if not config_path.exists():
            logger.debug(f"The config file {config_path} does not exist, using default config")
            config_path = Path("src/config/static/info.template.yaml")

        # Đọc file cấu hình
        with open(config_path, encoding="utf-8") as file:
            config = yaml.safe_load(file)

        return config

    except Exception as e:
        logger.error(f"Failed to load info config: {e}")
        return {}


@system.get("/info")
async def get_info_config():
    """Lấy cấu hình thông tin hệ thống (public interface, không cần xác thực)"""
    try:
        config = load_info_config()
        return {"success": True, "data": config}
    except Exception as e:
        logger.error(f"Lấy cấu hình thông tin thất bại: {e}")
        raise HTTPException(status_code=500, detail="Lấy cấu hình thông tin thất bại")


@system.post("/info/reload")
async def reload_info_config(current_user: User = Depends(get_admin_user)):
    """Tải lại cấu hình thông tin"""
    try:
        config = load_info_config()
        return {"success": True, "message": "Tải lại cấu hình thành công", "data": config}
    except Exception as e:
        logger.error(f"Tải lại cấu hình thông tin thất bại: {e}")
        raise HTTPException(status_code=500, detail="Tải lại cấu hình thông tin thất bại")


# =============================================================================
# === Nhóm dịch vụ OCR ===
# =============================================================================


@system.get("/ocr/stats")
async def get_ocr_stats(current_user: User = Depends(get_admin_user)):
    """
    Lấy thông tin thống kê sử dụng dịch vụ OCR
    Trả về thống kê xử lý và chỉ số hiệu suất của các dịch vụ OCR
    """
    try:
        from src.plugins._ocr import get_ocr_stats

        stats = get_ocr_stats()

        return {"status": "success", "stats": stats, "message": "Lấy thông tin thống kê OCR thành công"}
    except Exception as e:
        logger.error(f"Lấy thông tin thống kê OCR thất bại: {str(e)}")
        return {"status": "error", "stats": {}, "message": f"Lấy thông tin thống kê OCR thất bại: {str(e)}"}


@system.get("/ocr/health")
async def check_ocr_services_health(current_user: User = Depends(get_admin_user)):
    """
    Kiểm tra trạng thái sức khỏe của tất cả các dịch vụ OCR
    Trả về thông tin khả dụng của các dịch vụ OCR
    """
    from src.plugins.document_processor_factory import DocumentProcessorFactory

    try:
        # Sử dụng interface kiểm tra sức khỏe thống nhất
        health_status = DocumentProcessorFactory.check_all_health()

        # Chuyển đổi sang định dạng cũ để giữ tương thích API
        formatted_status = {}
        for service_name, health_info in health_status.items():
            formatted_status[service_name] = {
                "status": health_info.get("status", "unknown"),
                "message": health_info.get("message", ""),
                "details": health_info.get("details", {}),
            }

        # Tính toán trạng thái sức khỏe tổng thể
        overall_status = (
            "healthy" if any(svc["status"] == "healthy" for svc in formatted_status.values()) else "unhealthy"
        )

        return {
            "overall_status": overall_status,
            "services": formatted_status,
            "message": "Kiểm tra sức khỏe dịch vụ OCR hoàn tất",
        }

    except Exception as e:
        logger.error(f"Kiểm tra sức khỏe OCR thất bại: {str(e)}")
        return {
            "overall_status": "error",
            "services": {},
            "message": f"Kiểm tra sức khỏe OCR thất bại: {str(e)}",
        }


# =============================================================================
# === Nhóm kiểm tra trạng thái chat model ===
# =============================================================================


@system.get("/chat-models/status")
async def get_chat_model_status(provider: str, model_name: str, current_user: User = Depends(get_admin_user)):
    """Lấy trạng thái chat model được chỉ định"""
    logger.debug(f"Checking chat model status: {provider}/{model_name}")
    try:
        status = await test_chat_model_status(provider, model_name)
        return {"status": status, "message": "success"}
    except Exception as e:
        logger.error(f"Lấy trạng thái chat model thất bại {provider}/{model_name}: {e}")
        return {
            "message": f"Lấy trạng thái chat model thất bại: {e}",
            "status": {"provider": provider, "model_name": model_name, "status": "error", "message": str(e)},
        }


@system.get("/chat-models/all/status")
async def get_all_chat_models_status(current_user: User = Depends(get_admin_user)):
    """Lấy trạng thái tất cả các chat model"""
    logger.debug("Checking all chat models status")
    try:
        status = await test_all_chat_models_status()
        return {"status": status, "message": "success"}
    except Exception as e:
        logger.error(f"Lấy trạng thái tất cả chat model thất bại: {e}")
        return {"message": f"Lấy trạng thái tất cả chat model thất bại: {e}", "status": {"models": {}, "total": 0, "available": 0}}


# =============================================================================
# === Nhóm quản lý custom provider ===
# =============================================================================


@system.get("/custom-providers")
async def get_custom_providers(current_user: User = Depends(get_admin_user)):
    """Lấy tất cả các custom provider"""
    try:
        custom_providers = config.get_custom_providers()
        return {
            "providers": {provider: info.model_dump() for provider, info in custom_providers.items()},
            "message": "success"
        }
    except Exception as e:
        logger.error(f"Lấy custom provider thất bại: {e}")
        raise HTTPException(status_code=500, detail=f"Lấy custom provider thất bại: {str(e)}")


@system.post("/custom-providers")
async def add_custom_provider(
    provider_id: str = Body(..., description="Provider ID"),
    provider_data: dict = Body(..., description="Dữ liệu cấu hình provider"),
    current_user: User = Depends(get_admin_user)
):
    """Thêm custom provider"""
    try:
        success = config.add_custom_provider(provider_id, provider_data)
        if success:
            return {"message": f"Custom provider {provider_id} đã được thêm thành công"}
        else:
            raise HTTPException(status_code=400, detail=f"Provider ID {provider_id} đã tồn tại, vui lòng sử dụng ID khác")
    except Exception as e:
        logger.error(f"Thêm custom provider thất bại {provider_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Thêm custom provider thất bại: {str(e)}")


@system.put("/custom-providers/{provider_id}")
async def update_custom_provider(
    provider_id: str,
    provider_data: dict = Body(..., description="Dữ liệu cấu hình provider"),
    current_user: User = Depends(get_admin_user)
):
    """Cập nhật custom provider"""
    try:
        success = config.update_custom_provider(provider_id, provider_data)
        if success:
            return {"message": f"Custom provider {provider_id} đã được cập nhật thành công"}
        else:
            raise HTTPException(status_code=404, detail=f"Custom provider {provider_id} không tồn tại hoặc cập nhật thất bại")
    except Exception as e:
        logger.error(f"Cập nhật custom provider thất bại {provider_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Cập nhật custom provider thất bại: {str(e)}")


@system.delete("/custom-providers/{provider_id}")
async def delete_custom_provider(provider_id: str, current_user: User = Depends(get_admin_user)):
    """Xóa custom provider"""
    try:
        success = config.delete_custom_provider(provider_id)
        if success:
            return {"message": f"Custom provider {provider_id} đã được xóa thành công"}
        else:
            raise HTTPException(status_code=404, detail=f"Custom provider {provider_id} không tồn tại hoặc xóa thất bại")
    except Exception as e:
        logger.error(f"Xóa custom provider thất bại {provider_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Xóa custom provider thất bại: {str(e)}")


@system.post("/custom-providers/{provider_id}/test")
async def test_custom_provider(
    provider_id: str,
    request: dict = Body(..., description="Yêu cầu test"),
    current_user: User = Depends(get_admin_user)
):
    """Test kết nối custom provider"""
    try:
        # Lấy model_name từ request
        model_name = request.get("model_name")
        if not model_name:
            raise HTTPException(status_code=400, detail="Thiếu tham số model_name")

        # Kiểm tra provider có tồn tại không
        if provider_id not in config.model_names:
            raise HTTPException(status_code=404, detail=f"Provider {provider_id} không tồn tại")

        # Test trạng thái model
        status = await test_chat_model_status(provider_id, model_name)
        return {"status": status, "message": "Test hoàn tất"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Test custom provider thất bại {provider_id}/{model_name}: {e}")
        return {
            "message": f"Test custom provider thất bại: {e}",
            "status": {"provider": provider_id, "model_name": model_name, "status": "error", "message": str(e)},
        }
