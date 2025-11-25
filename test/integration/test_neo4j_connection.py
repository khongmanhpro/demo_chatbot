#!/usr/bin/env python3
"""
Script kiểm tra kết nối Neo4j từ file .env
"""
import os
from dotenv import load_dotenv
from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable

# Load environment variables
load_dotenv(".env", override=True)

def test_neo4j_connection():
    """Test kết nối Neo4j"""
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    username = os.getenv("NEO4J_USERNAME", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "0123456789")
    
    print("=" * 60)
    print("Kiểm tra kết nối Neo4j")
    print("=" * 60)
    print(f"URI: {uri}")
    print(f"Username: {username}")
    print(f"Password: {'*' * len(password) if password else '(empty)'}")
    print("-" * 60)
    
    driver = None
    try:
        print("Đang kết nối...")
        driver = GraphDatabase.driver(uri, auth=(username, password))
        
        # Test connection với query đơn giản
        with driver.session() as session:
            result = session.run("RETURN 1 as test")
            record = result.single()
            if record and record["test"] == 1:
                print("✅ Kết nối thành công!")
                
                # Lấy thông tin version
                try:
                    version_result = session.run("CALL dbms.components() YIELD name, versions RETURN name, versions[0] as version")
                    print("\nNeo4j Components:")
                    for record in version_result:
                        print(f"  - {record['name']}: {record['version']}")
                except:
                    pass
                
                # Đếm số nodes và relationships
                try:
                    node_count = session.run("MATCH (n) RETURN count(n) as count").single()["count"]
                    rel_count = session.run("MATCH ()-[r]->() RETURN count(r) as count").single()["count"]
                    print(f"\nDatabase Info:")
                    print(f"  - Nodes: {node_count}")
                    print(f"  - Relationships: {rel_count}")
                except Exception as e:
                    print(f"\n⚠️  Không thể lấy thông tin database: {e}")
                
                return True
                
    except ServiceUnavailable as e:
        print(f"❌ Service không khả dụng: {e}")
        print("\nCó thể do:")
        print("  - Neo4j server chưa khởi động")
        print("  - Địa chỉ IP/Port không đúng")
        print("  - Firewall chặn kết nối")
        return False
        
    except AuthError as e:
        print(f"❌ Xác thực thất bại: {e}")
        print("\nVui lòng kiểm tra:")
        print("  - Username và Password trong file .env")
        return False
        
    except Exception as e:
        print(f"❌ Lỗi kết nối: {e}")
        print(f"   Loại lỗi: {type(e).__name__}")
        return False
        
    finally:
        if driver:
            driver.close()
            print("\nĐã đóng kết nối.")

if __name__ == "__main__":
    test_neo4j_connection()
