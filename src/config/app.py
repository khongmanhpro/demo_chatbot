"""
Module cấu hình ứng dụng

Sử dụng Pydantic BaseModel để quản lý cấu hình, hỗ trợ:
- Load user config từ TOML file
- Chỉ lưu các config item đã được user chỉnh sửa
- Default config được định nghĩa trong code
"""

import os
from pathlib import Path
from typing import Any

import tomli
import tomli_w
from pydantic import BaseModel, Field

from src.config.static.models import (
    DEFAULT_CHAT_MODEL_PROVIDERS,
    DEFAULT_EMBED_MODELS,
    DEFAULT_RERANKERS,
    ChatModelProvider,
    EmbedModelInfo,
    RerankerInfo,
)
from src.utils.logging_config import logger




class Config(BaseModel):
    """Lớp cấu hình ứng dụng"""

    # ============================================================
    # Cấu hình cơ bản
    # ============================================================
    save_dir: str = Field(default="saves", description="Thư mục lưu trữ")
    model_dir: str = Field(default="", description="Thư mục model local")

    # ============================================================
    # Công tắc chức năng
    # ============================================================
    enable_reranker: bool = Field(default=False, description="Có bật reranker không")
    enable_content_guard: bool = Field(default=False, description="Có bật content guard không")
    enable_content_guard_llm: bool = Field(default=False, description="Có bật LLM content guard không")
    enable_web_search: bool = Field(default=False, description="Có bật web search không")
    
    # Semantic Cache (Production feature - ENABLED for testing)
    enable_semantic_cache: bool = Field(default=False, description="Có bật semantic cache không")
    semantic_cache_similarity_threshold: float = Field(default=0.75, description="Ngưỡng similarity cho cache hit (0-1, tuned for Vietnamese)")
    semantic_cache_ttl_hours: int = Field(default=24, description="Thời gian sống của cache entry (giờ)")
    semantic_cache_max_size: int = Field(default=10000, description="Số lượng cache entries tối đa")
    
    # Redis Cache (Persistent, scalable)
    redis_cache_url: str = Field(default="redis://redis:6379/1", description="Redis cache URL")

    # ============================================================
    # Cấu hình model
    # ============================================================
    default_model: str = Field(
        default="siliconflow/deepseek-ai/DeepSeek-V3.2-Exp",
        description="Model chat mặc định",
    )
    fast_model: str = Field(
        default="siliconflow/THUDM/GLM-4-9B-0414",
        description="Model phản hồi nhanh",
    )
    embed_model: str = Field(
        default="siliconflow/BAAI/bge-m3",
        description="Embedding model",
    )
    reranker: str = Field(
        default="siliconflow/BAAI/bge-reranker-v2-m3",
        description="Re-Ranker model",
    )
    content_guard_llm_model: str = Field(
        default="siliconflow/Qwen/Qwen3-235B-A22B-Instruct-2507",
        description="LLM model cho content guard",
    )

    # ============================================================
    # Cấu hình agent
    # ============================================================
    default_agent_id: str = Field(default="", description="Agent ID mặc định")
    thread_reset_threshold: int = Field(
        default=15,
        description="Số lượng tin nhắn tối đa trước khi tự động tạo thread mới (để tránh vượt quá token limit)",
    )

    # ============================================================
    # Thông tin model (chỉ đọc, không persist)
    # ============================================================
    model_names: dict[str, ChatModelProvider] = Field(
        default_factory=lambda: DEFAULT_CHAT_MODEL_PROVIDERS.copy(),
        description="Cấu hình chat model providers",
        exclude=True,
    )
    embed_model_names: dict[str, EmbedModelInfo] = Field(
        default_factory=lambda: DEFAULT_EMBED_MODELS.copy(),
        description="Cấu hình embedding models",
        exclude=True,
    )
    reranker_names: dict[str, RerankerInfo] = Field(
        default_factory=lambda: DEFAULT_RERANKERS.copy(),
        description="Cấu hình reranker models",
        exclude=True,
    )

    # ============================================================
    # Runtime state (không persist)
    # ============================================================
    model_provider_status: dict[str, bool] = Field(
        default_factory=dict,
        description="Trạng thái khả dụng của model providers",
        exclude=True,
    )
    valuable_model_provider: list[str] = Field(
        default_factory=list,
        description="Danh sách model providers khả dụng",
        exclude=True,
    )

    # Internal state
    _config_file: Path | None = None
    _user_modified_fields: set[str] = set()
    _modified_providers: set[str] = set()  # Ghi lại các model provider cụ thể đã được chỉnh sửa

    model_config = {"arbitrary_types_allowed": True, "extra": "allow"}

    def __init__(self, **data):
        super().__init__(**data)
        self._setup_paths()
        self._load_user_config()
        self._load_custom_providers()
        self._handle_environment()

    def _setup_paths(self):
        """Thiết lập đường dẫn config file"""
        self.save_dir = os.getenv("SAVE_DIR") or self.save_dir
        self._config_file = Path(self.save_dir) / "config" / "base.toml"
        self._config_file.parent.mkdir(parents=True, exist_ok=True)

    def _load_user_config(self):
        """Load user config từ TOML file"""
        if not self._config_file or not self._config_file.exists():
            logger.info(f"Config file not found, using defaults: {self._config_file}")
            return

        logger.info(f"Loading config from {self._config_file}")
        try:
            with open(self._config_file, "rb") as f:
                user_config = tomli.load(f)

            # Ghi lại các field đã được user chỉnh sửa
            self._user_modified_fields = set(user_config.keys())

            # Cập nhật config
            for key, value in user_config.items():
                if key == "model_names":
                    # Xử lý đặc biệt cho model config
                    self._load_model_names(value)
                elif hasattr(self, key):
                    setattr(self, key, value)
                else:
                    logger.warning(f"Unknown config key: {key}")

        except Exception as e:
            logger.error(f"Failed to load config from {self._config_file}: {e}")

    def _load_model_names(self, model_names_data):
        """Load user custom model config"""
        try:
            for provider, provider_data in model_names_data.items():
                if provider in self.model_names:
                    # Cập nhật model list của provider hiện có
                    if "models" in provider_data:
                        self.model_names[provider].models = provider_data["models"]
                else:
                    # Thêm provider mới
                    self.model_names[provider] = ChatModelProvider(**provider_data)
            logger.info(f"Loaded custom model configurations for {len(model_names_data)} providers")
        except Exception as e:
            logger.error(f"Failed to load model names: {e}")

    def _load_custom_providers(self):
        """Load custom provider config từ TOML file riêng"""
        custom_config_file = self._config_file.parent / "custom_providers.toml"

        if not custom_config_file.exists():
            logger.info(f"Custom providers config file not found: {custom_config_file}")
            return

        logger.info(f"Loading custom providers from {custom_config_file}")
        try:
            with open(custom_config_file, "rb") as f:
                custom_config = tomli.load(f)

            # Load custom providers
            if "model_names" in custom_config:
                self._load_custom_model_providers(custom_config["model_names"])

        except Exception as e:
            logger.error(f"Failed to load custom providers from {custom_config_file}: {e}")

    def _load_custom_model_providers(self, providers_data):
        """Load custom model providers"""
        try:
            for provider, provider_data in providers_data.items():
                provider_data["custom"] = True
                self.model_names[provider] = ChatModelProvider(**provider_data)
            logger.info(f"Loaded {len(providers_data)} custom model providers")
        except Exception as e:
            logger.error(f"Failed to load custom model providers: {e}")

    def _handle_environment(self):
        """Xử lý environment variables và runtime state"""
        # Xử lý model directory
        self.model_dir = os.environ.get("MODEL_DIR") or self.model_dir
        if self.model_dir:
            if os.path.exists(self.model_dir):
                logger.debug(f"Model directory ({self.model_dir}) contains: {os.listdir(self.model_dir)}")
            else:
                logger.warning(
                    f"Model directory ({self.model_dir}) does not exist. If not configured, please ignore it."
                )

        # Kiểm tra environment variables của model providers
        self.model_provider_status = {}
        for provider, info in self.model_names.items():
            env_var = info.env

            if env_var == "NO_API_KEY":
                self.model_provider_status[provider] = True
            else:
                api_key = os.environ.get(env_var)
                # Nếu giá trị lấy được khác với tên env var, nghĩa là env var tồn tại hoặc đã config giá trị trực tiếp
                self.model_provider_status[provider] = bool(api_key or info.custom)

        # Kiểm tra web search
        if os.getenv("TAVILY_API_KEY"):
            self.enable_web_search = True

        # Lấy các model providers khả dụng
        self.valuable_model_provider = [k for k, v in self.model_provider_status.items() if v]

        if not self.valuable_model_provider:
            raise ValueError("No model provider available, please check your `.env` file.")

    def save(self):
        """Lưu config vào TOML file (chỉ lưu các field đã được user chỉnh sửa)"""
        if not self._config_file:
            logger.warning("Config file path not set")
            return

        logger.info(f"Saving config to {self._config_file}")

        # Lấy default config
        default_config = Config.model_construct()

        # So sánh config hiện tại và default config, tìm các field đã được user chỉnh sửa
        user_modified = {}
        for field_name in self.model_fields.keys():
            # Bỏ qua các field có exclude=True
            field_info = self.model_fields[field_name]
            if field_info.exclude:
                continue

            current_value = getattr(self, field_name)
            default_value = getattr(default_config, field_name)

            # Nếu giá trị khác nhau, nghĩa là user đã chỉnh sửa
            if current_value != default_value:
                user_modified[field_name] = current_value

        # Ghi vào TOML file
        try:
            with open(self._config_file, "wb") as f:
                tomli_w.dump(user_modified, f)
            logger.info(f"Config saved to {self._config_file}")
        except Exception as e:
            logger.error(f"Failed to save config to {self._config_file}: {e}")

    def dump_config(self) -> dict[str, Any]:
        """Export config thành dictionary (dùng cho API response)"""
        config_dict = self.model_dump(
            exclude={
                "model_names",
                "embed_model_names",
                "reranker_names",
                "model_provider_status",
                "valuable_model_provider",
            }
        )

        # Thêm thông tin model (chuyển đổi sang dict format cho frontend)
        config_dict["model_names"] = {provider: info.model_dump() for provider, info in self.model_names.items()}
        config_dict["embed_model_names"] = {
            model_id: info.model_dump() for model_id, info in self.embed_model_names.items()
        }
        config_dict["reranker_names"] = {model_id: info.model_dump() for model_id, info in self.reranker_names.items()}

        # Thêm runtime state info
        config_dict["model_provider_status"] = self.model_provider_status
        config_dict["valuable_model_provider"] = self.valuable_model_provider

        fields_info = {}
        for field_name, field_info in Config.model_fields.items():
            if not field_info.exclude:  # Bỏ qua internal fields
                fields_info[field_name] = {
                    "des": field_info.description,
                    "default": field_info.default,
                    "type": field_info.annotation.__name__
                    if hasattr(field_info.annotation, "__name__")
                    else str(field_info.annotation),
                    "exclude": field_info.exclude if hasattr(field_info, "exclude") else False,
                }
        config_dict["_config_items"] = fields_info

        return config_dict

    def get_model_choices(self) -> list[str]:
        """Lấy danh sách tất cả chat models khả dụng"""
        choices = []
        for provider, info in self.model_names.items():
            if self.model_provider_status.get(provider, False):
                for model in info.models:
                    choices.append(f"{provider}/{model}")
        return choices

    def get_embed_model_choices(self) -> list[str]:
        """Lấy danh sách tất cả embedding models khả dụng"""
        return list(self.embed_model_names.keys())

    def get_reranker_choices(self) -> list[str]:
        """Lấy danh sách tất cả reranker models khả dụng"""
        return list(self.reranker_names.keys())

    # ============================================================
    # Các phương thức tương thích với code cũ
    # ============================================================

    def __getitem__(self, key: str) -> Any:
        """Hỗ trợ truy cập kiểu dict config[key]"""
        logger.warning("Using deprecated dict-style access for Config. Please use attribute access instead.")
        return getattr(self, key, None)

    def __setitem__(self, key: str, value: Any):
        """Hỗ trợ gán kiểu dict config[key] = value"""
        logger.warning("Using deprecated dict-style assignment for Config. Please use attribute access instead.")
        setattr(self, key, value)

    def update(self, other: dict):
        """Cập nhật config hàng loạt (tương thích code cũ)"""
        for key, value in other.items():
            if hasattr(self, key):
                setattr(self, key, value)
            else:
                logger.warning(f"Unknown config key: {key}")

    def _save_models_to_file(self, provider_name: str = None):
        """Lưu model config vào main config file

        Args:
            provider_name: Nếu cung cấp, chỉ lưu các chỉnh sửa của provider cụ thể; nếu không thì lưu tất cả model_names
        """
        if not self._config_file:
            logger.warning("Config file path not set")
            return

        logger.info(f"Saving models config to {self._config_file}")

        try:
            # Đọc config hiện có
            user_config = {}
            if self._config_file.exists():
                with open(self._config_file, "rb") as f:
                    user_config = tomli.load(f)

            # Khởi tạo model_names config (nếu chưa tồn tại)
            if "model_names" not in user_config:
                user_config["model_names"] = {}

            if provider_name:
                # Chỉ lưu các chỉnh sửa của provider cụ thể
                if provider_name in self.model_names:
                    user_config["model_names"][provider_name] = self.model_names[provider_name].model_dump()
                    # Ghi lại provider cụ thể đã được chỉnh sửa
                    self._modified_providers.add(provider_name)
                    logger.info(f"Saved models config for provider: {provider_name}")
            else:
                # Lưu tất cả model_names
                user_config["model_names"] = {
                    provider: info.model_dump() for provider, info in self.model_names.items()
                }
                # Ghi lại toàn bộ field model_names đã được chỉnh sửa
                self._user_modified_fields.add("model_names")
                logger.info("Saved all models config")

            # Ghi vào config file
            with open(self._config_file, "wb") as f:
                tomli_w.dump(user_config, f)
            logger.info(f"Models config saved to {self._config_file}")
        except Exception as e:
            logger.error(f"Failed to save models config to {self._config_file}: {e}")

    # ============================================================
    # Các phương thức quản lý custom providers
    # ============================================================

    def add_custom_provider(self, provider_id: str, provider_data: dict) -> bool:
        """Thêm custom provider

        Args:
            provider_id: Unique identifier của provider
            provider_data: Dữ liệu cấu hình provider

        Returns:
            Có thêm thành công không
        """
        try:
            # Xử lý environment variable, loại bỏ ${} wrapper
            if "env" in provider_data and provider_data["env"]:
                env_value = provider_data["env"]
                if isinstance(env_value, str) and env_value.startswith("${") and env_value.endswith("}"):
                    provider_data["env"] = env_value[2:-1]

            # Đảm bảo đánh dấu là custom provider
            provider_data["custom"] = True

            # Kiểm tra xem provider ID đã tồn tại chưa (dù là built-in hay custom)
            if provider_id in self.model_names:
                logger.error(f"Provider ID already exists: {provider_id}")
                return False

            # Thêm vào config
            self.model_names[provider_id] = ChatModelProvider(**provider_data)

            # Lưu vào custom provider config file
            self._save_custom_providers()

            # Xử lý lại environment variables
            self._handle_environment()

            logger.info(f"Added custom provider: {provider_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to add custom provider {provider_id}: {e}")
            return False

    def update_custom_provider(self, provider_id: str, provider_data: dict) -> bool:
        """Cập nhật custom provider

        Args:
            provider_id: Unique identifier của provider
            provider_data: Dữ liệu cấu hình provider mới

        Returns:
            Có cập nhật thành công không
        """
        try:
            # Xử lý environment variable, loại bỏ ${} wrapper
            if "env" in provider_data and provider_data["env"]:
                env_value = provider_data["env"]
                if isinstance(env_value, str) and env_value.startswith("${") and env_value.endswith("}"):
                    provider_data["env"] = env_value[2:-1]

            # Kiểm tra xem provider có tồn tại và là custom provider không
            if provider_id not in self.model_names:
                logger.error(f"Provider not found: {provider_id}")
                return False

            if not self.model_names[provider_id].custom:
                logger.error(f"Cannot update non-custom provider: {provider_id}")
                return False

            # Đảm bảo giữ nguyên custom provider flag
            provider_data["custom"] = True

            # Cập nhật provider config
            self.model_names[provider_id] = ChatModelProvider(**provider_data)

            # Lưu vào custom provider config file
            self._save_custom_providers()

            # Xử lý lại environment variables
            self._handle_environment()

            logger.info(f"Updated custom provider: {provider_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to update custom provider {provider_id}: {e}")
            return False

    def delete_custom_provider(self, provider_id: str) -> bool:
        """Xóa custom provider

        Args:
            provider_id: Unique identifier của provider

        Returns:
            Có xóa thành công không
        """
        try:
            # Kiểm tra xem provider có tồn tại và là custom provider không
            if provider_id not in self.model_names:
                logger.error(f"Provider not found: {provider_id}")
                return False

            if not self.model_names[provider_id].custom:
                logger.error(f"Cannot delete non-custom provider: {provider_id}")
                return False

            # Xóa khỏi config
            del self.model_names[provider_id]

            # Lưu vào custom provider config file
            self._save_custom_providers()

            # Xử lý lại environment variables
            self._handle_environment()

            logger.info(f"Deleted custom provider: {provider_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete custom provider {provider_id}: {e}")
            return False

    def get_custom_providers(self) -> dict[str, ChatModelProvider]:
        """Lấy tất cả custom providers

        Returns:
            Dictionary các custom providers
        """
        return {k: v for k, v in self.model_names.items() if v.custom}

    def _save_custom_providers(self):
        """Lưu custom providers vào config file riêng"""
        if not self._config_file:
            logger.warning("Config file path not set")
            return

        custom_config_file = self._config_file.parent / "custom_providers.toml"

        try:
            # Lấy tất cả custom providers
            custom_providers = self.get_custom_providers()

            # Tạo config data
            custom_config = {}
            if custom_providers:
                custom_config["model_names"] = {
                    provider: info.model_dump() for provider, info in custom_providers.items()
                }

            # Đảm bảo thư mục tồn tại
            custom_config_file.parent.mkdir(parents=True, exist_ok=True)

            # Ghi vào config file
            with open(custom_config_file, "wb") as f:
                tomli_w.dump(custom_config, f)

            logger.info(f"Custom providers saved to {custom_config_file}")

        except Exception as e:
            logger.error(f"Failed to save custom providers to {custom_config_file}: {e}")


# Global config instance
config = Config()
