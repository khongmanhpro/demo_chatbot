#!/usr/bin/env python3
"""
Script để reset mật khẩu cho tài khoản admin
Sử dụng: python scripts/reset_admin_password.py [user_id] [new_password]

Ví dụ:
  python scripts/reset_admin_password.py admin admin123
  python scripts/reset_admin_password.py  # Interactive mode
"""

import sys
from pathlib import Path

# Thêm root directory vào path
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from src.storage.db.manager import db_manager
from server.utils.auth_utils import AuthUtils


def list_admin_users(db):
    """Liệt kê các tài khoản admin"""
    from src.storage.db.models import User
    
    admins = db.query(User).filter(
        User.role.in_(["admin", "superadmin"]),
        User.is_deleted == 0
    ).all()
    
    if not admins:
        print("❌ Không tìm thấy tài khoản admin nào")
        return []
    
    print("\n" + "=" * 60)
    print("📋 DANH SÁCH TÀI KHOẢN ADMIN")
    print("=" * 60)
    
    for idx, admin in enumerate(admins, 1):
        role_icon = "👑" if admin.role == "superadmin" else "🔧"
        print(f"\n{idx}. {role_icon} {admin.user_id}")
        print(f"   Username: {admin.username}")
        print(f"   Role: {admin.role}")
        print(f"   Phone: {admin.phone_number or 'N/A'}")
    
    print("=" * 60 + "\n")
    
    return admins


def reset_password(user_id: str, new_password: str):
    """Reset mật khẩu cho user"""
    db = db_manager.get_session()
    
    try:
        from src.storage.db.models import User
        
        # Tìm user theo user_id hoặc username
        user = db.query(User).filter(
            (User.user_id == user_id) | (User.username == user_id),
            User.is_deleted == 0
        ).first()
        
        if not user:
            print(f"❌ Không tìm thấy user với ID: {user_id}")
            return False
        
        # Kiểm tra quyền admin
        if user.role not in ["admin", "superadmin"]:
            print(f"⚠️  User {user_id} không phải admin. Bạn có muốn reset mật khẩu cho user này không? (y/n): ", end="")
            confirm = input().strip().lower()
            if confirm != 'y':
                print("❌ Đã hủy")
                return False
        
        # Hash mật khẩu mới
        hashed_password = AuthUtils.hash_password(new_password)
        
        # Cập nhật mật khẩu
        user.password_hash = hashed_password
        
        # Reset login failed count và lock (nếu có)
        user.login_failed_count = 0
        user.login_locked_until = None
        
        db.commit()
        
        print("\n" + "=" * 60)
        print("✅ RESET MẬT KHẨU THÀNH CÔNG!")
        print("=" * 60)
        print(f"👤 User ID: {user.user_id}")
        print(f"📝 Username: {user.username}")
        print(f"🔑 Mật khẩu mới: {new_password}")
        print(f"👑 Role: {user.role}")
        print("=" * 60)
        print("\n💡 Bạn có thể đăng nhập ngay với:")
        print(f"   - Username/User ID: {user.user_id}")
        print(f"   - Password: {new_password}")
        print("\n⚠️  Lưu ý: Hãy đổi mật khẩu sau khi đăng nhập!")
        
        return True
        
    except Exception as e:
        print(f"❌ Lỗi khi reset mật khẩu: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
        return False
    finally:
        db.close()


def interactive_mode():
    """Chế độ tương tác"""
    db = db_manager.get_session()
    
    try:
        # Liệt kê admin users
        admins = list_admin_users(db)
        
        if not admins:
            return
        
        # Chọn user
        print("Chọn số thứ tự của admin bạn muốn reset mật khẩu (hoặc nhập user_id): ", end="")
        choice = input().strip()
        
        selected_user = None
        
        # Thử parse số thứ tự
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(admins):
                selected_user = admins[idx]
        except ValueError:
            # Không phải số, tìm theo user_id
            selected_user = next((u for u in admins if u.user_id == choice or u.username == choice), None)
        
        if not selected_user:
            print("❌ Lựa chọn không hợp lệ")
            return
        
        # Nhập mật khẩu mới
        print(f"\n📝 Reset mật khẩu cho: {selected_user.user_id}")
        print("Nhập mật khẩu mới: ", end="")
        new_password = input().strip()
        
        if not new_password:
            print("❌ Mật khẩu không được để trống")
            return
        
        if len(new_password) < 6:
            print("⚠️  Mật khẩu quá ngắn (tối thiểu 6 ký tự). Bạn có muốn tiếp tục? (y/n): ", end="")
            confirm = input().strip().lower()
            if confirm != 'y':
                print("❌ Đã hủy")
                return
        
        print("Xác nhận mật khẩu: ", end="")
        confirm_password = input().strip()
        
        if new_password != confirm_password:
            print("❌ Hai lần nhập mật khẩu không khớp")
            return
        
        # Reset password
        reset_password(selected_user.user_id, new_password)
        
    except KeyboardInterrupt:
        print("\n\n❌ Đã hủy bởi người dùng")
    except Exception as e:
        print(f"❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


def main():
    """Main function"""
    print("=" * 60)
    print("🔐 RESET MẬT KHẨU ADMIN")
    print("=" * 60)
    
    # Kiểm tra arguments
    if len(sys.argv) == 3:
        # Non-interactive mode
        user_id = sys.argv[1]
        new_password = sys.argv[2]
        
        if len(new_password) < 6:
            print("⚠️  Cảnh báo: Mật khẩu quá ngắn (tối thiểu 6 ký tự)")
            print("Bạn có muốn tiếp tục? (y/n): ", end="")
            confirm = input().strip().lower()
            if confirm != 'y':
                print("❌ Đã hủy")
                return
        
        reset_password(user_id, new_password)
    else:
        # Interactive mode
        interactive_mode()


if __name__ == "__main__":
    main()



