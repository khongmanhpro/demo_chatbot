# Chat Interface - Node.js

Giao diện chat real-time được xây dựng bằng Node.js, Express và Socket.IO với thiết kế hiện đại và đầy đủ tính năng.

## ✨ Tính năng

- 💬 **Chat real-time**: Gửi và nhận tin nhắn tức thì
- 👥 **Danh sách người dùng online**: Xem ai đang trực tuyến
- ⌨️ **Typing indicators**: Hiển thị khi người khác đang nhập
- 🎨 **Giao diện hiện đại**: Dark theme với gradient và glassmorphism
- 📱 **Responsive**: Hoạt động tốt trên mọi thiết bị
- ⚡ **Animations mượt mà**: Micro-animations cho trải nghiệm tốt hơn

## 🚀 Cài đặt

### Yêu cầu
- Node.js (phiên bản 14 trở lên)
- npm hoặc yarn

### Các bước cài đặt

1. Di chuyển vào thư mục dự án:
```bash
cd chat-interface
```

2. Cài đặt dependencies:
```bash
npm install
```

3. Chạy server:
```bash
npm start
```

Hoặc chạy ở chế độ development (auto-reload):
```bash
npm run dev
```

4. Mở trình duyệt và truy cập:
```
http://localhost:3000
```

## 📁 Cấu trúc thư mục

```
chat-interface/
├── server.js              # Express server với Socket.IO
├── package.json           # Dependencies và scripts
├── views/
│   └── index.html        # Giao diện HTML chính
├── public/
│   ├── css/
│   │   └── styles.css    # Styles với dark theme
│   └── js/
│       └── client.js     # Client-side logic
└── README.md             # Tài liệu này
```

## 🎯 Cách sử dụng

1. **Đăng nhập**: Nhập tên của bạn và nhấn "Tham gia Chat"
2. **Gửi tin nhắn**: Nhập tin nhắn vào ô input và nhấn Enter hoặc nút gửi
3. **Xem người dùng online**: Sidebar bên trái hiển thị tất cả người dùng đang online
4. **Đăng xuất**: Nhấn nút "Đăng xuất" ở góc trên bên phải

## 🛠️ Công nghệ sử dụng

- **Backend**: Node.js, Express
- **Real-time**: Socket.IO
- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **Font**: Google Fonts (Inter)

## ⚙️ Cấu hình

Bạn có thể thay đổi port trong file `server.js`:

```javascript
const PORT = process.env.PORT || 3000;
```

Hoặc đặt biến môi trường:
```bash
PORT=8080 npm start
```

## 🎨 Tùy chỉnh giao diện

Các biến CSS trong `styles.css` có thể được tùy chỉnh:

```css
:root {
    --primary-gradient: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    --bg-dark: #0f0f23;
    --bg-card: #1a1a2e;
    /* ... */
}
```

## 📝 Ghi chú

- Server lưu trữ danh sách người dùng trong bộ nhớ (RAM)
- Khi server khởi động lại, tất cả dữ liệu sẽ bị xóa
- Để lưu trữ lâu dài, cần tích hợp database (MongoDB, PostgreSQL, etc.)

## 🔜 Tính năng tương lai

- [ ] Lưu trữ lịch sử chat
- [ ] Phòng chat riêng tư
- [ ] Gửi file và hình ảnh
- [ ] Emoji picker
- [ ] Xác thực người dùng
- [ ] Mã hóa tin nhắn

## 📄 License

MIT License - Tự do sử dụng và chỉnh sửa

---

**Chúc bạn có trải nghiệm chat vui vẻ! 🎉**
