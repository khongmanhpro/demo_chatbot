#!/usr/bin/env python3
"""
Milvus Debug &  Test Script
Comprehensive testing for Milvus KB integration
"""

import sys
import os
import asyncio
sys.path.insert(0, os.getcwd())

from pymilvus import connections, utility, Collection, db
from src.knowledge import knowledge_base
from src.knowledge.manager import KnowledgeBaseManager
from src.utils import logger

import logging
logging.basicConfig(level=logging.INFO)

def test_milvus_connection():
    """Test 1: Direct Milvus connection"""
    print("=" * 80)
    print("TEST 1: Direct Milvus Connection")
    print("=" * 80)
    
    # Try different URIs
    uris_to_try = [
        "http://localhost:19530",
        "http://milvus:19530",
        "http://127.0.0.1:19530",
    ]
    
    for uri in uris_to_try:
        try:
            print(f"\n📡 Trying URI: {uri}")
            connections.connect(
                alias="test_connection",
                uri=uri,
                token="",  # Empty token for local dev
                timeout=5
            )
            
            print(f"✅ Connected successfully to {uri}")
            
            # Get server info
            version = utility.get_server_version()
            print(f"   Milvus version: {version}")
            
            # List databases
            databases = db.list_database()
            print(f"   Databases: {databases}")
            
            # List collections
            collections = utility.list_collections()
            print(f"   Collections: {collections}")
            
            connections.disconnect("test_connection")
            return uri  # Return working URI
            
        except Exception as e:
            print(f"❌ Failed to connect to {uri}: {e}")
            continue
    
    print("\n⚠️  FAILED: Could not connect to Milvus with any URI!")
    return None

async def test_milvus_kb_initialization(working_uri):
    """Test 2: MilvusKB initialization"""
    print("\n" + "=" * 80)
    print("TEST 2: MilvusKB Initialization")
    print("=" * 80)
    
    try:
        # Check if knowledge_base manager has Milvus
        kb_manager = knowledge_base
        
        # Try to create a test Milvus DB
        print("\n📝 Creating test Milvus database...")
        
        # Set correct URI in env (override default)
        os.environ['MILVUS_URI'] = working_uri
        
        test_db = await kb_manager.create_database(
            name="Test Milvus DB",
            kb_type="milvus",
            description="Test database for Milvus"
        )
        
        print(f"✅ Created Milvus KB: {test_db}")
        return test_db['id']
        
    except Exception as e:
        print(f"❌ Failed to initialize MilvusKB: {e}")
        import traceback
        traceback.print_exc()
        return None

