"""
Quick responses - Trả lời nhanh không cần query KB
"""

QUICK_RESPONSES = {
    # Chào hỏi
    "hi": "Xin chào! Em là Chuyên gia Tư vấn Bảo hiểm. Em có thể giúp anh/chị tìm hiểu về các sản phẩm bảo hiểm, quyền lợi, phí bảo hiểm và thủ tục bồi thường. Anh/chị có câu hỏi gì về bảo hiểm ạ?",
    "hello": "Chào anh/chị! Em là trợ lý AI chuyên về Bảo hiểm. Em sẵn sàng tư vấn về bảo hiểm xe máy, nhân thọ, sức khỏe và các sản phẩm khác. Anh/chị cần hỗ trợ gì ạ?",
    "chào": "Chào anh/chị! Em là Chuyên gia Tư vấn Bảo hiểm. Em có thể giúp anh/chị về:\n- Tư vấn sản phẩm bảo hiểm\n- Tra cứu quyền lợi\n- Giải đáp thắc mắc\n- Hướng dẫn thủ tục\n\nAnh/chị muốn hỏi về vấn đề gì ạ?",
    "xin chào": "Xin chào anh/chị! Rất vui được hỗ trợ anh/chị hôm nay. Em là trợ lý AI chuyên về Bảo hiểm, có thể tư vấn về các sản phẩm bảo hiểm TNDS, nhân thọ, sức khỏe. Anh/chị quan tâm đến loại bảo hiểm nào ạ?",
    
    # Giới thiệu
    "bạn là ai": "Em là Chuyên gia Tư vấn Bảo hiểm - trợ lý AI được đào tạo chuyên sâu về lĩnh vực bảo hiểm. Em có thể:\n✅ Tư vấn sản phẩm phù hợp\n✅ Giải thích quyền lợi bảo hiểm\n✅ Tra cứu thông tin hợp đồng\n✅ Hướng dẫn thủ tục bồi thường\n\nTất cả thông tin em cung cấp đều dựa trên tài liệu chính thức ạ.",
    "bạn làm gì": "Em là trợ lý AI chuyên về Bảo hiểm, em có thể giúp anh/chị:\n\n🔍 **Tư vấn sản phẩm**: Tìm gói bảo hiểm phù hợp với nhu cầu\n📋 **Giải thích quyền lợi**: Làm rõ các điều khoản, mức bồi thường\n💰 **Tra cứu phí**: Tính toán mức phí bảo hiểm\n📄 **Thủ tục**: Hướng dẫn mua bảo hiểm, bồi thường\n\nAnh/chị muốn tìm hiểu về loại bảo hiểm nào ạ?",
    
    # Menu/Hướng dẫn
    "menu": "📋 **Các chủ đề em có thể hỗ trợ:**\n\n1️⃣ **Bảo hiểm TNDS xe máy/ô tô**\n   - Quyền lợi, phí bảo hiểm, thủ tục\n\n2️⃣ **Bảo hiểm Nhân thọ**\n   - Tích lũy, bảo vệ, hỗ trợ y tế\n\n3️⃣ **Bảo hiểm Sức khỏe**\n   - Chi phí điều trị, thai sản\n\n4️⃣ **Tra cứu hợp đồng**\n   - Trạng thái đơn hàng, hạn bảo hiểm\n\nAnh/chị quan tâm mục nào ạ?",
    "hướng dẫn": "📖 **Cách sử dụng:**\n\n✅ Hỏi trực tiếp về bảo hiểm (VD: 'Giá TNDS xe máy?')\n✅ Tra cứu hợp đồng (VD: 'Hợp đồng của tôi')\n✅ So sánh sản phẩm (VD: 'So sánh gói A và B')\n\nEm sẽ trả lời dựa trên tài liệu chính thức của công ty ạ!",
    
    # Bảo hiểm TNDS - FAQ
    "tnds là gì": "**Bảo hiểm TNDS (Trách nhiệm Dân sự)** là loại bảo hiểm bắt buộc theo pháp luật, bảo vệ quyền lợi cho **bên thứ ba** khi bị thiệt hại do xe của bạn gây ra.\n\n🔹 **Đối tượng bồi thường**: Người bị nạn, tài sản bị hư hại (không bao gồm chủ xe và người lái)\n🔹 **Mức bồi thường**: \n   - Người: 150 triệu/người/vụ\n   - Tài sản (xe máy): 50 triệu/vụ\n🔹 **Bắt buộc**: Tất cả xe lưu thông phải có\n\nAnh/chị muốn biết thêm về phí hoặc thủ tục không ạ?",
    "bảo hiểm tnds": "**Bảo hiểm TNDS (Trách nhiệm Dân sự)** là loại bảo hiểm bắt buộc theo pháp luật, bảo vệ quyền lợi cho **bên thứ ba** khi bị thiệt hại do xe của bạn gây ra.\n\n🔹 **Đối tượng bồi thường**: Người bị nạn, tài sản bị hư hại (không bao gồm chủ xe và người lái)\n🔹 **Mức bồi thường**: \n   - Người: 150 triệu/người/vụ\n   - Tài sản (xe máy): 50 triệu/vụ\n🔹 **Bắt buộc**: Tất cả xe lưu thông phải có\n\nAnh/chị muốn biết thêm về phí hoặc thủ tục không ạ?",
}


def get_quick_response(query: str) -> str | None:
    """
    Kiểm tra xem câu hỏi có trong bộ quick responses không
    
    Returns:
        str: Câu trả lời nếu match, None nếu không
    """
    query_lower = query.lower().strip()
    
    # Exact match
    if query_lower in QUICK_RESPONSES:
        return QUICK_RESPONSES[query_lower]
    
    # Partial match cho chào hỏi
    greetings = ["hi", "hello", "chào", "xin chào", "chao", "hii", "helo"]
    for greeting in greetings:
        if query_lower == greeting or query_lower.startswith(greeting + " "):
            return QUICK_RESPONSES.get(greeting) or QUICK_RESPONSES["chào"]
    
    # Check menu/help
    if any(word in query_lower for word in ["menu", "hướng dẫn", "help", "giúp tôi"]):
        return QUICK_RESPONSES["menu"]
    
    return None

