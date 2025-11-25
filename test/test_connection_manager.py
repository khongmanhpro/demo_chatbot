#!/usr/bin/env python3
"""Test ChromaDB connection manager"""
import sys
sys.path.insert(0, '.')

import asyncio
from src.knowledge import knowledge_base

async def test_connection_manager():
    print("🧪 Testing ChromaDB Connection Manager")
    print("=" * 60)
    
    # Get ChromaKB instance
    chroma_kb = knowledge_base.kb_instances.get('chroma')
    
    if not chroma_kb:
        print("❌ ChromaKB instance not found")
        return False
    
    # Test 1: Get client
    print("\n test 1: Get ChromaDB client via connection manager")
    try:
        client = await chroma_kb.connection_manager.get_client()
        print(f"✅ Client obtained: {type(client)}")
    except Exception as e:
        print(f"❌ Failed to get client: {e}")
        return False
    
    # Test 2: Health check
    print("\n✓ Test 2: Health check")
    try:
        is_healthy = await chroma_kb.connection_manager._health_check()
        print(f"✅ Health: {'Healthy' if is_healthy else 'Unhealthy'}")
    except Exception as e:
        print(f"❌ Health check failed: {e}")
    
    # Test 3: Get stats
    print("\n✓ Test 3: Connection stats")
    try:
        stats = chroma_kb.connection_manager.get_stats()
        print(f"✅ Stats:")
        for key, value in stats.items():
            print(f"   {key}: {value}")
    except Exception as e:
        print(f"❌ Failed to get stats: {e}")
    
    # Test 4: Query (end-to-end test)
    print("\n✓ Test 4: End-to-end query test")
    try:
        # Get first ChromaDB KB
        dbs = knowledge_base.get_databases()['databases']
        chroma_dbs = [d for d in dbs if d.get('type') == 'chroma']
        
        if chroma_dbs:
            db_id = chroma_dbs[0]['id']
            print(f"   Testing with KB: {db_id}")
            
            results = await knowledge_base.query(
                db_id=db_id,
                query_text="bảo hiểm",
                top_k=3
            )
            print(f"✅ Query returned {len(results)} results")
        else:
            print("⚠️  No ChromaDB KBs found to test")
            
    except Exception as e:
        print(f"❌ Query test failed: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("✅ Connection Manager Tests Complete!")
    return True

if __name__ == "__main__":
    asyncio.run(test_connection_manager())
