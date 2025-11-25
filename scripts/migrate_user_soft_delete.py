#!/usr/bin/env python3
"""
Script migration field soft delete cho bảng users

Script này dùng để thêm các field `is_deleted` và `deleted_at` cho database cũ,
đồng thời sẽ thực thi logic migration database hiện có, đảm bảo cấu trúc bảng users khớp với model mới nhất.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Thêm thư mục gốc project vào Python path, tiện cho việc chạy script trong container
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from server.utils.migrate import DatabaseMigrator  # noqa: E402
from src import config  # noqa: E402


def main() -> None:
    db_path = Path(config.save_dir) / "database" / "server.db"
    migrator = DatabaseMigrator(str(db_path))

    print(f"Kiểm tra database: {db_path}")
    current_version = migrator.get_current_version()
    latest_version = migrator.get_latest_migration_version()
    print(f"Phiên bản migration hiện tại: v{current_version}, Phiên bản mới nhất: v{latest_version}")

    try:
        migrator.run_migrations()
        print("✅ Migration hoàn tất, cấu trúc database đã được cập nhật")
    except Exception as exc:
        print(f"❌ Migration thất bại: {exc}")
        raise


if __name__ == "__main__":
    main()