async def test_milvus_ingest(db_id):
    """Test 3: Ingest test document"""
    print("\n" + "=" * 80)
    print("TEST 3: Document Ingestion")
    print("=" * 80)
    
    try:
        # Create a simple test file
        test_content = """
        Bảo hiểm nhân thọ ABC cung cấp quyền lợi tử vong lên đến 1 tỷ đồng.
        Sản phẩm này phù hợp cho người từ 18-65 tuổi.
        Phí bảo hiểm hàng năm là 5 triệu đồng.
        Điều khoản loại trừ: Tự tử trong 2 năm đầu.
        """
        
        test_file = "/tmp/test_insurance_doc.txt"
        with open(test_file, "w", encoding="utf-8") as f:
            f.write(test_content)
        
        print(f"📄 Created test file: {test_file}")
        
        # Ingest via API
        print("📤 Uploading to Milvus...")
        result = await knowledge_base.add_content(
            db_id=db_id,
            items=[test_file],
            params={"content_type": "file"}
        )
        
        print(f"✅ Ingest result: {result}")
        
        # Verify data in Milvus
        print("\n🔍 Verifying data in Milvus...")
        connections.connect("verify", uri=os.environ['MILVUS_URI'])
        
        if utility.has_collection(db_id):
            collection = Collection(db_id)
            count = collection.num_entities
            print(f"✅ Collection has {count} entities")
        else:
            print(f"⚠️  Collection {db_id} not found")
        
        connections.disconnect("verify")
        
        return True
        
    except Exception as e:
        print(f"❌ Ingestion failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def test_milvus_query(db_id):
    """Test 4: Query test"""
    print("\n" + "=" * 80)
    print("TEST 4: Query Test")
    print("=" * 80)
    
    test_queries = [
        "bảo hiểm nhân thọ",
        "quyền lợi tử vong",
        "phí bảo hiểm",
        "điều khoản loại trừ"
    ]
    
    for query in test_queries:
        try:
            print(f"\n🔎 Query: '{query}'")
            results = await knowledge_base.query(
                db_id=db_id,
                query_text=query,
                top_k=5
            )
            
            print(f"   ✅ Found {len(results)} results")
            if results:
                first = results[0]
                content = first.get('content', '')[:100]
                score = first.get('score', 0)
                print(f"      Top result (score={score:.2f}): {content}...")
        
        except Exception as e:
            print(f"   ❌ Query failed: {e}")

async def test_milvus_tool_creation():
    """Test 5: Check if Milvus KB tool is created"""
    print("\n" + "=" * 80)
    print("TEST 5: Tool Creation Verification")
    print("=" * 80)
    
    from src.agents.common.tools import get_buildin_tools
    
    all_tools = get_buildin_tools()
    kb_tools = [t for t in all_tools if hasattr(t, 'metadata') and 
                t.metadata and 'knowledgebase' in t.metadata.get('tag', [])]
    
    print(f"\n📊 Total tools: {len(all_tools)}")
    print(f"📚 KB tools: {len(kb_tools)}")
    
    milvus_tools = []
    for tool in kb_tools:
        desc = tool.description.lower()
        if 'milvus' in desc:
            milvus_tools.append(tool)
            print(f"   ✅ Found Milvus tool: {tool.name}")
    
    if not milvus_tools:
        print("   ⚠️  No Milvus-specific tool found")
        print("   KB tools available:")
        for tool in kb_tools:
            print(f"     - {tool.name}")
    
    return len(milvus_tools) > 0

async def main():
    print("🚀 Starting Milvus Comprehensive Test Suite")
    print("=" * 80)
    
    # Test 1: Connection
    working_uri = test_milvus_connection()
    if not working_uri:
        print("\n❌ CRITICAL: Cannot connect to Milvus. Exiting.")
        return False
    
    # Test 2: KB Initialization
    db_id = await test_milvus_kb_initialization(working_uri)
    if not db_id:
        print("\n❌ CRITICAL: Cannot initialize MilvusKB. Exiting.")
        return False
    
    # Test 3: Ingestion
    ingest_ok = await test_milvus_ingest(db_id)
    if not ingest_ok:
        print("\n⚠️  WARNING: Ingestion failed")
    
    # Test 4: Query
    await test_milvus_query(db_id)
    
    # Test 5: Tool creation
    tool_ok = await test_milvus_tool_creation()
    
    # Summary
    print("\n" + "=" * 80)
    print("📊 SUMMARY")
    print("=" * 80)
    print(f"✅ Connection: {working_uri}")
    print(f"✅ Initialization: DB ID = {db_id}")
    print(f"{'✅' if ingest_ok else '⚠️ '} Ingestion: {'Success' if ingest_ok else 'Failed'}")
    print(f"{'✅' if tool_ok else '⚠️ '} Tool Creation: {'Success' if tool_ok else 'No tool'}")
    
    print("\n🎯 RECOMMENDATION:")
    if working_uri and db_id and ingest_ok and tool_ok:
        print("   ✅ Milvus is FULLY OPERATIONAL!")
        print("   Update .env: MILVUS_URI={}".format(working_uri))
        return True
    else:
        print("   ⚠️  Milvus has issues. Check logs above.")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
