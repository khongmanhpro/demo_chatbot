#!/usr/bin/env python3
"""Simple Milvus connection test - Fixed version"""
import sys
sys.path.insert(0, '.')

from pymilvus import connections, utility, db

def test_connection():
    """Test Milvus connection with proper cleanup"""
    uris = [
        "http://localhost:19530",
        "http://milvus:19530",
    ]
    
    for uri in uris:
        alias = f"test_{uri.replace(':', '_').replace('/', '_')}"
        try:
            print(f"\n🔗 Testing: {uri}")
            connections.connect(
                alias=alias,
                uri=uri,
                token=""
            )
            
            # Try to get version (will fail if not properly connected)
            try:
                version = utility.get_server_version(using=alias)
                print(f"✅ SUCCESS! Milvus version: {version}")
                
                # List databases
                databases = db.list_database(using=alias)
                print(f"   Databases: {databases}")
                
                # List collections
                collections = utility.list_collections(using=alias)
                print(f"   Collections: {collections}")
                
                connections.disconnect(alias)
                return uri
            except Exception as e2:
                print(f"⚠️  Connected but query failed: {e2}")
                connections.disconnect(alias)
                
        except Exception as e:
            print(f"❌ Connection failed: {e}")
    
    return None

if __name__ == "__main__":
    print("🧪 Simple Milvus Connection Test")
    print("=" * 60)
    
    working_uri = test_connection()
    
    print("\n" + "=" * 60)
    if working_uri:
        print(f"✅ RESULT: Milvus is accessible at {working_uri}")
        print(f"\n📝 Update your .env:")
        print(f"   MILVUS_URI={working_uri}")
    else:
        print("❌ RESULT: Cannot connect to Milvus")
        print("\n🔧 Troubleshooting:")
        print("   1. Check if Milvus container is running:")
        print("      docker ps | grep milvus")
        print("   2. Check Milvus logs:")
        print("      docker logs milvus --tail 100")
        print("   3. Verify port 19530 is exposed:")
        print("      docker port milvus")
