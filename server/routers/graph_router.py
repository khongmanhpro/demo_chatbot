import traceback

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from src.storage.db.models import User
from server.utils.auth_middleware import get_admin_user
from src import graph_base, knowledge_base
from src.utils.logging_config import logger

graph = APIRouter(prefix="/graph", tags=["graph"])


# =============================================================================
# === Nhóm truy vấn subgraph ===
# =============================================================================


@graph.get("/lightrag/subgraph")
async def get_lightrag_subgraph(
    db_id: str = Query(..., description="Database ID"),
    node_label: str = Query(..., description="Node label hoặc tên entity"),
    max_depth: int = Query(2, description="Độ sâu tối đa", ge=1, le=5),
    max_nodes: int = Query(100, description="Số node tối đa", ge=1, le=1000),
    current_user: User = Depends(get_admin_user),
):
    """
    Lấy knowledge graph subgraph sử dụng phương thức gốc của LightRAG

    Args:
        db_id: ID instance database LightRAG
        node_label: Node label, dùng để tìm node bắt đầu, sử dụng "*" để lấy toàn bộ graph
        max_depth: Độ sâu tối đa của subgraph
        max_nodes: Số lượng node tối đa trả về

    Returns:
        Dữ liệu knowledge graph chứa nodes và edges
    """
    try:
        logger.info(
            f"Lấy dữ liệu subgraph - db_id: {db_id}, node_label: {node_label}, max_depth: {max_depth}, max_nodes: {max_nodes}"
        )

        # Kiểm tra xem có phải database LightRAG không
        if not knowledge_base.is_lightrag_database(db_id):
            raise HTTPException(
                status_code=400, detail=f"Database {db_id} không phải loại LightRAG, chức năng graph chỉ hỗ trợ knowledge base LightRAG"
            )

        # Lấy instance LightRAG
        rag_instance = await knowledge_base._get_lightrag_instance(db_id)
        if not rag_instance:
            raise HTTPException(status_code=404, detail=f"LightRAG database {db_id} không tồn tại hoặc không thể truy cập")

        # Sử dụng phương thức get_knowledge_graph gốc của LightRAG
        knowledge_graph = await rag_instance.get_knowledge_graph(
            node_label=node_label, max_depth=max_depth, max_nodes=max_nodes
        )

        # Chuyển đổi định dạng KnowledgeGraph của LightRAG sang định dạng frontend cần
        nodes = []
        for node in knowledge_graph.nodes:
            nodes.append(
                {
                    "id": node.id,
                    "labels": node.labels,
                    "entity_type": node.properties.get("entity_type", "unknown"),
                    "properties": node.properties,
                }
            )

        edges = []
        for edge in knowledge_graph.edges:
            edges.append(
                {
                    "id": edge.id,
                    "source": edge.source,
                    "target": edge.target,
                    "type": edge.type,
                    "properties": edge.properties,
                }
            )

        result = {
            "success": True,
            "data": {
                "nodes": nodes,
                "edges": edges,
                "is_truncated": knowledge_graph.is_truncated,
                "total_nodes": len(nodes),
                "total_edges": len(edges),
            },
        }

        logger.info(f"Lấy subgraph thành công - Số node: {len(nodes)}, Số edge: {len(edges)}")
        return result

    except HTTPException:
        # Ném lại HTTP exception
        raise
    except Exception as e:
        logger.error(f"Lấy dữ liệu subgraph thất bại: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lấy dữ liệu subgraph thất bại: {str(e)}")


@graph.get("/lightrag/databases")
async def get_lightrag_databases(current_user: User = Depends(get_admin_user)):
    """
    Lấy tất cả các database LightRAG có sẵn

    Returns:
        Danh sách database LightRAG có sẵn
    """
    try:
        lightrag_databases = knowledge_base.get_lightrag_databases()
        return {"success": True, "data": {"databases": lightrag_databases}}

    except Exception as e:
        logger.error(f"Lấy danh sách database LightRAG thất bại: {e}")
        raise HTTPException(status_code=500, detail=f"Lấy danh sách database LightRAG thất bại: {str(e)}")


