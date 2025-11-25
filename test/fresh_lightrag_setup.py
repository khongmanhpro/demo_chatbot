#!/usr/bin/env python3
"""Create fresh LightRAG KB and test"""
import sys
sys.path.insert(0, '.')

import asyncio
import json
from src.knowledge import knowledge_base

async def fresh_lightrag_setup():
    print("🔧 Setting up fresh LightRAG KB")
    
    # Step 1: Create KB
    print("\n📝 Creating LightRAG KB...")
    try:
        new_kb = await knowledge_base.create_database(
            database_name="LightRAG Insurance",
            kb_type="lightrag",
            description="Graph RAG for insurance reasoning"
        )
        db_id = new_kb.get('id') or new_kb.get('db_id')
        print(f"✅ Created: {db_id}")
    except Exception as e:
        if "ALREADY_EXISTS" in str(e):
            print(f"⚠️  KB exists, using it: {e}")
            # Extract db_id from error message
            import re
            match = re.search(r"'db_id': '([^']+)'", str(e))
            if match:
                db_id = match.group(1)
                print(f"   Using DB ID: {db_id}")
            else:
                print("❌ Cannot extract DB ID")
                return False
        else:
            print(f"❌ Create failed: {e}")
            return False
    
    # Step 2: Quick ingest test (minimal document)
    print("\n📤 Testing with MINIMAL document...")
    test_content = "Bảo hiểm ABC: Quyền lợi tử vong 500 triệu VNĐ. Phí: 3 triệu/năm."
    test_file = "/tmp/lightrag_minimal.txt"
    
    with open(test_file, "w") as f:
        f.write(test_content)
    
    try:
        result = await knowledge_base.add_content(
            db_id=db_id,
            items=[test_file],
            params={"content_type": "file"}
        )
        status = result[0].get('status', 'unknown')
        print(f"✅ Ingestion status: {status}")
        
        if status == 'done':
            print("   🎉 SUCCESS!")
            
            # Quick query test
            print("\n� Testing query...")
            query_result = await knowledge_base.query(
                db_id=db_id,
                query_text="bảo hiểm",
                top_k=2
            )
            print(f"✅ Query returned: {type(query_result)}")
            if query_result:
                preview = str(query_result)[:200]
                print(f"   Preview: {preview}...")
            
            return True
        else:
            print(f"⚠️  Status is '{status}', not 'done'")
            return False
            
    except Exception as e:
        print(f"❌ Ingestion/Query failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(fresh_lightrag_setup())
    print(f"\n{'✅ LightRAG WORKS!' if success else '❌ LightRAG FAILED'}")
    sys.exit(0 if success else 1)
