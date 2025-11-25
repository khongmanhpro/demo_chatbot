#!/usr/bin/env python3
"""
Script để kiểm tra data đã được lưu vào Neo4j chưa
Sử dụng: python scripts/check_neo4j_data.py
"""

import sys
import os
from pathlib import Path

# Thêm root directory vào path
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from src.knowledge.graph import GraphDatabase


def check_neo4j_data():
    """Kiểm tra data trong Neo4j"""
    print("=" * 60)
    print("🔍 KIỂM TRA DATA TRONG NEO4J")
    print("=" * 60)
    
    try:
        # Khởi tạo GraphDatabase (sẽ tự động kết nối)
        graph_db = GraphDatabase()
        
        if not graph_db.is_running():
            print("\n❌ Không thể kết nối đến Neo4j")
            print("   Kiểm tra:")
            print("   - Neo4j có đang chạy không: docker ps | grep neo4j")
            print("   - Connection string: bolt://localhost:7687")
            print("   - Username/Password trong .env")
            return False
        
        print("\n✅ Đã kết nối thành công đến Neo4j")
        
        # Lấy thông tin graph
        kgdb_name = "neo4j"
        graph_info = graph_db.get_graph_info(kgdb_name)
        
        if not graph_info:
            print("\n⚠️  Không thể lấy thông tin graph database")
            return False
        
        print("\n" + "=" * 60)
        print("📊 THỐNG KÊ DATA")
        print("=" * 60)
        print(f"📁 Database: {graph_info.get('graph_name', 'neo4j')}")
        print(f"📦 Số lượng Entities (Nodes): {graph_info.get('entity_count', 0)}")
        print(f"🔗 Số lượng Relationships: {graph_info.get('relationship_count', 0)}")
        print(f"📋 Số lượng Triples: {graph_info.get('triples_count', 0)}")
        print(f"🏷️  Labels: {', '.join(graph_info.get('labels', []))}")
        print(f"📊 Status: {graph_info.get('status', 'unknown')}")
        print(f"🤖 Embed Model: {graph_info.get('embed_model_name', 'N/A')}")
        print(f"⚠️  Nodes chưa có embedding: {graph_info.get('unindexed_node_count', 0)}")
        
        # Kiểm tra có data không
        entity_count = graph_info.get('entity_count', 0)
        relationship_count = graph_info.get('relationship_count', 0)
        
        if entity_count == 0 and relationship_count == 0:
            print("\n" + "=" * 60)
            print("⚠️  CHƯA CÓ DATA VỚI LABEL 'Entity' VÀ RELATIONSHIP 'RELATION'")
            print("=" * 60)
            print("\n💡 Lưu ý: Có thể có data với labels khác (LightRAG tạo)")
            print("   Script sẽ kiểm tra tất cả nodes ở phần tiếp theo...")
            # Không return False, tiếp tục kiểm tra tất cả nodes
        
        # Lấy sample nodes để xem
        print("\n" + "=" * 60)
        print("📋 SAMPLE DATA (10 nodes đầu tiên)")
        print("=" * 60)
        
        try:
            sample_data = graph_db.get_sample_nodes(kgdb_name, num=10)
            nodes = sample_data.get('nodes', [])
            edges = sample_data.get('edges', [])
            
            if nodes:
                print(f"\n📦 Nodes ({len(nodes)} nodes):")
                for i, node in enumerate(nodes[:10], 1):
                    node_name = node.get('name', 'N/A')
                    node_id = node.get('id', 'N/A')
                    print(f"   {i}. {node_name} (ID: {node_id[:20]}...)")
                
                if len(nodes) > 10:
                    print(f"   ... và {len(nodes) - 10} nodes khác")
            else:
                print("\n   (Không có nodes)")
            
            if edges:
                print(f"\n🔗 Relationships ({len(edges)} edges):")
                for i, edge in enumerate(edges[:10], 1):
                    edge_type = edge.get('type', 'N/A')
                    source_id = edge.get('source_id', 'N/A')
                    target_id = edge.get('target_id', 'N/A')
                    source_id_str = (source_id[:20] + "...") if isinstance(source_id, str) and len(source_id) > 20 else str(source_id)
                    target_id_str = (target_id[:20] + "...") if isinstance(target_id, str) and len(target_id) > 20 else str(target_id)
                    print(f"   {i}. {edge_type}: {source_id_str} → {target_id_str}")
                
                if len(edges) > 10:
                    print(f"   ... và {len(edges) - 10} relationships khác")
            else:
                print("\n   (Không có relationships)")
                
        except Exception as e:
            print(f"\n⚠️  Không thể lấy sample data: {e}")
        
        # Kiểm tra tất cả nodes (không chỉ Entity)
        print("\n" + "=" * 60)
        print("🔍 KIỂM TRA TẤT CẢ NODES (KHÔNG CHỈ ENTITY)")
        print("=" * 60)
        
        try:
            with graph_db.driver.session() as session:
                # Đếm tổng số nodes
                total_nodes_result = session.run("MATCH (n) RETURN count(n) AS count")
                total_nodes = total_nodes_result.single()["count"]
                
                # Đếm tổng số relationships
                total_rels_result = session.run("MATCH ()-[r]->() RETURN count(r) AS count")
                total_rels = total_rels_result.single()["count"]
                
                print(f"\n📊 Tổng số nodes: {total_nodes}")
                print(f"📊 Tổng số relationships: {total_rels}")
                
                if total_nodes > 0:
                    # Đếm nodes theo từng label
                    print("\n📋 Số lượng nodes theo label:")
                    label_count_result = session.run("""
                        MATCH (n)
                        RETURN labels(n) AS labels, count(n) AS count
                        ORDER BY count DESC
                    """)
                    for record in label_count_result:
                        labels = record["labels"]
                        count = record["count"]
                        label_str = ":".join(labels) if labels else "(no label)"
                        print(f"   - {label_str}: {count}")
                    
                    # Lấy sample nodes
                    print("\n📋 Sample nodes (5 nodes đầu tiên):")
                    sample_result = session.run("""
                        MATCH (n)
                        RETURN labels(n) AS labels, properties(n) AS props, elementId(n) AS id
                        LIMIT 5
                    """)
                    for i, record in enumerate(sample_result, 1):
                        labels = record["labels"]
                        props = record["props"]
                        node_id = record["id"]
                        label_str = ":".join(labels) if labels else "(no label)"
                        name = props.get("name") or props.get("id") or "N/A"
                        print(f"   {i}. [{label_str}] {name} (ID: {node_id[:30]}...)")
                else:
                    print("\n   (Không có nodes nào)")
                    
        except Exception as e:
            print(f"\n⚠️  Không thể kiểm tra nodes: {e}")
            import traceback
            traceback.print_exc()
        
        # Kiểm tra vector index
        print("\n" + "=" * 60)
        print("🔍 KIỂM TRA VECTOR INDEX")
        print("=" * 60)
        
        try:
            with graph_db.driver.session() as session:
                result = session.run("SHOW INDEXES")
                indexes = list(result)
                
                vector_indexes = [idx for idx in indexes if 'vector' in idx.get('type', '').lower() or 'entityEmbeddings' in idx.get('name', '')]
                
                if vector_indexes:
                    print("\n✅ Tìm thấy vector index:")
                    for idx in vector_indexes:
                        print(f"   - {idx.get('name', 'N/A')}: {idx.get('type', 'N/A')}")
                else:
                    print("\n⚠️  Chưa có vector index")
                    print("   Vector index sẽ được tạo tự động khi thêm entities")
        except Exception as e:
            print(f"\n⚠️  Không thể kiểm tra indexes: {e}")
        
        print("\n" + "=" * 60)
        print("✅ KIỂM TRA HOÀN TẤT")
        print("=" * 60)
        
        # Đóng kết nối
        graph_db.close()
        
        return True
        
    except Exception as e:
        print(f"\n❌ Lỗi khi kiểm tra Neo4j: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = check_neo4j_data()
    sys.exit(0 if success else 1)

