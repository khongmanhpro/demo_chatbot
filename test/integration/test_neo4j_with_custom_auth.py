#!/usr/bin/env python3
"""
Test Neo4j với các thông tin xác thực khác nhau
"""
import sys
from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable

def test_connection(uri, username, password):
    """Test kết nối với thông tin cụ thể"""
    print(f"\n🔍 Testing: {uri}")
    print(f"   Username: {username}")
    print(f"   Password: {'*' * len(password) if password else '(empty)'}")
    
    try:
        driver = GraphDatabase.driver(uri, auth=(username, password))
        with driver.session() as session:
            result = session.run("RETURN 1 as test")
            if result.single()["test"] == 1:
                print("   ✅ Kết nối thành công!")
                
                # Lấy thông tin database
                node_count = session.run("MATCH (n) RETURN count(n) as count").single()["count"]
                rel_count = session.run("MATCH ()-[r]->() RETURN count(r) as count").single()["count"]
                print(f"   📊 Nodes: {node_count}, Relationships: {rel_count}")
                
                driver.close()
                return True
    except AuthError:
        print("   ❌ Xác thực thất bại")
        return False
    except ServiceUnavailable as e:
        print(f"   ❌ Service không khả dụng: {e}")
        return False
    except Exception as e:
        print(f"   ❌ Lỗi: {e}")
        return False

if __name__ == "__main__":
    uri = "bolt://31.97.222.53:7777"
    
    # Test với các username/password phổ biến
    test_cases = [
        ("neo4j", "neo4j"),
        ("neo4j", ""),
        ("admin", "admin"),
        ("neo4j", "password"),
    ]
    
    print("=" * 60)
    print("Kiểm tra kết nối Neo4j với các thông tin xác thực phổ biến")
    print("=" * 60)
    
    for username, password in test_cases:
        if test_connection(uri, username, password):
            print(f"\n✅ Tìm thấy thông tin xác thực hợp lệ!")
            print(f"   Username: {username}")
            print(f"   Password: {password}")
            sys.exit(0)
    
    print("\n❌ Không tìm thấy thông tin xác thực hợp lệ.")
    print("Vui lòng cung cấp username và password chính xác.")
