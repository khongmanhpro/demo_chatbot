from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

# Import tất cả models, đảm bảo chúng được đăng ký vào Base.metadata
# Import database manager
from src.storage.db.manager import db_manager  # noqa: E402
from src.storage.db.models import (  # noqa: E402, F401
    OperationLog,
    User,
)  # noqa: E402

__all__ = [
    "Base",
    "User",
    "OperationLog",
    "db_manager",
]