# =============================================================================
# === Nhóm quản lý node ===
# =============================================================================


@graph.get("/lightrag/labels")
async def get_lightrag_labels(
    db_id: str = Query(..., description="Database ID"), current_user: User = Depends(get_admin_user)
):
    """
    Lấy tất cả các label trong knowledge graph

    Args:
        db_id: ID instance database LightRAG

    Returns:
        Danh sách tất cả các label có sẵn trong graph
    """
    try:
        logger.info(f"Lấy graph labels - db_id: {db_id}")

        # Kiểm tra xem có phải database LightRAG không
        if not knowledge_base.is_lightrag_database(db_id):
            raise HTTPException(
                status_code=400, detail=f"Database {db_id} không phải loại LightRAG, chức năng graph chỉ hỗ trợ knowledge base LightRAG"
            )

        # Lấy instance LightRAG
        rag_instance = await knowledge_base._get_lightrag_instance(db_id)
        if not rag_instance:
            raise HTTPException(status_code=404, detail=f"LightRAG database {db_id} không tồn tại hoặc không thể truy cập")

        # Sử dụng phương thức gốc của LightRAG để lấy tất cả labels
        labels = await rag_instance.get_graph_labels()

        return {"success": True, "data": {"labels": labels}}

    except HTTPException:
        # Ném lại HTTP exception
        raise
    except Exception as e:
        logger.error(f"Lấy graph labels thất bại: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lấy graph labels thất bại: {str(e)}")


@graph.get("/neo4j/nodes")
async def get_neo4j_nodes(
    kgdb_name: str = Query(..., description="Tên database knowledge graph"),
    num: int = Query(100, description="Số lượng node", ge=1, le=1000),
    current_user: User = Depends(get_admin_user),
):
    """
    Lấy dữ liệu mẫu graph nodes
    """
    try:
        logger.debug(f"Get graph nodes in {kgdb_name} with {num} nodes")

        if not graph_base.is_running():
            raise HTTPException(status_code=400, detail="Graph database chưa khởi động")

        result = graph_base.get_sample_nodes(kgdb_name, num)

        return {"success": True, "result": result, "message": "success"}

    except Exception as e:
        logger.error(f"Lấy dữ liệu graph nodes thất bại: {e}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lấy dữ liệu graph nodes thất bại: {str(e)}")


@graph.get("/neo4j/node")
async def get_neo4j_node(
    entity_name: str = Query(..., description="Tên entity"), current_user: User = Depends(get_admin_user)
):
    """
    Truy vấn graph node theo tên entity
    """
    try:
        if not graph_base.is_running():
            raise HTTPException(status_code=400, detail="Graph database chưa khởi động")

        result = graph_base.query_node(keyword=entity_name)

        return {"success": True, "result": result, "message": "success"}

    except Exception as e:
        logger.error(f"Truy vấn graph node thất bại: {e}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Truy vấn graph node thất bại: {str(e)}")


# =============================================================================
# === Nhóm quản lý edge ===
# =============================================================================

# Có thể thêm các chức năng quản lý edge ở đây

# =============================================================================
# === Nhóm phân tích graph ===
# =============================================================================


