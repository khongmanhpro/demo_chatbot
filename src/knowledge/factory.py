from src.knowledge.base import KBNotFoundError, KnowledgeBase
from src.knowledge.implementations.llamaindex import LlamaIndexKB
from src.utils import logger


class KnowledgeBaseFactory:
    """Lớp factory cho knowledge base, chịu trách nhiệm tạo các instance knowledge base khác nhau"""

    # Mapping loại knowledge base đã đăng ký {kb_type: kb_class}
    _kb_types: dict[str, type[KnowledgeBase]] = {}

    # Cấu hình mặc định cho mỗi loại
    _default_configs: dict[str, dict] = {}

    @classmethod
    def register(cls, kb_type: str, kb_class: type[KnowledgeBase], default_config: dict = None):
        """
        Đăng ký loại knowledge base

        Args:
            kb_type: Nhận dạng loại knowledge base
            kb_class: Lớp knowledge base
            default_config: Cấu hình mặc định
        """
        if not issubclass(kb_class, KnowledgeBase):
            raise ValueError("Knowledge base class must inherit from KnowledgeBase")

        cls._kb_types[kb_type] = kb_class
        cls._default_configs[kb_type] = default_config or {}
        # logger.info(f"Registered knowledge base type: {kb_type}")

    @classmethod
    def create(cls, kb_type: str, work_dir: str, **kwargs) -> KnowledgeBase:
        """
        Tạo instance knowledge base

        Args:
            kb_type: Loại knowledge base
            work_dir: Thư mục làm việc
            **kwargs: Các tham số khởi tạo khác

        Returns:
            Instance knowledge base

        Raises:
            KBNotFoundError: Loại knowledge base không xác định
        """
        if kb_type not in cls._kb_types:
            available_types = list(cls._kb_types.keys())
            raise KBNotFoundError(f"Unknown knowledge base type: {kb_type}. Available types: {available_types}")

        kb_class = cls._kb_types[kb_type]

        # Hợp nhất cấu hình mặc định và cấu hình người dùng
        config = cls._default_configs[kb_type].copy()
        config.update(kwargs)

        try:
            # Tạo instance
            instance = kb_class(work_dir, **config)
            logger.info(f"Created {kb_type} knowledge base instance at {work_dir}")
            return instance
        except Exception as e:
            logger.error(f"Failed to create {kb_type} knowledge base: {e}")
            raise

    @classmethod
    def get_available_types(cls) -> dict[str, dict]:
        """
        Lấy tất cả các loại knowledge base khả dụng

        Returns:
            Dictionary thông tin loại knowledge base
        """
        result = {}
        for kb_type, kb_class in cls._kb_types.items():
            result[kb_type] = {
                "class_name": kb_class.__name__,
                "description": kb_class.__doc__ or "",
                "default_config": cls._default_configs[kb_type],
            }
        return result

    @classmethod
    def is_type_supported(cls, kb_type: str) -> bool:
        """
        Kiểm tra xem có hỗ trợ loại knowledge base được chỉ định không

        Args:
            kb_type: Loại knowledge base

        Returns:
            Có hỗ trợ hay không
        """
        return kb_type in cls._kb_types

    @classmethod
    def get_default_config(cls, kb_type: str) -> dict:
        """
        Lấy cấu hình mặc định của loại được chỉ định

        Args:
            kb_type: Loại knowledge base

        Returns:
            Dictionary cấu hình mặc định
        """
        return cls._default_configs.get(kb_type, {}).copy()

# Register available knowledge base types
# Note: Circular import might be an issue if we import at top level, 
# but for now we assume implementations don't import factory.
# If they do, we should move registration to a separate setup file or inside a function.
try:
    from src.knowledge.implementations.chroma import ChromaKB
    KnowledgeBaseFactory.register("chroma", ChromaKB)
except ImportError:
    pass

try:
    from src.knowledge.implementations.milvus import MilvusKB
    KnowledgeBaseFactory.register("milvus", MilvusKB)
except ImportError:
    pass

try:
    from src.knowledge.implementations.lightrag import LightRagKB
    KnowledgeBaseFactory.register("lightrag", LightRagKB)
except ImportError:
    pass

try:
    from src.knowledge.implementations.llamaindex import LlamaIndexKB
    KnowledgeBaseFactory.register("llamaindex", LlamaIndexKB)
except ImportError:
    pass

