#!/usr/bin/env python3
"""
Script kiểm tra Milvus connection và knowledge base data
"""
import os
import sys
from dotenv import load_dotenv

# Load environment
load_dotenv(".env", override=True)

try:
    from pymilvus import Collection, connections, utility, db
except ImportError:
    print("❌ pymilvus chưa được cài đặt")
    print("   Chạy trong Docker container: docker compose exec api python check_milvus_kb.py")
    sys.exit(1)

def check_milvus_connection():
    """Kiểm tra kết nối Milvus"""
    print("=" * 60)
    print("1. KIỂM TRA KẾT NỐI MILVUS")
    print("=" * 60)
    
    milvus_uri = os.getenv("MILVUS_URI", "http://milvus:19530")
    milvus_token = os.getenv("MILVUS_TOKEN", "")
    
    print(f"URI: {milvus_uri}")
    print(f"Token: {'***' if milvus_token else '(empty)'}")
    print("-" * 60)
    
    try:
        # Test connection
        alias = "test_connection"
        connections.connect(alias=alias, uri=milvus_uri, token=milvus_token)
        print("✅ Kết nối Milvus thành công!")
        
        # List databases
        try:
            databases = db.list_database()
            print(f"\n📁 Databases: {databases}")
            
            # Use default database
            milvus_db = os.getenv("MILVUS_DB", "yuxi_know")
            if milvus_db in databases:
                db.using_database(milvus_db)
                print(f"✅ Đang sử dụng database: {milvus_db}")
            else:
                print(f"⚠️  Database '{milvus_db}' chưa tồn tại (sẽ được tạo khi cần)")
        except Exception as e:
            print(f"⚠️  Không thể list databases: {e}")
        
        # List collections
        collections = utility.list_collections(using=alias)
        print(f"\n📚 Collections trong Milvus: {len(collections)}")
        
        if collections:
            print("\nChi tiết collections:")
            for coll_name in collections:
                try:
                    collection = Collection(coll_name, using=alias)
                    collection.load()
                    num_entities = collection.num_entities
                    print(f"  - {coll_name}: {num_entities:,} entities")
                except Exception as e:
                    print(f"  - {coll_name}: ❌ Lỗi ({e})")
        else:
            print("  ⚠️  Chưa có collection nào")
        
        connections.disconnect(alias)
        return True, collections
        
    except Exception as e:
        print(f"❌ Kết nối Milvus thất bại: {e}")
        return False, []

def check_kb_files():
    """Kiểm tra files trong knowledge base"""
    print("\n" + "=" * 60)
    print("2. KIỂM TRA FILES TRONG KNOWLEDGE BASE")
    print("=" * 60)
    
    try:
        # Import knowledge base manager
        sys.path.insert(0, '/app' if os.getenv('RUNNING_IN_DOCKER') else '.')
        from src.knowledge import knowledge_base
        
        result = knowledge_base.get_databases()
        databases = result.get('databases', []) if isinstance(result, dict) else result
        print(f"\n📊 Tổng số Knowledge Bases: {len(databases)}")
        
        if not databases:
            print("  ⚠️  Chưa có knowledge base nào")
            return
        
        for db_info in databases:
            db_id = db_info.get('db_id', 'unknown') if isinstance(db_info, dict) else str(db_info)
            db_name = db_info.get('name', 'Unknown') if isinstance(db_info, dict) else 'Unknown'
            kb_type = db_info.get('kb_type', 'unknown') if isinstance(db_info, dict) else 'unknown'
            
            print(f"\n📁 {db_name} (ID: {db_id}, Type: {kb_type})")
            
            # Get files from database info
            files = db_info.get('files', {})
            file_count = len(files) if files else 0
            print(f"  Files: {file_count}")
            
            if files:
                # Count by status
                status_count = {}
                for file_id, file_info in files.items():
                    if isinstance(file_info, dict):
                        status = file_info.get('status', 'unknown')
                        status_count[status] = status_count.get(status, 0) + 1
                
                if status_count:
                    print(f"  Status:")
                    for status, count in status_count.items():
                        icon = "✅" if status == "done" else "⏳" if status == "processing" else "❌"
                        print(f"    {icon} {status}: {count}")
                    
                    # Show recent files
                    print(f"\n  Recent files (top 5):")
                    count = 0
                    for file_id, file_info in files.items():
                        if count >= 5:
                            break
                        if isinstance(file_info, dict):
                            filename = file_info.get('filename', 'unknown')
                            status = file_info.get('status', 'unknown')
                            print(f"    - {filename} [{status}]")
                            count += 1
            else:
                print("  ⚠️  Chưa có files nào")
        
    except Exception as e:
        print(f"❌ Lỗi khi kiểm tra KB: {e}")
        import traceback
        traceback.print_exc()

