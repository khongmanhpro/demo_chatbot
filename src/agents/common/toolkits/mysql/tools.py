from typing import Annotated, Any

from langchain.tools import tool
from pydantic import BaseModel, Field

from src.agents.common.tools import sanitize_tool_name
from src.utils import logger

from .connection import (
    MySQLConnectionManager,
    QueryTimeoutError,
    execute_query_with_timeout,
    limit_result_size,
)
from .exceptions import MySQLConnectionError
from .security import MySQLSecurityChecker

# Instance connection manager toàn cục
_connection_manager: MySQLConnectionManager | None = None


def get_connection_manager() -> MySQLConnectionManager:
    """Lấy connection manager toàn cục"""
    global _connection_manager
    if _connection_manager is None:
        import os

        # Đọc cấu hình MySQL từ biến môi trường
        mysql_config = {
            "host": os.getenv("MYSQL_HOST"),
            "user": os.getenv("MYSQL_USER"),
            "password": os.getenv("MYSQL_PASSWORD"),
            "database": os.getenv("MYSQL_DATABASE"),
            "port": int(os.getenv("MYSQL_PORT") or "3306"),
            "charset": "utf8mb4",
            "description": os.getenv("MYSQL_DATABASE_DESCRIPTION") or "MySQL database mặc định",
        }
        # Xác thực tính đầy đủ của cấu hình
        required_keys = ["host", "user", "password", "database"]
        for key in required_keys:
            if not mysql_config[key]:
                raise MySQLConnectionError(f"MySQL configuration missing required key: {key}")

        _connection_manager = MySQLConnectionManager(mysql_config)
    return _connection_manager


class TableListModel(BaseModel):
    """Model tham số để lấy danh sách tên bảng"""

    pass


@tool(name_or_callable="mysql_list_tables", args_schema=TableListModel)
def mysql_list_tables() -> str:
    """Lấy tất cả tên bảng trong database

    Tool này dùng để liệt kê tất cả tên bảng trong database hiện tại, giúp bạn hiểu cấu trúc database.
    """
    try:
        conn_manager = get_connection_manager()

        with conn_manager.get_cursor() as cursor:
            # Lấy tên bảng
            cursor.execute("SHOW TABLES")
            logger.debug("Executed `SHOW TABLES` query")
            tables = cursor.fetchall()

            if not tables:
                return "Không tìm thấy bảng nào trong database"

            # Trích xuất tên bảng
            table_names = []
            for table in tables:
                table_name = list(table.values())[0]
                table_names.append(table_name)

            # Lấy thông tin số hàng của mỗi bảng
            # table_info = []
            # for table_name in table_names:
            #     try:
            #         cursor.execute(f"SELECT COUNT(*) as count FROM `{table_name}`")
            #         logger.debug(f"Executed `SELECT COUNT(*) FROM {table_name}` query")
            #         count_result = cursor.fetchone()
            #         row_count = count_result["count"]
            #         table_info.append(f"- {table_name} (khoảng {row_count} hàng)")
            #     except Exception:
            #         table_info.append(f"- {table_name} (không thể lấy số hàng)")

            all_table_names = "\n".join(table_names)
            result = f"Các bảng trong database:\n{all_table_names}"
            if db_note := conn_manager.config.get("description"):
                result = f"Mô tả database: {db_note}\n\n" + result
            logger.info(f"Retrieved {len(table_names)} tables from database")
            return result

    except Exception as e:
        error_msg = f"Lấy tên bảng thất bại: {str(e)}"
        logger.error(error_msg)
        return error_msg


class TableDescribeModel(BaseModel):
    """Model tham số để lấy cấu trúc bảng"""

    table_name: str = Field(description="Tên bảng cần truy vấn", example="users")


