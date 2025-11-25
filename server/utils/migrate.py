"""
Hệ thống migration database
"""

import os
import shutil
import sqlite3
from pathlib import Path

from src.utils import logger
from src.utils.datetime_utils import shanghai_now


class DatabaseMigrator:
    """Database migrator"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.backup_dir = os.path.join(os.path.dirname(db_path), "backups")
        self.migration_version_key = "migration_version"

    def ensure_backup_dir(self):
        """Đảm bảo thư mục backup tồn tại"""
        Path(self.backup_dir).mkdir(parents=True, exist_ok=True)

    def backup_database(self) -> str:
        """Backup file database"""
        if not os.path.exists(self.db_path):
            logger.info("File database không tồn tại, không cần backup")
            return ""

        self.ensure_backup_dir()
        timestamp = shanghai_now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"server_backup_{timestamp}.db"
        backup_path = os.path.join(self.backup_dir, backup_filename)

        try:
            shutil.copy2(self.db_path, backup_path)
            logger.info(f"Database đã được backup đến: {backup_path}")
            return backup_path
        except Exception as e:
            logger.error(f"Backup database thất bại: {e}")
            raise

    def get_current_version(self) -> int:
        """Lấy phiên bản database hiện tại"""
        if not os.path.exists(self.db_path):
            return 0

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Kiểm tra bảng version có tồn tại không
            cursor.execute("""
                                   SELECT name FROM sqlite_master
                                   WHERE type='table' AND name='migration_versions'            """)

            if not cursor.fetchone():
                # Bảng version không tồn tại, kiểm tra xem có phải database cũ không
                cursor.execute("""
                    SELECT name FROM sqlite_master
                    WHERE type='table' AND name='users'
                """)
                if cursor.fetchone():
                    # Bảng users tồn tại nhưng bảng version không tồn tại, nghĩa là phiên bản cũ
                    return 0
                else:
                    # Database hoàn toàn mới
                    return 0

            # Lấy phiên bản hiện tại
            cursor.execute("SELECT version FROM migration_versions ORDER BY version DESC LIMIT 1")
            result = cursor.fetchone()
            return result[0] if result else 0

        except Exception as e:
            logger.error(f"Lấy phiên bản database thất bại: {e}")
            return 0
        finally:
            if "conn" in locals():
                conn.close()

    def set_version(self, version: int):
        """Thiết lập phiên bản database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Tạo bảng version
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS migration_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version INTEGER NOT NULL,
                    applied_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    description TEXT
                )
            """)

            # Chèn bản ghi version
            cursor.execute(
                """
                INSERT INTO migration_versions (version, description)
                VALUES (?, ?)
            """,
                (version, f"Migration to version {version}"),
            )

            conn.commit()
            logger.info(f"Phiên bản database đã được thiết lập: {version}")

        except Exception as e:
            logger.error(f"Thiết lập phiên bản database thất bại: {e}")
            raise
        finally:
            if "conn" in locals():
                conn.close()

    def execute_migration(self, version: int, description: str, sql_commands: list[str]):
        """Thực thi migration"""
        logger.info(f"Thực thi migration v{version}: {description}")

        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Thực thi các lệnh SQL migration
            for sql in sql_commands:
                if sql.strip():  # Bỏ qua lệnh rỗng
                    logger.info(f"Thực thi SQL: {sql}")
                    cursor.execute(sql)

            conn.commit()
            logger.info(f"Migration v{version} thực thi thành công")

        except Exception as e:
            logger.error(f"Migration v{version} thực thi thất bại: {e}")
            raise
        finally:
            if "conn" in locals():
                conn.close()

    def check_column_exists(self, table_name: str, column_name: str) -> bool:
        """Kiểm tra column có tồn tại không"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = [column[1] for column in cursor.fetchall()]
            return column_name in columns

        except Exception:
            return False
        finally:
            if "conn" in locals():
                conn.close()

    def run_migrations(self):
        """Chạy tất cả các migration đang chờ thực thi"""
        current_version = self.get_current_version()
        latest_version = self.get_latest_migration_version()

        # Nếu database đã tồn tại nhưng không có bảng version, tạo bảng version và thiết lập phiên bản mới nhất
        if current_version == 0 and latest_version > 0 and os.path.exists(self.db_path):
            # Kiểm tra bảng users đã có các field mới chưa, nếu có thì nghĩa là được tạo bằng SQLAlchemy
            required_columns = [
                "login_failed_count",
                "last_failed_login",
                "login_locked_until",
                "is_deleted",
                "deleted_at",
            ]
            if all(self.check_column_exists("users", column) for column in required_columns):
                # Field đã tồn tại, thiết lập trực tiếp phiên bản mới nhất
                logger.info(f"Phát hiện database hiện có đã chứa các field mới nhất, thiết lập phiên bản v{latest_version}")
                self.set_version(latest_version)
                return

        if current_version >= latest_version:
            logger.info(f"Database đã là phiên bản mới nhất v{current_version}")
            return

        logger.info(f"Bắt đầu migration database: v{current_version} -> v{latest_version}")

        # Backup database
        backup_path = self.backup_database()

        try:
            # Thực thi migration
            migrations = self.get_migrations()
            has_executed_migrations = False

            for version, description, sql_commands in migrations:
                if version > current_version:
                    if sql_commands:  # Chỉ thực thi migration khi có lệnh SQL
                        self.execute_migration(version, description, sql_commands)
                        has_executed_migrations = True
                    else:
                        logger.info(f"Migration v{version}: {description} - Không cần thực thi, field đã tồn tại")

                    # Dù có lệnh SQL hay không, đều thiết lập phiên bản
                    self.set_version(version)

            if has_executed_migrations:
                logger.info("Migration database hoàn tất")
            else:
                logger.info("Cấu trúc database đã là mới nhất, chỉ cập nhật bản ghi phiên bản")

        except Exception as e:
            logger.error(f"Migration database thất bại: {e}")
            if backup_path and os.path.exists(backup_path):
                logger.info(f"Thử khôi phục từ backup: {backup_path}")
                try:
                    shutil.copy2(backup_path, self.db_path)
                    logger.info("Database đã được khôi phục từ backup")
                except Exception as restore_error:
                    logger.error(f"Khôi phục database thất bại: {restore_error}")
            raise

    def get_latest_migration_version(self) -> int:
        """Lấy số phiên bản migration mới nhất"""
        migrations = self.get_migrations()
        return max((version for version, _, _ in migrations), default=0)

    def get_migrations(self) -> list[tuple[int, str, list[str]]]:
        """Lấy tất cả định nghĩa migration
        Định dạng trả về: [(version, description, [sql_commands])]
        """
        migrations = []

        # Migration v1: Thêm field giới hạn đăng nhập thất bại cho bảng users
        # Sử dụng kiểm tra điều kiện để tránh thêm field trùng lặp
        v1_commands = []

        # Kiểm tra và thêm field login_failed_count
        if not self.check_column_exists("users", "login_failed_count"):
            v1_commands.append("ALTER TABLE users ADD COLUMN login_failed_count INTEGER NOT NULL DEFAULT 0")

        # Kiểm tra và thêm field last_failed_login
        if not self.check_column_exists("users", "last_failed_login"):
            v1_commands.append("ALTER TABLE users ADD COLUMN last_failed_login DATETIME")

        # Kiểm tra và thêm field login_locked_until
        if not self.check_column_exists("users", "login_locked_until"):
            v1_commands.append("ALTER TABLE users ADD COLUMN login_locked_until DATETIME")

        migrations.append((1, "Thêm field giới hạn đăng nhập thất bại cho bảng users", v1_commands))

        # Migration v2: Thêm field soft delete cho bảng users
        v2_commands: list[str] = []

        if not self.check_column_exists("users", "is_deleted"):
            v2_commands.append("ALTER TABLE users ADD COLUMN is_deleted INTEGER NOT NULL DEFAULT 0")

        if not self.check_column_exists("users", "deleted_at"):
            v2_commands.append("ALTER TABLE users ADD COLUMN deleted_at DATETIME")

        migrations.append((2, "Thêm field soft delete cho bảng users", v2_commands))

        # Migration v3: Thêm hỗ trợ hình ảnh đa phương thức cho bảng messages
        v3_commands: list[str] = []

        if not self.check_column_exists("messages", "image_content"):
            v3_commands.append("ALTER TABLE messages ADD COLUMN image_content TEXT")

        migrations.append((3, "Thêm field hỗ trợ hình ảnh đa phương thức cho bảng messages", v3_commands))

        # Các migration trong tương lai có thể thêm ở đây
        # migrations.append((
        #     2,
        #     "Thêm bảng liên quan đến tính năng mới",
        #     [
        #         "CREATE TABLE new_feature (...)",
        #         "ALTER TABLE existing_table ADD COLUMN new_field ..."
        #     ]
        # ))

        return migrations


