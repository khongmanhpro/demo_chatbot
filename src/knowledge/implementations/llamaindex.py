import os
import shutil
from typing import Any, List, Dict, Optional
import asyncio

from llama_index.core import (
    VectorStoreIndex,
    SimpleDirectoryReader,
    StorageContext,
    load_index_from_storage,
    Settings,
    Document,
)
from llama_index.core.node_parser import SentenceSplitter

from src.knowledge.base import KnowledgeBase
from src.utils import logger, hashstr
from src.utils.datetime_utils import utc_isoformat

class LlamaIndexKB(KnowledgeBase):
    """Knowledge Base implementation using LlamaIndex"""

    def __init__(self, work_dir: str, **kwargs):
        super().__init__(work_dir)
        self.indices: Dict[str, VectorStoreIndex] = {}
        logger.info("LlamaIndexKB initialized")

    @property
    def kb_type(self) -> str:
        return "llamaindex"

    async def _create_kb_instance(self, db_id: str, config: dict) -> Any:
        """
        Create or load a LlamaIndex instance for the given database ID.
        In LlamaIndex, this corresponds to loading the StorageContext and Index.
        """
        persist_dir = os.path.join(self.work_dir, db_id, "storage")
        
        if os.path.exists(persist_dir):
            try:
                storage_context = StorageContext.from_defaults(persist_dir=persist_dir)
                index = load_index_from_storage(storage_context)
                logger.info(f"Loaded existing LlamaIndex for {db_id}")
                return index
            except Exception as e:
                logger.warning(f"Failed to load existing index for {db_id}: {e}. Creating new one.")
        
        # Create new empty index
        index = VectorStoreIndex.from_documents([])
        os.makedirs(persist_dir, exist_ok=True)
        index.storage_context.persist(persist_dir=persist_dir)
        logger.info(f"Created new LlamaIndex for {db_id}")
        return index

    async def _initialize_kb_instance(self, instance: Any) -> None:
        # No specific initialization needed for the instance object itself
        pass

    async def _get_index(self, db_id: str) -> VectorStoreIndex:
        if db_id in self.indices:
            return self.indices[db_id]
        
        index = await self._create_kb_instance(db_id, {})
        self.indices[db_id] = index
        return index

    async def add_content(self, db_id: str, items: list[str], params: dict | None = None) -> list[dict]:
        if db_id not in self.databases_meta:
            raise ValueError(f"Database {db_id} not found")

        index = await self._get_index(db_id)
        processed_items = []
        params = params or {}

        for item in items:
            try:
                # Use SimpleDirectoryReader for files
                if os.path.isfile(item):
                    reader = SimpleDirectoryReader(input_files=[item])
                    documents = reader.load_data()
                    
                    # Add metadata to documents
                    file_id = hashstr(os.path.basename(item), length=16)
                    for doc in documents:
                        doc.metadata["file_id"] = file_id
                        doc.metadata["filename"] = os.path.basename(item)
                        doc.metadata["path"] = item
                    
                    # Insert into index
                    # Note: LlamaIndex insert is synchronous by default
                    for doc in documents:
                        index.insert(doc)
                    
                    # Persist changes
                    persist_dir = os.path.join(self.work_dir, db_id, "storage")
                    index.storage_context.persist(persist_dir=persist_dir)

                    # Update metadata
                    self.files_meta[file_id] = {
                        "file_id": file_id,
                        "filename": os.path.basename(item),
                        "path": item,
                        "status": "done",
                        "database_id": db_id,
                        "created_at": utc_isoformat(),
                        "type": "file"
                    }
                    self._save_metadata()
                    
                    processed_items.append(self.files_meta[file_id])
                    logger.info(f"Added file {item} to LlamaIndex {db_id}")

                else:
                    logger.warning(f"Item {item} is not a file, skipping (URL support TODO)")
            
            except Exception as e:
                logger.error(f"Failed to add item {item}: {e}")
                # Create failed record
                file_id = hashstr(os.path.basename(item), length=16) if os.path.isfile(item) else "unknown"
                self.files_meta[file_id] = {
                    "file_id": file_id,
                    "filename": os.path.basename(item) if os.path.isfile(item) else item,
                    "path": item,
                    "status": "failed",
                    "error": str(e),
                    "database_id": db_id,
                    "created_at": utc_isoformat()
                }
                self._save_metadata()
                processed_items.append(self.files_meta[file_id])

        return processed_items

    async def update_content(self, db_id: str, file_ids: list[str], params: dict | None = None) -> list[dict]:
        # LlamaIndex update logic usually involves deleting and re-inserting
        # For simplicity, we'll implement delete + add
        # This is a placeholder implementation
        logger.info("Update content not fully optimized for LlamaIndex yet, performing re-ingestion")
        return []

    async def aquery(self, query_text: str, db_id: str, **kwargs) -> list[dict]:
        index = await self._get_index(db_id)
        
        # Use retriever instead of query_engine to avoid LLM calls
        # This makes LlamaIndex consistent with other KB types (Chroma, Milvus)
        # which only perform retrieval without LLM-based answer generation
        top_k = kwargs.get("top_k", 5)
        retriever = index.as_retriever(similarity_top_k=top_k)
        
        # Execute retrieval (no LLM call)
        retrieved_nodes = await asyncio.to_thread(retriever.retrieve, query_text)
        
        # Format results
        results = []
        for node in retrieved_nodes:
            results.append({
                "content": node.node.get_content(),
                "score": node.score,
                "metadata": node.node.metadata
            })
            
        return results

    async def delete_file(self, db_id: str, file_id: str) -> None:
        index = await self._get_index(db_id)
        
        # Delete from index using ref_doc_id (which we set as file_id in metadata if possible, 
        # but SimpleDirectoryReader creates its own doc IDs. 
        # We need to find nodes with matching metadata file_id and delete them.)
        
        # This is complex in LlamaIndex without keeping track of doc_ids.
        # For now, we'll just remove from metadata as a placeholder.
        if file_id in self.files_meta:
            del self.files_meta[file_id]
            self._save_metadata()
        logger.warning("Physical deletion from LlamaIndex storage not fully implemented yet")

    async def get_file_basic_info(self, db_id: str, file_id: str) -> dict:
        if file_id in self.files_meta:
            return {"meta": self.files_meta[file_id]}
        raise ValueError(f"File {file_id} not found")

    async def get_file_content(self, db_id: str, file_id: str) -> dict:
        # Retrieving exact content chunks for a file is tricky without querying
        return {"lines": []}

    async def get_file_info(self, db_id: str, file_id: str) -> dict:
        return await self.get_file_basic_info(db_id, file_id)
