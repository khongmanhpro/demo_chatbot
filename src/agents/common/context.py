"""Define the configurable parameters for the agent."""

import os
import uuid
from dataclasses import MISSING, dataclass, field, fields
from pathlib import Path
from typing import Annotated, get_args, get_origin

import yaml

from src import config as sys_config
from src.utils import logger


@dataclass(kw_only=True)
class BaseContext:
    """
    Định nghĩa một Context cơ bản để các loại graph kế thừa

    Thứ tự ưu tiên cấu hình:
    1. Cấu hình runtime (RunnableConfig): Ưu tiên cao nhất, truyền trực tiếp từ tham số hàm
    2. Cấu hình file (config.private.yaml): Ưu tiên trung bình, tải từ file
    3. Cấu hình mặc định của class: Ưu tiên thấp nhất, giá trị mặc định định nghĩa trong class
    """

    def update(self, data: dict):
        """Cập nhật các trường cấu hình"""
        for key, value in data.items():
            if hasattr(self, key):
                setattr(self, key, value)

    thread_id: str = field(
        default_factory=lambda: str(uuid.uuid4()),
        metadata={"name": "Thread ID", "configurable": False, "description": "Dùng để định danh duy nhất một luồng đối thoại"},
    )

    user_id: str = field(
        default_factory=lambda: str(uuid.uuid4()),
        metadata={"name": "User ID", "configurable": False, "description": "Dùng để định danh duy nhất một người dùng"},
    )

    system_prompt: str = field(
        default="You are a helpful assistant.",
        metadata={"name": "System Prompt", "description": "Dùng để mô tả vai trò và hành vi của agent"},
    )

    model: Annotated[str, {"__template_metadata__": {"kind": "llm"}}] = field(
        default=sys_config.default_model,
        metadata={"name": "Model Agent", "options": [], "description": "Model điều khiển agent"},
    )

    @classmethod
    def from_file(cls, module_name: str, input_context: dict = None) -> "BaseContext":
        """Tải cấu hình từ file YAML. Dùng để lưu trữ cấu hình"""

        # Tải cấu hình từ file
        context = cls()
        config_file_path = Path(sys_config.save_dir) / "agents" / module_name / "config.yaml"
        if module_name is not None and os.path.exists(config_file_path):
            file_config = {}
            try:
                with open(config_file_path, encoding="utf-8") as f:
                    file_config = yaml.safe_load(f) or {}
            except Exception as e:
                logger.error(f"Lỗi khi tải file cấu hình agent: {e}")

            context.update(file_config)

        if input_context:
            context.update(input_context)

        return context

    @classmethod
    def save_to_file(cls, config: dict, module_name: str) -> bool:
        """Lưu cấu hình vào file YAML. Dùng để lưu trữ cấu hình"""

        configurable_items = cls.get_configurable_items()
        configurable_config = {}
        for k, v in config.items():
            if k in configurable_items:
                configurable_config[k] = v

        try:
            config_file_path = Path(sys_config.save_dir) / "agents" / module_name / "config.yaml"
            # Đảm bảo thư mục tồn tại
            os.makedirs(os.path.dirname(config_file_path), exist_ok=True)
            with open(config_file_path, "w", encoding="utf-8") as f:
                yaml.dump(configurable_config, f, indent=2, allow_unicode=True)

            return True
        except Exception as e:
            logger.error(f"Lỗi khi lưu file cấu hình agent: {e}")
            return False

    @classmethod
    def get_configurable_items(cls):
        """Triển khai danh sách tham số có thể cấu hình, dùng khi cấu hình trên UI"""
        configurable_items = {}
        for f in fields(cls):
            if f.init and not f.metadata.get("hide", False):
                if f.metadata.get("configurable", True):
                    # Xử lý thông tin kiểu
                    field_type = f.type
                    type_name = cls._get_type_name(field_type)

                    # Trích xuất metadata của Annotated
                    template_metadata = cls._extract_template_metadata(field_type)

                    configurable_items[f.name] = {
                        "type": type_name,
                        "name": f.metadata.get("name", f.name),
                        "options": f.metadata.get("options", []),
                        "default": f.default
                        if f.default is not MISSING
                        else f.default_factory()
                        if f.default_factory is not MISSING
                        else None,
                        "description": f.metadata.get("description", ""),
                        "template_metadata": template_metadata,  # Metadata bổ sung của Annotated
                    }

        return configurable_items

    @classmethod
    def _get_type_name(cls, field_type) -> str:
        """Lấy tên kiểu, xử lý kiểu Annotated"""
        # Kiểm tra xem có phải kiểu Annotated không
        if get_origin(field_type) is not None:
            # Xử lý kiểu generic như list[str], Annotated[str, {...}]
            origin = get_origin(field_type)
            if hasattr(origin, "__name__"):
                if origin.__name__ == "Annotated":
                    # Kiểu Annotated, lấy kiểu thực
                    args = get_args(field_type)
                    if args:
                        return cls._get_type_name(args[0])  # Xử lý đệ quy kiểu thực
                return origin.__name__
            else:
                return str(origin)
        elif hasattr(field_type, "__name__"):
            return field_type.__name__
        else:
            return str(field_type)

    @classmethod
    def _extract_template_metadata(cls, field_type) -> dict:
        """Trích xuất metadata template từ kiểu Annotated"""
        if get_origin(field_type) is not None:
            origin = get_origin(field_type)
            if hasattr(origin, "__name__") and origin.__name__ == "Annotated":
                args = get_args(field_type)
                if len(args) > 1:
                    # Tìm dictionary chứa __template_metadata__
                    for metadata in args[1:]:
                        if isinstance(metadata, dict) and "__template_metadata__" in metadata:
                            return metadata["__template_metadata__"]
        return {}
