#!/usr/bin/env python3
"""
Script để kiểm tra các tài khoản admin trong database
Sử dụng: python scripts/check_admin_users.py
"""

import sys
from pathlib import Path

# Thêm root directory vào path
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from src.storage.db.manager import db_manager


def check_admin_users():
    """Kiểm tra và hiển thị danh sách các tài khoản admin"""
    db = db_manager.get_session()
    
    try:
        from src.storage.db.models import User
        
        # Lấy tất cả users (bao gồm cả đã xóa để kiểm tra)
        users = db.query(User).all()
        
        if not users:
            print("❌ Không tìm thấy tài khoản nào trong database")
            return
        
        print("=" * 60)
        print("📋 DANH SÁCH TÀI KHOẢN TRONG HỆ THỐNG")
        print("=" * 60)
        
        admin_count = 0
        for user in users:
            status = "❌ Đã xóa" if user.is_deleted else "✅ Hoạt động"
            role_icon = "👑" if user.role == "superadmin" else "🔧" if user.role == "admin" else "👤"
            
            print(f"\n{role_icon} User ID: {user.user_id}")
            print(f"   Username: {user.username}")
            print(f"   Role: {user.role}")
            print(f"   Phone: {user.phone_number or 'N/A'}")
            print(f"   Status: {status}")
            print(f"   Created: {user.created_at}")
            
            if user.role in ["admin", "superadmin"] and not user.is_deleted:
                admin_count += 1
        
        print("\n" + "=" * 60)
        print(f"📊 Tổng số tài khoản admin hoạt động: {admin_count}")
        print("=" * 60)
        
        if admin_count > 0:
            print("\n💡 Bạn có thể đăng nhập với:")
            print("   - Username/User ID: (xem ở trên)")
            print("   - Password: (mật khẩu bạn đã đặt khi khởi tạo)")
            print("\n⚠️  Nếu quên mật khẩu, bạn cần:")
            print("   1. Reset mật khẩu trực tiếp trong database")
            print("   2. Hoặc tạo user mới với quyền admin (nếu đã đăng nhập)")
        
    except Exception as e:
        print(f"❌ Lỗi khi kiểm tra users: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    check_admin_users()



