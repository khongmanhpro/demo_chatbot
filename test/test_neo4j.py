from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable

# sudo ln -s /snap/core22/1586/usr/sbin/iptables /usr/sbin/iptables


def check_neo4j_status(uri="bolt://localhost:7687", username="neo4j", password="0123456789"):
    """
    Kiểm tra xem database Neo4j có thể kết nối và hoạt động bình thường không.

    Tham số:
        uri (str): URI của Neo4j, mặc định là "bolt://localhost:7687"
        username (str): Username database, mặc định là "neo4j"
        password (str): Password database, mặc định là "0123456789"

    Trả về:
        str: "OK" nghĩa là kết nối thành công, "UNAVAILABLE" nghĩa là service không khả dụng, "AUTH_FAILED" nghĩa là xác thực thất bại.
    """
    try:
        driver = GraphDatabase.driver(uri, auth=(username, password))
        with driver.session() as session:
            # Query đơn giản để test kết nối
            result = session.run("RETURN 1")
            if result.single()[0] == 1:
                return "OK"
    except ServiceUnavailable:
        return "UNAVAILABLE"
    except AuthError:
        return "AUTH_FAILED"
    finally:
        # Đảm bảo đóng driver
        driver.close()


# Hàm test
status = check_neo4j_status()
print(f"Neo4j status: {status}")
