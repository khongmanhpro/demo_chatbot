#!/usr/bin/env python3
"""
LightRAG Setup & Test Script
Create LightRAG KB, ingest data, and verify functionality
"""

import sys
import os
import asyncio
sys.path.insert(0, os.getcwd())

from src.knowledge import knowledge_base
from src.utils import logger

import logging
logging.basicConfig(level=logging.INFO)

async def setup_lightrag():
    """Complete LightRAG setup and test"""
    print("=" * 80)
    print("🧠 LIGHTRAG SETUP & TEST")
    print("=" * 80)
    
    # Step 1: Create LightRAG KB
    print("\n📝 Step 1: Creating LightRAG Knowledge Base")
    print("-" * 80)
    
    try:
        new_kb = await knowledge_base.create_database(
            database_name="LightRAG Insurance KB",
            kb_type="lightrag",
            description="Graph-based knowledge base for insurance reasoning with entity extraction"
        )
        
        db_id = new_kb.get('id') or new_kb.get('db_id')
        print(f"✅ Created LightRAG KB: {db_id}")
        print(f"   Name: {new_kb.get('name')}")
        
    except Exception as e:
        print(f"❌ Failed to create LightRAG KB: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Step 2: Prepare test document
    print("\n📄 Step 2: Preparing Test Document")
    print("-" * 80)
    
    test_content = """
# Bảo Hiểm Nhân Thọ ABC

## Giới Thiệu
Bảo hiểm nhân thọ ABC là sản phẩm bảo hiểm ưu việt của công ty bảo hiểm XYZ.

## Quyền Lợi Bảo Hiểm

### Quyền Lợi Tử Vong
Công ty sẽ chi trả quyền lợi tử vong lên đến 1 tỷ đồng cho người thụ hưởng 
khi người được bảo hiểm tử vong trong thời gian hợp đồng hiệu lực.

### Quyền Lợi Thương Tật
Nếu người được bảo hiểm bị thương tật toàn bộ vĩnh viễn, công ty sẽ chi trả 
100% số tiền bảo hiểm.

## Đối Tượng Bảo Hiểm
Sản phẩm này phù hợp cho người từ 18 đến 65 tuổi, có sức khỏe tốt.

## Phí Bảo Hiểm
Phí bảo hiểm hàng năm là 5 triệu đồng cho mức bảo hiểm 500 triệu đồng.

## Điều Khoản Loại Trừ

Công ty sẽ không chi trả quyền lợi trong các trường hợp sau:
1. Tự tử trong 2 năm đầu kể từ ngày hợp đồng có hiệu lực
2. Tham gia các hoạt động nguy hiểm như nhảy dù, lặn biển
3. Sử dụng ma túy hoặc chất kích thích

## Quy Trình Bồi Thường

### Bước 1: Thông Báo
Người thụ hưởng cần thông báo cho công ty trong vòng 15 ngày kể từ sự kiện.

### Bước 2: Cung Cấp Hồ Sơ
Chuẩn bị các giấy tờ cần thiết như giấy chứng tử, hồ sơ bệnh án.

### Bước 3: Thẩm Định
Công ty sẽ thẩm định hồ sơ trong vòng 20 ngày làm việc.

### Bước 4: Chi Trả
Nếu được chấp nhận, tiền bồi thường sẽ được chi trả trong vòng 5 ngày làm việc.
"""
    
    test_file = "/tmp/test_lightrag_insurance.md"
    with open(test_file, "w", encoding="utf-8") as f:
        f.write(test_content)
    
    print(f"✅ Created test file: {test_file}")
    print(f"   Size: {len(test_content)} characters")
    
    # Step 3: Ingest to LightRAG
    print("\n📤 Step 3: Ingesting to LightRAG")
    print("-" * 80)
    print("⚠️  Note: LightRAG uses LLM for entity extraction - this may take 1-2 minutes...")
    
    try:
        result = await knowledge_base.add_content(
            db_id=db_id,
            items=[test_file],
            params={"content_type": "file"}
        )
        
        print(f"✅ Ingestion result: {result}")
        
        if result and len(result) > 0:
            file_status = result[0].get('status', 'unknown')
            print(f"   File status: {file_status}")
            
            if file_status == 'done':
                print("   ✅ File processed successfully!")
            else:
                print(f"   ⚠️  File status is '{file_status}', not 'done'")
        
    except Exception as e:
        print(f"❌ Ingestion failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Step 4: Wait a bit for indexing
    print("\n⏳ Waiting 5 seconds for indexing...")
    await asyncio.sleep(5)
    
    # Step 5: Verify entities in Milvus
    print("\n🔍 Step 4: Verifying Entities in Milvus")
    print("-" * 80)
    
    try:
        from pymilvus import connections, Collection, utility
        
        connections.connect("verify_lightrag", uri="http://localhost:19530")
        
        # Check entities collection
        entities_collection_name = f"{db_id}_entities"
        if utility.has_collection(entities_collection_name):
            entities_col = Collection(entities_collection_name)
            entities_col.load()
            entity_count = entities_col.num_entities
            print(f"✅ Entities collection exists: {entity_count} entities")
            
            # Sample some entities
            if entity_count > 0:
                results = entities_col.query(
                    expr="",
                    output_fields=["content"],
                    limit=5
                )
                print(f"   Sample entities:")
                for i, r in enumerate(results[:3], 1):
                    print(f"     {i}. {r.get('content', 'N/A')[:60]}...")
        else:
            print(f"⚠️  Entities collection not found: {entities_collection_name}")
            entity_count = 0
        
        # Check relationships
        relations_collection_name = f"{db_id}_relationships"
        if utility.has_collection(relations_collection_name):
            rel_col = Collection(relations_collection_name)
            rel_col.load()
            rel_count = rel_col.num_entities
            print(f"✅ Relationships collection exists: {rel_count} relationships")
        else:
            print(f"⚠️  Relationships collection not found")
            rel_count = 0
        
        connections.disconnect("verify_lightrag")
        
    except Exception as e:
        print(f"❌ Error verifying Milvus: {e}")
        entity_count = 0
        rel_count = 0
    
    # Step 6: Test Query
    print("\n🔎 Step 5: Testing LightRAG Query")
    print("-" * 80)
    
    test_queries = [
        "quyền lợi tử vong",
        "điều khoản loại trừ",
        "mối quan hệ giữa bảo hiểm và người được bảo hiểm"
    ]
    
    for query in test_queries:
        try:
            print(f"\n  Query: '{query}'")
            results = await knowledge_base.query(
                db_id=db_id,
                query_text=query,
                top_k=3
            )
            
            if results:
                print(f"  ✅ Got {len(results)} results")
                if isinstance(results, list) and len(results) > 0:
                    first = results[0]
                    if isinstance(first, dict):
                        content = str(first.get('content', first))[:100]
                    else:
                        content = str(first)[:100]
                    print(f"     Top result: {content}...")
            else:
                print(f"  ⚠️  No results")
                
        except Exception as e:
            print(f"  ❌ Query failed: {e}")
    
    # Step 7: Check tool creation
    print("\n🛠️  Step 6: Verifying Tool Creation")
    print("-" * 80)
    
    from src.agents.common.tools import get_buildin_tools
    
    all_tools = get_buildin_tools()
    kb_tools = [t for t in all_tools if hasattr(t, 'metadata') and 
                t.metadata and 'knowledgebase' in t.metadata.get('tag', [])]
    
    lightrag_tool_found = False
    for tool in kb_tools:
        if db_id in tool.name or 'lightrag' in tool.description.lower():
            print(f"✅ LightRAG tool found: {tool.name}")
            lightrag_tool_found = True
            break
    
    if not lightrag_tool_found:
        print("⚠️  LightRAG tool not auto-created yet")
        print("   Available KB tools:")
        for tool in kb_tools[:5]:
            print(f"     - {tool.name}")
    
    # Summary
    print("\n" + "=" * 80)
    print("📊 SUMMARY")
    print("=" * 80)
    print(f"✅ LightRAG KB created: {db_id}")
    print(f"✅ Document ingested: {test_file}")
    print(f"{'✅' if entity_count > 0 else '⚠️ '} Entities extracted: {entity_count}")
    print(f"{'✅' if rel_count > 0 else '⚠️ '} Relationships extracted: {rel_count}")
    print(f"{'✅' if lightrag_tool_found else '⚠️ '} Tool created: {lightrag_tool_found}")
    
    print("\n🎯 RESULT:")
    if entity_count > 0 and rel_count > 0:
        print("   ✅ LightRAG is NOW OPERATIONAL!")
        print("   Entity extraction and graph building works correctly.")
        return True
    else:
        print("   ⚠️  LightRAG setup incomplete - check logs above")
        return False

if __name__ == "__main__":
    success = asyncio.run(setup_lightrag())
    sys.exit(0 if success else 1)