def test_query(db_id=None):
    """Test query knowledge base"""
    print("\n" + "=" * 60)
    print("3. TEST QUERY KNOWLEDGE BASE")
    print("=" * 60)
    
    try:
        sys.path.insert(0, '/app' if os.getenv('RUNNING_IN_DOCKER') else '.')
        from src.knowledge import knowledge_base
        
        result = knowledge_base.get_databases()
        databases = result.get('databases', []) if isinstance(result, dict) else result
        if not databases:
            print("⚠️  Chưa có knowledge base để test")
            return
        
        # Use first database or specified
        if db_id:
            test_db = next((db for db in databases if (db.get('db_id') if isinstance(db, dict) else str(db)) == db_id), None)
            if not test_db:
                print(f"❌ Không tìm thấy KB với ID: {db_id}")
                return
        else:
            test_db = databases[0]
        
        # Ensure test_db is a dict
        if not isinstance(test_db, dict):
            print(f"⚠️  Format database không đúng: {type(test_db)}")
            return
        
        db_id = test_db.get('db_id')
        db_name = test_db.get('name')
        
        print(f"\n🔍 Testing query trong: {db_name} (ID: {db_id})")
        
        # Test query
        test_query_text = "test"
        print(f"Query: '{test_query_text}'")
        
        try:
            import asyncio
            result = asyncio.run(knowledge_base.aquery(test_query_text, db_id=db_id))
            
            if result:
                if isinstance(result, list):
                    print(f"✅ Query thành công! Tìm thấy {len(result)} kết quả")
                    if result:
                        print(f"\n  Kết quả đầu tiên:")
                        first = result[0]
                        if isinstance(first, dict):
                            content = first.get('content', first.get('page_content', ''))[:200]
                            print(f"    {content}...")
                elif isinstance(result, str):
                    print(f"✅ Query thành công!")
                    if len(result) > 200:
                        print(f"  Result: {result[:200]}...")
                    else:
                        print(f"  Result: {result}")
                else:
                    print(f"✅ Query thành công! Result type: {type(result)}")
            else:
                print("⚠️  Query trả về kết quả rỗng")
                print("   Có thể KB chưa có data hoặc query không match")
        except Exception as e:
            print(f"❌ Query thất bại: {e}")
            import traceback
            traceback.print_exc()
            
    except Exception as e:
        print(f"❌ Lỗi khi test query: {e}")
        import traceback
        traceback.print_exc()

def check_agent_tools():
    """Kiểm tra xem KB có trong agent tools không"""
    print("\n" + "=" * 60)
    print("4. KIỂM TRA AGENT TOOLS")
    print("=" * 60)
    
    try:
        sys.path.insert(0, '/app' if os.getenv('RUNNING_IN_DOCKER') else '.')
        from src.agents.common.tools import get_kb_based_tools
        
        tools = get_kb_based_tools()
        print(f"\n🔧 Knowledge Base Tools: {len(tools)}")
        
        if tools:
            print("\nDanh sách tools:")
            for tool in tools:
                tool_name = getattr(tool, 'name', 'unknown')
                tool_desc = getattr(tool, 'description', '')[:100]
                print(f"  - {tool_name}")
                print(f"    {tool_desc}...")
        else:
            print("  ⚠️  Chưa có KB tools nào")
            print("     (Có thể KB chưa có files hoặc chưa được index)")
            
    except Exception as e:
        print(f"❌ Lỗi khi kiểm tra tools: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("KIỂM TRA MILVUS KNOWLEDGE BASE")
    print("=" * 60)
    print()
    
    # 1. Check Milvus connection
    connected, collections = check_milvus_connection()
    
    if not connected:
        print("\n❌ Không thể kết nối Milvus. Vui lòng kiểm tra:")
        print("  1. Milvus service đang chạy: docker ps | grep milvus")
        print("  2. MILVUS_URI trong .env đúng không")
        print("  3. Network connectivity từ api-dev đến milvus")
        sys.exit(1)
    
    # 2. Check KB files
    check_kb_files()
    
    # 3. Test query
    test_query()
    
    # 4. Check agent tools
    check_agent_tools()
    
    print("\n" + "=" * 60)
    print("✅ HOÀN TẤT KIỂM TRA")
    print("=" * 60)
    print("\n💡 Lưu ý:")
    print("  - Nếu collections có entities > 0: Data đã được lưu")
    print("  - Nếu files có status='done': Files đã được index")
    print("  - Nếu query trả về kết quả: KB hoạt động tốt")
    print("  - Nếu có KB tools: Agent có thể sử dụng KB")
