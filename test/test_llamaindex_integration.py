import asyncio
import os
import shutil
from src.knowledge.factory import KnowledgeBaseFactory
from src.utils import logger
from dotenv import load_dotenv
from llama_index.core import Settings
from llama_index.llms.openai import OpenAI

load_dotenv()

# Configure global settings
Settings.llm = OpenAI(model="gpt-4o-mini")

async def test_llamaindex_integration():
    work_dir = "./test_llamaindex_data"
    
    # Clean up previous test run
    if os.path.exists(work_dir):
        shutil.rmtree(work_dir)
    
    try:
        logger.info("Starting LlamaIndex integration test...")
        
        # 1. Create KB instance
        kb = KnowledgeBaseFactory.create("llamaindex", work_dir)
        logger.info(f"Created KB instance: {kb.kb_type}")
        
        # 2. Create database
        db_info = kb.create_database(
            database_name="test_db",
            description="Test LlamaIndex Database",
            embed_info={"name": "text-embedding-3-small"} # Dummy info, LlamaIndex handles its own embeddings usually
        )
        db_id = db_info["db_id"]
        logger.info(f"Created database: {db_id}")
        
        # 3. Create a dummy file
        test_file_path = os.path.join(work_dir, "test_doc.txt")
        with open(test_file_path, "w") as f:
            f.write("LlamaIndex is a data framework for LLM applications.\nIt helps you ingest, structure, and access private data.")
        
        # 4. Add content
        logger.info("Adding content...")
        await kb.add_content(db_id, [test_file_path])
        
        # 5. Query
        logger.info("Querying...")
        results = await kb.aquery("What is LlamaIndex?", db_id)
        
        logger.info(f"Query results: {results}")
        
        if results and "LlamaIndex" in results[0]["content"]:
            logger.info("SUCCESS: LlamaIndex integration verified!")
        else:
            logger.error("FAILURE: Query did not return expected results.")
            
    except Exception as e:
        logger.error(f"Test failed with error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Cleanup
        if os.path.exists(work_dir):
            shutil.rmtree(work_dir)

if __name__ == "__main__":
    asyncio.run(test_llamaindex_integration())