@tool(name_or_callable="mysql_describe_table", args_schema=TableDescribeModel)
def mysql_describe_table(table_name: Annotated[str, "Tên bảng cần truy vấn cấu trúc"]) -> str:
    """Lấy thông tin cấu trúc chi tiết của bảng được chỉ định

    Tool này dùng để xem thông tin field, kiểu dữ liệu, có cho phép NULL không, giá trị mặc định, loại key, v.v.
    Giúp bạn hiểu cấu trúc bảng để viết SQL query đúng.
    """
    try:
        # Xác thực tính an toàn của tên bảng
        if not MySQLSecurityChecker.validate_table_name(table_name):
            return "Tên bảng chứa ký tự không hợp lệ, vui lòng kiểm tra tên bảng"

        conn_manager = get_connection_manager()

        with conn_manager.get_cursor() as cursor:
            # Lấy cấu trúc bảng
            cursor.execute(f"DESCRIBE `{table_name}`")
            columns = cursor.fetchall()

            if not columns:
                return f"Bảng {table_name} không tồn tại hoặc không có field"

            # Lấy thông tin comment của field
            column_comments: dict[str, str] = {}
            try:
                cursor.execute(
                    """
                    SELECT COLUMN_NAME, COLUMN_COMMENT
                    FROM information_schema.COLUMNS
                    WHERE TABLE_NAME = %s AND TABLE_SCHEMA = %s
                    """,
                    (table_name, conn_manager.database_name),
                )
                comment_rows = cursor.fetchall()
                for row in comment_rows:
                    column_name = row.get("COLUMN_NAME")
                    if column_name:
                        column_comments[column_name] = row.get("COLUMN_COMMENT") or ""
            except Exception as e:
                logger.warning(f"Failed to fetch column comments for table {table_name}: {e}")

            # Định dạng output
            result = f"Cấu trúc bảng `{table_name}`:\n\n"
            result += "Tên field\t\tKiểu\t\tNULL\tKey\tGiá trị mặc định\t\tThêm\t\tGhi chú\n"
            result += "-" * 80 + "\n"

            for col in columns:
                field = col["Field"] or ""
                type_str = col["Type"] or ""
                null_str = col["Null"] or ""
                key_str = col["Key"] or ""
                default_str = col.get("Default") or ""
                extra_str = col.get("Extra") or ""
                comment_str = column_comments.get(field, "")

                # Định dạng output
                result += (
                    f"{field:<16}\t{type_str:<16}\t{null_str:<8}\t{key_str:<4}\t"
                    f"{default_str:<16}\t{extra_str:<16}\t{comment_str}\n"
                )

            # Lấy thông tin index
            try:
                cursor.execute(f"SHOW INDEX FROM `{table_name}`")
                indexes = cursor.fetchall()

                if indexes:
                    result += "\nThông tin index:\n"
                    index_dict = {}
                    for idx in indexes:
                        key_name = idx["Key_name"]
                        if key_name not in index_dict:
                            index_dict[key_name] = []
                        index_dict[key_name].append(idx["Column_name"])

                    for key_name, columns in index_dict.items():
                        result += f"- {key_name}: {', '.join(columns)}\n"
            except Exception as e:
                logger.warning(f"Failed to get index info for table {table_name}: {e}")

            logger.info(f"Retrieved structure for table {table_name}")
            return result

    except Exception as e:
        error_msg = f"Lấy cấu trúc bảng {table_name} thất bại: {str(e)}"
        logger.error(error_msg)
        return error_msg


class QueryModel(BaseModel):
    """Model tham số để thực thi SQL query"""

    sql: str = Field(description="Câu lệnh SQL query cần thực thi (chỉ được là SELECT)", example="SELECT * FROM users WHERE id = 1")
    timeout: int | None = Field(default=60, description="Thời gian timeout query (giây), mặc định 60 giây, tối đa 600 giây", ge=1, le=600)


