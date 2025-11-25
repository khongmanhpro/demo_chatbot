import json
import os
import pathlib
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from server.utils.singleton import SingletonMeta
from src import config
from src.storage.db.models import Base, User
from src.utils import logger

try:
    from server.utils.migrate import DatabaseMigrator, validate_database_schema
except ImportError:
    DatabaseMigrator = None

    # Nếu migration tool không tồn tại, sử dụng placeholder function đơn giản
    def validate_database_schema(db_path):
        return True, []

# TODO:[Gợi ý tối ưu]Cần chuyển database sang async aiosqlite hoặc async mysql, cache sử dụng Redis
# TODO:[Đã hoàn thành]Thêm singleton pattern cho DBManager


class DBManager(metaclass=SingletonMeta):
    """Database manager - Chỉ cung cấp quản lý kết nối và session database cơ bản"""

    def __init__(self):
        self.db_path = os.path.join(config.save_dir, "database", "server.db")
        self.ensure_db_dir()

        # Tạo SQLAlchemy engine, cấu hình JSON serializer để hỗ trợ tiếng Việt
        # Sử dụng ensure_ascii=False để đảm bảo ký tự tiếng Việt không bị escape thành Unicode sequence
        self.engine = create_engine(
            f"sqlite:///{self.db_path}",
            json_serializer=lambda obj: json.dumps(obj, ensure_ascii=False),
            json_deserializer=json.loads,
        )

        # Tạo session factory
        self.Session = sessionmaker(bind=self.engine)

        # Trước tiên tạo cấu trúc bảng cơ bản
        self.create_tables()

        # Sau đó kiểm tra và thực thi database migration
        self.run_migrations()

    def ensure_db_dir(self):
        """Đảm bảo thư mục database tồn tại"""
        db_dir = os.path.dirname(self.db_path)
        pathlib.Path(db_dir).mkdir(parents=True, exist_ok=True)

    def create_tables(self):
        """Tạo các bảng database"""
        # Đảm bảo tất cả các bảng đều được tạo
        Base.metadata.create_all(self.engine)
        logger.info("Database tables created/checked")

    def run_migrations(self):
        """Chạy database migration"""
        if not os.path.exists(self.db_path):
            return

        if DatabaseMigrator is not None:
            migrator = DatabaseMigrator(self.db_path)
            try:
                migrator.run_migrations()
            except Exception as exc:
                logger.error(f"Thực thi database migration thất bại: {exc}")
        else:
            logger.warning("Thiếu công cụ database migration, không thể tự động thực thi migration")

        is_valid, issues = validate_database_schema(self.db_path)

        if not is_valid:
            logger.warning("=" * 60)
            logger.warning("Phát hiện cấu trúc database không khớp với model hiện tại!")
            logger.warning("=" * 60)
            for issue in issues:
                logger.warning(f"  ⚠️  {issue}")
            logger.warning("")
            logger.warning("Vui lòng chạy scripts/migrate_user_soft_delete.py để sửa cấu trúc database thủ công")
            logger.warning("=" * 60)

    def get_session(self):
        """Lấy database session"""
        return self.Session()

    @contextmanager
    def get_session_context(self):
        """Context manager cho database session"""
        session = self.Session()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database operation failed: {e}")
            raise
        finally:
            session.close()

    def check_first_run(self):
        """Kiểm tra xem có phải lần chạy đầu tiên không"""
        session = self.get_session()
        try:
            # Kiểm tra xem có user nào tồn tại không
            return session.query(User).count() == 0
        finally:
            session.close()


# Tạo instance database manager toàn cục
db_manager = DBManager()