@graph.get("/lightrag/stats")
async def get_lightrag_stats(
    db_id: str = Query(..., description="Database ID"), current_user: User = Depends(get_admin_user)
):
    """
    Lấy thông tin thống kê knowledge graph
    """
    try:
        logger.info(f"Lấy thông tin thống kê graph - db_id: {db_id}")

        # Kiểm tra xem có phải database LightRAG không
        if not knowledge_base.is_lightrag_database(db_id):
            raise HTTPException(
                status_code=400, detail=f"Database {db_id} không phải loại LightRAG, chức năng graph chỉ hỗ trợ knowledge base LightRAG"
            )

        # Lấy instance LightRAG
        rag_instance = await knowledge_base._get_lightrag_instance(db_id)
        if not rag_instance:
            raise HTTPException(status_code=404, detail=f"LightRAG database {db_id} không tồn tại hoặc không thể truy cập")

        # Thống kê số lượng nodes và edges bằng cách lấy toàn bộ graph
        knowledge_graph = await rag_instance.get_knowledge_graph(
            node_label="*",
            max_depth=1,
            max_nodes=10000,  # Đặt giá trị lớn để lấy thống kê đầy đủ
        )

        # Thống kê phân bố loại entity
        entity_types = {}
        for node in knowledge_graph.nodes:
            entity_type = node.properties.get("entity_type", "unknown")
            entity_types[entity_type] = entity_types.get(entity_type, 0) + 1

        entity_types_list = [
            {"type": k, "count": v} for k, v in sorted(entity_types.items(), key=lambda x: x[1], reverse=True)
        ]

        return {
            "success": True,
            "data": {
                "total_nodes": len(knowledge_graph.nodes),
                "total_edges": len(knowledge_graph.edges),
                "entity_types": entity_types_list,
                "is_truncated": knowledge_graph.is_truncated,
            },
        }

    except HTTPException:
        # Ném lại HTTP exception
        raise
    except Exception as e:
        logger.error(f"Lấy thông tin thống kê graph thất bại: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Lấy thông tin thống kê graph thất bại: {str(e)}")


@graph.get("/neo4j/info")
async def get_neo4j_info(current_user: User = Depends(get_admin_user)):
    """Lấy thông tin Neo4j graph database"""
    try:
        graph_info = graph_base.get_graph_info()
        if graph_info is None:
            raise HTTPException(status_code=400, detail="Lỗi khi lấy graph database")
        return {"success": True, "data": graph_info}
    except Exception as e:
        logger.error(f"Lấy thông tin graph database thất bại: {e}")
        raise HTTPException(status_code=500, detail=f"Lấy thông tin graph database thất bại: {str(e)}")


@graph.post("/neo4j/index-entities")
async def index_neo4j_entities(data: dict = Body(default={}), current_user: User = Depends(get_admin_user)):
    """Thêm embedding vector index cho Neo4j graph nodes"""
    try:
        if not graph_base.is_running():
            raise HTTPException(status_code=400, detail="Graph database chưa khởi động")

        # Lấy tham số hoặc sử dụng giá trị mặc định
        kgdb_name = data.get("kgdb_name", "neo4j")

        # Gọi phương thức add_embedding_to_nodes của GraphDatabase
        count = graph_base.add_embedding_to_nodes(kgdb_name=kgdb_name)

        return {
            "success": True,
            "status": "success",
            "message": f"Đã thêm embedding vector thành công cho {count} nodes",
            "indexed_count": count,
        }
    except Exception as e:
        logger.error(f"Index nodes thất bại: {e}")
        raise HTTPException(status_code=500, detail=f"Index nodes thất bại: {str(e)}")


@graph.post("/neo4j/add-entities")
async def add_neo4j_entities(
    file_path: str = Body(...), kgdb_name: str | None = Body(None), current_user: User = Depends(get_admin_user)
):
    """Thêm graph entities vào Neo4j thông qua file JSONL"""
    try:
        if not file_path.endswith(".jsonl"):
            return {"success": False, "message": "Định dạng file sai, vui lòng upload file jsonl", "status": "failed"}

        await graph_base.jsonl_file_add_entity(file_path, kgdb_name)
        return {"success": True, "message": "Thêm entities thành công", "status": "success"}
    except Exception as e:
        logger.error(f"Thêm entities thất bại: {e}, {traceback.format_exc()}")
        return {"success": False, "message": f"Thêm entities thất bại: {e}", "status": "failed"}