def validate_database_schema(db_path: str) -> tuple[bool, list[str]]:
    """Xác thực cấu trúc database có phù hợp với model hiện tại không

    Returns:
        tuple: (Có phù hợp không, Danh sách field thiếu)
    """
    if not os.path.exists(db_path):
        return False, ["File database không tồn tại"]

    missing_fields = []

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Kiểm tra các field bắt buộc của bảng users
        required_fields = {
            "users": [
                "id",
                "username",
                "user_id",
                "phone_number",
                "avatar",
                "password_hash",
                "role",
                "created_at",
                "last_login",
                "login_failed_count",
                "last_failed_login",
                "login_locked_until",
                "is_deleted",
                "deleted_at",
            ],
            "operation_logs": ["id", "user_id", "operation", "details", "ip_address", "timestamp"],
            "messages": [
                "id",
                "conversation_id",
                "role",
                "content",
                "message_type",
                "created_at",
                "token_count",
                "extra_metadata",
                "image_content",
            ],
        }

        for table_name, fields in required_fields.items():
            # Kiểm tra bảng có tồn tại không
            cursor.execute(
                """
                SELECT name FROM sqlite_master
                WHERE type='table' AND name=?
            """,
                (table_name,),
            )

            if not cursor.fetchone():
                missing_fields.append(f"Bảng {table_name} không tồn tại")
                continue

            # Kiểm tra field có tồn tại không
            cursor.execute(f"PRAGMA table_info({table_name})")
            existing_columns = [column[1] for column in cursor.fetchall()]

            for field in fields:
                if field not in existing_columns:
                    missing_fields.append(f"Bảng {table_name} thiếu field {field}")

        return len(missing_fields) == 0, missing_fields

    except Exception as e:
        logger.error(f"Xác thực cấu trúc database thất bại: {e}")
        return False, [f"Xác thực thất bại: {str(e)}"]
    finally:
        if "conn" in locals():
            conn.close()


def check_and_migrate(db_path: str):
    """Kiểm tra và thực thi migration database"""
    # Xác thực cấu trúc database trước
    is_valid, issues = validate_database_schema(db_path)

    if not is_valid:
        logger.warning("Cấu trúc database không phù hợp với thiết kế hiện tại:")
        for issue in issues:
            logger.warning(f"  - {issue}")

        if os.path.exists(db_path):
            logger.info("Gợi ý chạy migration script: docker exec api-dev python /app/scripts/migrate_user_soft_delete.py")

    migrator = DatabaseMigrator(db_path)

    try:
        migrator.run_migrations()
        return True
    except Exception as e:
        logger.error(f"Lỗi xảy ra trong quá trình migration database: {e}")
        return False
