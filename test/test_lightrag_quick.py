#!/usr/bin/env python3
"""Test LightRAG with existing KB"""
import sys
sys.path.insert(0, '.')

import asyncio
from src.knowledge import knowledge_base

async def test_existing_lightrag():
    # Get existing LightRAG KB
    dbs = knowledge_base.get_databases()['databases']
    lightrag_dbs = [d for d in dbs if d.get('type') == 'lightrag']
    
    if not lightrag_dbs:
        print("❌ No LightRAG KB found")
        return False
    
    db_id = lightrag_dbs[0]['id']
    print(f"✅ Found LightRAG KB: {db_id}")
    
    # Test ingestion with SHORT DOCUMENT
    test_content = """Bảo hiểm ABC: Quyền lợi tử vong 1 tỷ đồng. Phí 5 triệu/năm."""
    test_file = "/tmp/lightrag_quick_test.txt"
    
    with open(test_file, "w") as f:
        f.write(test_content)
    
    print(f"\n📤 Testing ingestion...")
    try:
        result = await knowledge_base.add_content(
            db_id=db_id,
            items=[test_file],
            params={"content_type": "file"}
        )
        print(f"✅ Ingestion result: {result[0].get('status')}")
    except Exception as e:
        print(f"❌ Ingestion failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test query
    print(f"\n🔎 Testing query...")
    try:
        results = await knowledge_base.query(
            db_id=db_id,
            query_text="quyền lợi",
            top_k=3
        )
        print(f"✅ Query returned: {type(results)} with length {len(results) if hasattr(results, '__len__') else 'N/A'}")
        if results:
            print(f"   Preview: {str(results)[:200]}...")
    except Exception as e:
        print(f"❌ Query failed: {e}")  
    
    return True

if __name__ == "__main__":
    asyncio.run(test_existing_lightrag())
