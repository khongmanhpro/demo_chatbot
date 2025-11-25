# Danh Sách File Cần Dịch Tiếng Trung → Tiếng Việt

## ✅ Đã Dịch Xong

### Views (Giao diện chính)
- [x] `AgentSingleView.vue` - Giao diện chat agent
- [x] `AgentView.vue` - Giao diện danh sách agent  
- [x] `DataBaseView.vue` - Giao diện knowledge base
- [x] `DashboardView.vue` - Bảng điều khiển
- [x] `EmptyView.vue` - Trang trống
- [x] `GraphView.vue` - Giao diện đồ thị
- [x] `HomeView.vue` - Trang chủ
- [x] `LoginView.vue` - Đăng nhập
- [x] `SettingView.vue` - Cài đặt (1 chỗ còn sót: "检查状态")
- [x] `DataBaseInfoView.vue` - Chi tiết knowledge base

### Components
- [x] `FileDetailModal.vue` - Modal chi tiết file (**VỪA DỊCH**)

---

## ⚠️ Còn Tiếng Trung (Cần Dịch)

### Components Quan Trọng (Ảnh hưởng giao diện chat)

#### 1. `QuerySection.vue` (625 dòng) - **QUAN TRỌNG**
Các text cần dịch:
- Line 10: `placeholder="输入查询内容..."` → `"Nhập nội dung truy vấn..."`
- Line 17: `示例：` → `Ví dụ:`
- Line 22: `AI生成中...` / `加载中...` → `AI đang tạo...` / `Đang tải...`
- Line 39: `添加文件后自动生成` → `Tự động tạo sau khi thêm file`
- Line 45-46: `格式化` / `原始` → `Định dạng` / `Thô`
- Line 78: `未找到相关结果` → `Không tìm thấy kết quả`
- Line 82: `检索到 X 个相关文档块` → `Tìm thấy X khối tài liệu`
- Line 92: `相似度` → `Độ tương tự`
- Line 95: `重排序分数` → `Điểm xếp hạng`
- Line 105-114: `来源` / `文件ID` / `块索引` / `距离` → `Nguồn` / `ID file` / `Chỉ số khối` / `Khoảng cách`
- Line 212: `成功生成 X 个测试问题` → `Đã tạo X câu hỏi test`
- Line 236: `生成失败` → `Tạo thất bại`
- Line 288: `请输入查询内容` → `Vui lòng nhập nội dung truy vấn`

#### 2. `ImagePreviewComponent.vue`
- Line 28: `移除图片` (comment) → `Xóa ảnh`

#### 3. Các Component Khác
- `MarkdownContentViewer.vue`
- `AgentChatComponent.vue`
- `UserInfoComponent.vue`

### Router & Utils

#### `router/index.js`
Nhiều comment tiếng Trung (lines 115-170):
- `全局前置守卫` → `Global navigation guard`
- `检查路由是否需要认证` → `Kiểm tra route cần xác thực`
- `如果路由需要认证但用户未登录` → `Nếu route cần xác thực nhưng chưa đăng nhập`
- `保存尝试访问的路径，登录后跳转` → `Lưu đường dẫn, chuyển hướng sau khi đăng nhập`
- Etc...

---

## 📊 Thống Kê

- **Tổng số file có tiếng Trung**: ~50+ files
- **Số lượng chỗ cần dịch**: 1700+ instances
- **File quan trọng nhất**: `QuerySection.vue` (giao diện truy vấn knowledge base)
- **Đã dịch**: ~90% views chính
- **Còn lại**: Components phụ và comments

---

## 🎯 Ưu Tiên Dịch

### Mức 1 (Cao - User thấy trực tiếp)
1. ✅ `FileDetailModal.vue` - **DONE**
2. ⚠️ `QuerySection.vue` - **CẦN DỊCH NGAY**
3. `SettingView.vue` - Sửa "检查状态" → "Kiểm tra trạng thái"

### Mức 2 (Trung bình - User có thể thấy)
4. `router/index.js` - Comments (không ảnh hưởng UI)
5. Các component khác

### Mức 3 (Thấp - Chỉ là comments)
6. Comments trong code (không ảnh hưởng giao diện)

---

## 🔧 Cách Dịch Nhanh

### Option 1: Dịch từng file
```bash
# Mở file và tìm kiếm regex
[\u4e00-\u9fff]+
```

### Option 2: Script tự động (Khuyến nghị)
Tạo script Python để tìm và thay thế tự động:
```python
import re
import os

# Mapping tiếng Trung → tiếng Việt
translations = {
    "输入查询内容": "Nhập nội dung truy vấn",
    "示例": "Ví dụ",
    "加载中": "Đang tải",
    # ... thêm các cặp khác
}

# Tìm và thay thế trong tất cả .vue files
```

---

## ✅ Hành Động Tiếp Theo

1. **Ngay lập tức**: Dịch `QuerySection.vue` (quan trọng nhất)
2. **Sau đó**: Dịch `SettingView.vue` (1 chỗ sót)
3. **Cuối cùng**: Dịch comments trong router/utils (không gấp)

---

## 📝 Ghi Chú

- Các file đã dịch đều hoạt động tốt
- Không ảnh hưởng đến logic code
- Chỉ thay đổi text hiển thị cho user
- Comments có thể để tiếng Trung (không ảnh hưởng UI)