@tool(name_or_callable="mysql_query", args_schema=QueryModel)
def mysql_query(
    sql: Annotated[str, "Câu lệnh SQL query cần thực thi (chỉ được là SELECT)"],
    timeout: Annotated[int | None, "Thời gian timeout query (giây), mặc định 60 giây, tối đa 600 giây"] = 60,
) -> str:
    """Thực thi câu lệnh SQL query chỉ đọc

    Tool này dùng để thực thi SQL query và trả về kết quả. Hỗ trợ SELECT query phức tạp, bao gồm JOIN, GROUP BY, v.v.
    Lưu ý: Chỉ có thể thực thi thao tác query, không thể sửa đổi dữ liệu.

    Tham số:
    - sql: Câu lệnh SQL query
    - timeout: Thời gian timeout query (để tránh query chạy quá lâu)
    """
    try:
        # Xác thực tính an toàn của SQL
        if not MySQLSecurityChecker.validate_sql(sql):
            return "Câu lệnh SQL chứa thao tác không an toàn hoặc có thể bị tấn công injection, vui lòng kiểm tra câu lệnh SQL"

        if not MySQLSecurityChecker.validate_timeout(timeout):
            return "Tham số timeout phải nằm trong khoảng 1-600"

        conn_manager = get_connection_manager()
        connection = conn_manager.get_connection()

        effective_timeout = timeout or 60
        try:
            result = execute_query_with_timeout(connection, sql, timeout=effective_timeout)
        except QueryTimeoutError as timeout_error:
            logger.error(f"MySQL query timed out after {effective_timeout} seconds: {timeout_error}")
            raise
        except Exception:
            conn_manager.invalidate_connection()
            raise

        if not result:
            return "Query thực thi thành công, nhưng không trả về kết quả nào"

        # Giới hạn kích thước kết quả
        limited_result = limit_result_size(result, max_chars=10000)

        # Kiểm tra kết quả có bị cắt không
        if len(limited_result) < len(result):
            warning = f"\n\n⚠️ Cảnh báo: Kết quả query quá lớn, chỉ hiển thị {len(limited_result)} hàng đầu (tổng cộng {len(result)} hàng).\n"
            warning += "Gợi ý sử dụng điều kiện query chính xác hơn hoặc dùng mệnh đề LIMIT để giảm lượng dữ liệu trả về."
        else:
            warning = ""

        # Định dạng output
        if limited_result:
            # Lấy tên cột
            columns = list(limited_result[0].keys())

            # Tính độ rộng tối đa của mỗi cột
            col_widths = {}
            for col in columns:
                col_widths[col] = max(len(str(col)), max(len(str(row.get(col, ""))) for row in limited_result))
                col_widths[col] = min(col_widths[col], 50)  # Giới hạn độ rộng tối đa

            # Xây dựng header
            header = "| " + " | ".join(f"{col:<{col_widths[col]}}" for col in columns) + " |"
            separator = "|" + "|".join("-" * (col_widths[col] + 2) for col in columns) + "|"

            # Xây dựng các hàng dữ liệu
            rows = []
            for row in limited_result:
                row_str = "| " + " | ".join(f"{str(row.get(col, '')):<{col_widths[col]}}" for col in columns) + " |"
                rows.append(row_str)

            result_str = f"Kết quả query (tổng cộng {len(limited_result)} hàng):\n\n"
            result_str += header + "\n" + separator + "\n"
            result_str += "\n".join(rows[:50])  # Hiển thị tối đa 50 hàng

            if len(rows) > 50:
                result_str += f"\n\n... Còn {len(rows) - 50} hàng chưa hiển thị ..."

            result_str += warning

            logger.info(f"Query executed successfully, returned {len(limited_result)} rows")
            return result_str

        return "Query thực thi thành công, nhưng dữ liệu trả về rỗng"

    except Exception as e:
        error_msg = f"Thực thi SQL query thất bại: {str(e)}\n\n{sql}"

        # Cung cấp thông tin lỗi hữu ích hơn
        if "timeout" in str(e).lower():
            error_msg += "\n\n💡 Gợi ý: Query đã timeout, vui lòng thử các cách sau:\n"
            error_msg += "1. Giảm lượng dữ liệu query (sử dụng điều kiện WHERE để lọc)\n"
            error_msg += "2. Sử dụng mệnh đề LIMIT để giới hạn số hàng trả về\n"
            error_msg += "3. Tăng giá trị tham số timeout (tối đa 600 giây)"
        elif "table" in str(e).lower() and "doesn't exist" in str(e).lower():
            error_msg += "\n\n💡 Gợi ý: Bảng không tồn tại, vui lòng sử dụng mysql_list_tables để xem các tên bảng có sẵn"
        elif "column" in str(e).lower() and "doesn't exist" in str(e).lower():
            error_msg += "\n\n💡 Gợi ý: Cột không tồn tại, vui lòng sử dụng mysql_describe_table để xem cấu trúc bảng"
        elif "not enough arguments for format string" in str(e).lower():
            error_msg += (
                "\n\n💡 Gợi ý: Dấu phần trăm (%) trong SQL được sử dụng làm placeholder tham số."
                " Nếu cần khớp văn bản chứa dấu phần trăm, hãy viết dấu phần trăm thành hai dấu phần trăm (%%) hoặc sử dụng parameterized query."
            )

        logger.error(error_msg)
        return error_msg


def get_mysql_tools() -> list[Any]:
    """Lấy danh sách MySQL tools"""
    return [mysql_list_tables, mysql_describe_table, mysql_query]
