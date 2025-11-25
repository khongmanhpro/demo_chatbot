#!/usr/bin/env python3
"""
LightRAG Verification Test
Test entity extraction, graph queries, and reasoning capabilities
"""

import sys
import os
import asyncio
sys.path.insert(0, os.getcwd())

from src.knowledge import knowledge_base
from src.agents.common.tools import get_buildin_tools
from src.utils import logger

import logging
logging.basicConfig(level=logging.INFO)

async def test_lightrag():
    """Comprehensive LightRAG test"""
    print("=" * 80)
    print("🧠 LIGHTRAG VERIFICATION TEST")
    print("=" * 80)
    
    # Step 1: Find LightRAG KB
    print("\n📚 Step 1: Finding LightRAG Knowledge Base")
    print("-" * 80)
    
    all_dbs_response = knowledge_base.get_databases()
    all_dbs_list = all_dbs_response.get('databases', [])
    lightrag_dbs = []
    
    # API returns a list of database info dicts
    for db_info in all_dbs_list:
        db_id = db_info.get('id')
        kb_type = db_info.get('type', 'unknown')
        if kb_type == 'lightrag':
            lightrag_dbs.append(db_info)
            print(f"✅ Found LightRAG KB: {db_id}")
            print(f"   Name: {db_info.get('name', 'N/A')}")
            print(f"   Description: {db_info.get('description', 'N/A')}")
    
    if not lightrag_dbs:
        print("❌ No LightRAG KB found!")
        print("   Creating one...")
        
        try:
            new_db = await knowledge_base.create_database(
                name="LightRAG Insurance KB",
                kb_type="lightrag",
                description="Graph-based knowledge for insurance reasoning"
            )
            db_id = new_db['id']
            print(f"✅ Created new LightRAG KB: {db_id}")
        except Exception as e:
            print(f"❌ Failed to create LightRAG KB: {e}")
            return False
    else:
        db_id = lightrag_dbs[0].get('id')
        print(f"\n✅ Using existing LightRAG KB: {db_id}")
    
    # Step 2: Check entities & relationships
    print("\n🔍 Step 2: Checking Entities & Relationships")
    print("-" * 80)
    
    try:
        # Query Milvus collections directly to count
        from pymilvus import connections, Collection, utility
        
        connections.connect("lightrag_check", uri="http://localhost:19530")
        
        # Check entities collection
        entities_collection_name = f"{db_id}_entities"
        if utility.has_collection(entities_collection_name):
            entities_col = Collection(entities_collection_name)
            entities_col.load()
            entity_count = entities_col.num_entities
            print(f"✅ Entities collection: {entity_count} entities")
        else:
            print(f"⚠️  Entities collection not found: {entities_collection_name}")
            entity_count = 0
        
        # Check relationships collection
        relations_collection_name = f"{db_id}_relationships"
        if utility.has_collection(relations_collection_name):
            rel_col = Collection(relations_collection_name)
            rel_col.load()
            rel_count = rel_col.num_entities
            print(f"✅ Relationships collection: {rel_count} relationships")
        else:
            print(f"⚠️  Relationships collection not found")
            rel_count = 0
        
        connections.disconnect("lightrag_check")
        
        if entity_count == 0 and rel_count == 0:
            print("\n⚠️  No data in LightRAG. Data needs to be ingested.")
            has_data = False
        else:
            has_data = True
            
    except Exception as e:
        print(f"❌ Error checking LightRAG data: {e}")
        import traceback
        traceback.print_exc()
        has_data = False
    
    # Step 3: Test query (if has data)
    if has_data:
        print("\n🔎 Step 3: Testing LightRAG Query")
        print("-" * 80)
        
        test_queries = [
            "bảo hiểm nhân thọ",
            "quyền lợi",
            "mối quan hệ giữa bảo hiểm và quyền lợi"
        ]
        
        for query in test_queries:
            try:
                print(f"\n  Query: '{query}'")
                
                # Use knowledge_base API
                results = await knowledge_base.query(
                    db_id=db_id,
                    query_text=query,
                    top_k=5
                )
                
                if isinstance(results, list):
                    print(f"  ✅ Got {len(results)} results")
                    if results:
                        first = results[0]
                        if isinstance(first, dict):
                            content = str(first.get('content', first))[:100]
                        else:
                            content = str(first)[:100]
                        print(f"     Preview: {content}...")
                elif isinstance(results, str):
                    print(f"  ✅ Got string result: {results[:100]}...")
                else:
                    print(f"  ⚠️  Unexpected result type: {type(results)}")
                    
            except Exception as e:
                print(f"  ❌ Query failed: {e}")
    else:
        print("\n⏭️  Step 3: Skipped (no data to query)")
    
    # Step 4: Check if LightRAG tool is created
    print("\n🛠️  Step 4: Checking LightRAG Tool Creation")
    print("-" * 80)
    
    all_tools = get_buildin_tools()
    kb_tools = [t for t in all_tools if hasattr(t, 'metadata') and 
                t.metadata and 'knowledgebase' in t.metadata.get('tag', [])]
    
    lightrag_tool = None
    for tool in kb_tools:
        tool_meta = getattr(tool, 'metadata', {})
        # Check if this tool is for LightRAG
        if db_id in tool.name or 'lightrag' in tool.description.lower():
            lightrag_tool = tool
            break
    
    if lightrag_tool:
        print(f"✅ LightRAG tool found: {lightrag_tool.name}")
        print(f"   Description: {lightrag_tool.description[:100]}...")
        tool_exists = True
    else:
        print("⚠️  LightRAG tool not found in builtin tools")
        print("   Available KB tools:")
        for tool in kb_tools:
            print(f"     - {tool.name}")
        tool_exists = False
    
    # Summary
    print("\n" + "=" * 80)
    print("📊 SUMMARY")
    print("=" * 80)
    print(f"{'✅' if lightrag_dbs or db_id else '❌'} LightRAG KB exists: {db_id if db_id else 'None'}")
    print(f"{'✅' if has_data else '⚠️ '} Has data: {entity_count if has_data else 0} entities, {rel_count if has_data else 0} relationships")
    print(f"{'✅' if tool_exists else '⚠️ '} Tool created: {'Yes' if tool_exists else 'No'}")
    
    print("\n🎯 RECOMMENDATION:")
    if has_data and tool_exists:
        print("   ✅ LightRAG is FULLY OPERATIONAL!")
        print("   Can be used for graph-based reasoning queries.")
        return True
    elif not has_data:
        print("   ⚠️  LightRAG needs data ingestion.")
        print("   Upload documents via UI or API to populate entities/relationships.")
        return False
    else:
        print("   ⚠️  Check KB tool creation logic.")
        return False

if __name__ == "__main__":
    result = asyncio.run(test_lightrag())
    sys.exit(0 if result else 1)
