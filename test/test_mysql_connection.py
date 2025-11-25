#!/usr/bin/env python3
"""
Script xác thực kết nối MySQL database
"""

import os

# Thêm thư mục gốc project vào Python path
# sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent))


def load_env_file(env_file=".env"):
    """Tải file .env"""
    env_vars = {}
    if os.path.exists(env_file):
        with open(env_file, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    env_vars[key] = value.strip("\"'")
    return env_vars


def test_mysql_connection():
    """Test kết nối MySQL"""
    print("=== Xác thực kết nối MySQL database ===\n")

    # Tải biến môi trường
    env_vars = load_env_file()

    # Kiểm tra các biến môi trường bắt buộc
    required_vars = ["MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE"]
    missing_vars = []

    for var in required_vars:
        if var not in env_vars:
            missing_vars.append(var)

    if missing_vars:
        print(f"❌ Thiếu các biến môi trường bắt buộc: {', '.join(missing_vars)}")
        print("\nVui lòng thiết lập các biến sau trong file .env:")
        for var in missing_vars:
            print(f"  {var}=your_value")
        return False

    # Hiển thị thông tin cấu hình (ẩn password)
    print("📋 Cấu hình database:")
    print(f"  Host: {env_vars.get('MYSQL_HOST', 'Not set')}")
    print(f"  User: {env_vars.get('MYSQL_USER', 'Not set')}")
    print(f"  Database: {env_vars.get('MYSQL_DATABASE', 'Not set')}")
    print(f"  Port: {env_vars.get('MYSQL_PORT', '3306')}")
    print(f"  Charset: {env_vars.get('MYSQL_CHARSET', 'utf8mb4')}")
    print()

    try:
        # Import MySQL connection manager
        from src.agents.common.toolkits.mysql.connection import MySQLConnectionManager

        # Tạo cấu hình kết nối
        mysql_config = {
            "host": env_vars["MYSQL_HOST"],
            "user": env_vars["MYSQL_USER"],
            "password": env_vars["MYSQL_PASSWORD"],
            "database": env_vars["MYSQL_DATABASE"],
            "port": int(env_vars.get("MYSQL_PORT", "3306")),
            "charset": env_vars.get("MYSQL_CHARSET", "utf8mb4"),
        }

        # Tạo connection manager
        print("🔄 Đang kết nối database...")
        conn_manager = MySQLConnectionManager(mysql_config)

        # Test kết nối
        with conn_manager.get_cursor() as cursor:
            # Test kết nối cơ bản
            cursor.execute("SELECT 1 as test")
            result = cursor.fetchone()
            if result and result["test"] == 1:
                print("✅ Kết nối database thành công!")

                # Lấy phiên bản database
                cursor.execute("SELECT VERSION() as version")
                version_info = cursor.fetchone()
                print(f"📊 Phiên bản MySQL: {version_info['version']}")

                # Lấy database hiện tại
                cursor.execute("SELECT DATABASE() as db_name")
                db_info = cursor.fetchone()
                print(f"🗄️  Database hiện tại: {db_info['db_name']}")

                # Lấy số lượng bảng
                cursor.execute("SHOW TABLES")
                tables = cursor.fetchall()
                print(f"📋 Số lượng bảng: {len(tables)}")

                if tables:
                    print("\n📝 Danh sách bảng database:")
                    for i, table in enumerate(tables[:10]):  # Chỉ hiển thị 10 bảng đầu
                        table_name = list(table.values())[0]
                        print(f"  {i + 1}. {table_name}")

                    if len(tables) > 10:
                        print(f"  ... Còn {len(tables) - 10} bảng chưa hiển thị")

                return True
            else:
                print("❌ Test kết nối database thất bại")
                return False

    except ImportError as e:
        print(f"❌ Lỗi import: {e}")
        print("Vui lòng đảm bảo đã cài đặt dependency pymysql")
        return False
    except Exception as e:
        print(f"❌ Kết nối thất bại: {e}")

        # Cung cấp gợi ý khắc phục sự cố
        print("\n💡 Gợi ý khắc phục sự cố:")
        print("1. Kiểm tra service database có đang chạy không")
        print("2. Xác thực địa chỉ host và port có đúng không")
        print("3. Xác nhận username và password có đúng không")
        print("4. Kiểm tra database có tồn tại không")
        print("5. Xác nhận kết nối mạng và cài đặt firewall")

        return False


def test_tools():
    """Test các MySQL tools có hoạt động bình thường không"""
    print("\n=== Test MySQL tools ===\n")

    try:
        from src.agents.common.toolkits.mysql.tools import mysql_list_tables, mysql_describe_table, mysql_query

        print("✅ Import MySQL tools thành công")

        # Test lấy tên bảng
        print("\n🔄 Test lấy tên bảng...")
        result = mysql_list_tables.invoke({})
        if "thất bại" not in result and "lỗi" not in result.lower():
            print("✅ Tool lấy tên bảng hoạt động bình thường")
        else:
            print(f"❌ Tool lấy tên bảng bất thường: {result}")
            return False

        # Nếu có bảng, test lấy cấu trúc bảng
        if "Các bảng trong database:" in result:
            print("\n🔄 Test lấy cấu trúc bảng...")
            # Trích xuất tên bảng đầu tiên
            lines = result.split("\n")
            for line in lines:
                if "- " in line and "(" in line:
                    table_name = line.split("- ")[1].split(" ")[0]
                    break
            else:
                table_name = None

            if table_name:
                structure_result = mysql_describe_table.invoke({"table_name": table_name})
                if "thất bại" not in structure_result and "lỗi" not in structure_result.lower():
                    print("✅ Tool lấy cấu trúc bảng hoạt động bình thường")
                else:
                    print(f"❌ Tool lấy cấu trúc bảng bất thường: {structure_result}")
                    return False

            # Test query đơn giản
            print("\n🔄 Test SQL query...")
            query_result = mysql_query.invoke({"sql": f"SELECT COUNT(*) as total FROM `{table_name}`"})
            if "thất bại" not in query_result and "lỗi" not in query_result.lower():
                print("✅ Tool SQL query hoạt động bình thường")
            else:
                print(f"❌ Tool SQL query bất thường: {query_result}")
                return False

        return True

    except Exception as e:
        print(f"❌ Test tools thất bại: {e}")
        return False


def main():
    """Hàm chính"""
    print("Script xác thực kết nối và tools MySQL database")
    print("=" * 50)

    # Test kết nối
    connection_ok = test_mysql_connection()

    if connection_ok:
        # Test tools
        tools_ok = test_tools()

        print("\n" + "=" * 50)
        if connection_ok and tools_ok:
            print("🎉 Tất cả test đều pass! MySQL toolkit có thể sử dụng bình thường")
        else:
            print("❌ Một số test thất bại, vui lòng kiểm tra cấu hình")
    else:
        print("\n" + "=" * 50)
        print("❌ Kết nối database thất bại, vui lòng kiểm tra cấu hình")


if __name__ == "__main__":
    main()
