import os

from ..config import config
from .factory import KnowledgeBaseFactory
from .graph import GraphDatabase
from .implementations.chroma import ChromaKB
from .implementations.lightrag import LightRagKB
from .implementations.milvus import MilvusKB
from .manager import KnowledgeBaseManager

# Đăng ký các loại knowledge base
KnowledgeBaseFactory.register("chroma", ChromaKB, {"description": "Vector knowledge base nhẹ dựa trên ChromaDB, phù hợp cho development và quy mô nhỏ"})
KnowledgeBaseFactory.register("milvus", MilvusKB, {"description": "Vector knowledge base production-grade dựa trên Milvus, phù hợp cho deployment hiệu năng cao"})
KnowledgeBaseFactory.register("lightrag", LightRagKB, {"description": "Knowledge base dựa trên graph retrieval, hỗ trợ xây dựng entity relationship và query phức tạp"})

# Tạo knowledge base manager
work_dir = os.path.join(config.save_dir, "knowledge_base_data")
knowledge_base = KnowledgeBaseManager(work_dir)

# Tạo graph database instance
graph_base = GraphDatabase()

__all__ = ["GraphDatabase", "knowledge_base", "graph_base"]
