# 📊 So Sánh Agent Bảo Hiểm Yuxi-Know với Thị Trường

**Ngày cập nhật:** 2025-01-24  
**Mục tiêu:** Xác định các tính năng cần bổ sung để cạnh tranh với các agent bảo hiểm trên thị trường

---

## 🔍 Tổng Quan Dự Án Hiện Tại

### Tính Năng Đã Có

#### ✅ Core Features
- **Knowledge Base Query (RAG)**: Tìm kiếm và truy xuất thông tin từ tài liệu bảo hiểm
  - Hỗ trợ ChromaDB, Milvus, LightRAG
  - Mindmap visualization
  - Multi-document support
  
- **Knowledge Graph Query**: Truy vấn knowledge graph (Neo4j)
  - Tìm kiếm quan hệ giữa các entities
  - Graph traversal

- **Conversation Management**: 
  - SQLite checkpointer cho conversation history
  - Context window management
  - Multi-turn dialogue support

- **File Upload**: Hỗ trợ upload và xử lý tài liệu
  - PDF parsing (MinerU)
  - OCR (PaddleX, RapidOCR)
  - Document conversion to Markdown

- **MCP Support**: Model Context Protocol integration
  - Dynamic tool loading
  - External service integration

- **Calculator Tool**: Tính toán cơ bản

#### ⚠️ Hạn Chế Hiện Tại
- Chỉ tập trung vào **tư vấn và trả lời câu hỏi**
- Chưa có tính năng **transactional** (tạo hợp đồng, xử lý claim)
- Chưa tích hợp với hệ thống **CRM/Policy Management**
- Chưa có **quote calculation** tự động
- Chưa hỗ trợ **multi-channel** (chỉ web chat)

---

## 🏢 So Sánh với Thị Trường

### Các Tính Năng Phổ Biến trên Thị Trường

#### 1. **Quote & Policy Calculation** ⭐⭐⭐⭐⭐ (CRITICAL)
**Mức độ quan trọng:** Rất cao

**Tính năng:**
- Tính toán phí bảo hiểm tự động dựa trên:
  - Loại bảo hiểm (xe máy, nhân thọ, sức khỏe, v.v.)
  - Thông tin khách hàng (tuổi, giới tính, nghề nghiệp)
  - Thông tin đối tượng bảo hiểm (xe, nhà, sức khỏe)
  - Mức độ rủi ro
  - Phạm vi bảo hiểm
- So sánh các gói bảo hiểm
- Đề xuất gói phù hợp nhất

**Ví dụ trên thị trường:**
- Bảo Việt: Calculator tự động cho bảo hiểm xe máy
- Prudential: Quote engine cho bảo hiểm nhân thọ
- AIA: Premium calculator với real-time pricing

**Cần bổ sung:**
- [ ] Tool: `calculate_insurance_premium`
  - Input: Loại bảo hiểm, thông tin khách hàng, phạm vi bảo hiểm
  - Output: Phí bảo hiểm, breakdown chi tiết
- [ ] Tool: `compare_insurance_products`
  - So sánh nhiều sản phẩm cùng lúc
- [ ] Tool: `recommend_insurance_product`
  - Đề xuất sản phẩm dựa trên nhu cầu

---

#### 2. **Claim Processing & Management** ⭐⭐⭐⭐⭐ (CRITICAL)
**Mức độ quan trọng:** Rất cao

**Tính năng:**
- Tiếp nhận yêu cầu bồi thường
- Hướng dẫn thủ tục bồi thường
- Upload và xử lý giấy tờ bồi thường
- Theo dõi trạng thái claim
- Tính toán số tiền bồi thường
- Tự động hóa workflow bồi thường

**Ví dụ trên thị trường:**
- Bảo Việt: Claim portal với chatbot hỗ trợ
- Prudential: AI-powered claim processing
- AIA: Mobile app claim submission

**Cần bổ sung:**
- [ ] Tool: `submit_claim`
  - Tạo yêu cầu bồi thường mới
- [ ] Tool: `check_claim_status`
  - Kiểm tra trạng thái claim
- [ ] Tool: `calculate_claim_amount`
  - Tính toán số tiền bồi thường dựa trên policy và thiệt hại
- [ ] Tool: `get_claim_documents_required`
  - Liệt kê giấy tờ cần thiết cho từng loại claim
- [ ] Integration với MySQL để lưu trữ claims

---

#### 3. **Policy Management** ⭐⭐⭐⭐ (HIGH)
**Mức độ quan trọng:** Cao

**Tính năng:**
- Xem thông tin hợp đồng hiện có
- Gia hạn hợp đồng
- Điều chỉnh hợp đồng
- Hủy hợp đồng
- Thanh toán phí bảo hiểm
- Lịch sử giao dịch

**Ví dụ trên thị trường:**
- Tất cả các công ty bảo hiểm lớn đều có customer portal

**Cần bổ sung:**
- [ ] Tool: `get_policy_info`
  - Lấy thông tin hợp đồng theo policy number
- [ ] Tool: `renew_policy`
  - Gia hạn hợp đồng
- [ ] Tool: `update_policy`
  - Cập nhật thông tin hợp đồng
- [ ] Tool: `cancel_policy`
  - Hủy hợp đồng
- [ ] Tool: `get_payment_history`
  - Lịch sử thanh toán
- [ ] Database schema cho policies

---

#### 4. **Customer Management (CRM)** ⭐⭐⭐⭐ (HIGH)
**Mức độ quan trọng:** Cao

**Tính năng:**
- Quản lý thông tin khách hàng
- Lịch sử tương tác
- Ghi chú và tags
- Segmentation
- Lead management

**Cần bổ sung:**
- [ ] Tool: `get_customer_info`
  - Lấy thông tin khách hàng
- [ ] Tool: `update_customer_info`
  - Cập nhật thông tin khách hàng
- [ ] Tool: `get_customer_interaction_history`
  - Lịch sử tương tác với khách hàng
- [ ] Integration với MySQL customer database

---

#### 5. **Document Generation** ⭐⭐⭐ (MEDIUM)
**Mức độ quan trọng:** Trung bình

**Tính năng:**
- Tạo hợp đồng bảo hiểm
- Tạo giấy chứng nhận bảo hiểm
- Tạo hóa đơn
- Tạo thư từ chối/đồng ý bồi thường
- Export PDF

**Cần bổ sung:**
- [ ] Tool: `generate_insurance_contract`
  - Tạo hợp đồng bảo hiểm từ template
- [ ] Tool: `generate_certificate`
  - Tạo giấy chứng nhận bảo hiểm
- [ ] Tool: `generate_invoice`
  - Tạo hóa đơn
- [ ] Template system cho documents
- [ ] PDF generation library (reportlab, weasyprint)

---

#### 6. **Product Recommendation** ⭐⭐⭐⭐ (HIGH)
**Mức độ quan trọng:** Cao

**Tính năng:**
- Đề xuất sản phẩm bảo hiểm phù hợp
- Dựa trên:
  - Nhu cầu khách hàng
  - Ngân sách
  - Độ tuổi, nghề nghiệp
  - Lịch sử mua hàng
- So sánh sản phẩm

**Cần bổ sung:**
- [ ] Tool: `recommend_insurance_products`
  - Đề xuất sản phẩm dựa trên profile khách hàng
- [ ] Knowledge base về các sản phẩm bảo hiểm
- [ ] Recommendation algorithm (collaborative filtering hoặc content-based)

---

#### 7. **Compliance & Regulatory Checking** ⭐⭐⭐ (MEDIUM)
**Mức độ quan trọng:** Trung bình

**Tính năng:**
- Kiểm tra tuân thủ quy định
- Kiểm tra điều kiện bảo hiểm
- Kiểm tra loại trừ
- Cảnh báo rủi ro pháp lý

**Cần bổ sung:**
- [ ] Tool: `check_compliance`
  - Kiểm tra tuân thủ quy định
- [ ] Tool: `check_insurance_eligibility`
  - Kiểm tra điều kiện được bảo hiểm
- [ ] Knowledge base về quy định pháp luật

---

#### 8. **Multi-Channel Support** ⭐⭐⭐ (MEDIUM)
**Mức độ quan trọng:** Trung bình

**Tính năng:**
- Hỗ trợ nhiều kênh:
  - Web chat
  - Facebook Messenger
  - Zalo
  - SMS
  - Email
  - Voice (phone)

**Cần bổ sung:**
- [ ] Facebook Messenger integration
- [ ] Zalo integration
- [ ] SMS gateway
- [ ] Email service
- [ ] Voice bot (optional)

---

#### 9. **Payment Integration** ⭐⭐⭐⭐ (HIGH)
**Mức độ quan trọng:** Cao

**Tính năng:**
- Thanh toán phí bảo hiểm online
- Tích hợp:
  - VNPay
  - MoMo
  - ZaloPay
  - Bank transfer
- Xử lý refund

**Cần bổ sung:**
- [ ] Tool: `process_payment`
  - Xử lý thanh toán
- [ ] Tool: `check_payment_status`
  - Kiểm tra trạng thái thanh toán
- [ ] Integration với payment gateways

---

#### 10. **Reporting & Analytics** ⭐⭐⭐ (MEDIUM)
**Mức độ quan trọng:** Trung bình

**Tính năng:**
- Báo cáo doanh số
- Phân tích hiệu quả agent
- Thống kê câu hỏi thường gặp
- Conversion rate
- Customer satisfaction

**Cần bổ sung:**
- [ ] Tool: `generate_sales_report`
- [ ] Tool: `get_agent_analytics`
- [ ] Dashboard cho admin
- [ ] Data visualization

---

#### 11. **Appointment Scheduling** ⭐⭐ (LOW)
**Mức độ quan trọng:** Thấp

**Tính năng:**
- Đặt lịch tư vấn với agent
- Quản lý lịch
- Nhắc nhở

**Cần bổ sung:**
- [ ] Tool: `schedule_appointment`
- [ ] Calendar integration
- [ ] Notification system

---

#### 12. **Sentiment Analysis & Escalation** ⭐⭐⭐ (MEDIUM)
**Mức độ quan trọng:** Trung bình

**Tính năng:**
- Phân tích cảm xúc khách hàng
- Tự động chuyển sang human agent khi cần
- Priority queue

**Cần bổ sung:**
- [ ] Sentiment analysis middleware
- [ ] Escalation logic
- [ ] Human handoff mechanism

---

## 📋 Roadmap Ưu Tiên

### Phase 1: Core Transactional Features (4-6 tuần) 🔴 CRITICAL

**Mục tiêu:** Bổ sung các tính năng transactional cơ bản

1. **Quote Calculation** (2 tuần)
   - [ ] Tool: `calculate_insurance_premium`
   - [ ] Tool: `compare_insurance_products`
   - [ ] Database schema cho products và pricing rules
   - [ ] Business logic cho premium calculation

2. **Claim Processing** (2 tuần)
   - [ ] Tool: `submit_claim`
   - [ ] Tool: `check_claim_status`
   - [ ] Tool: `calculate_claim_amount`
   - [ ] Database schema cho claims
   - [ ] Workflow engine cho claim processing

3. **Policy Management** (2 tuần)
   - [ ] Tool: `get_policy_info`
   - [ ] Tool: `renew_policy`
   - [ ] Database schema cho policies
   - [ ] Integration với MySQL

**Kết quả:** Agent có thể xử lý các transaction cơ bản

---

### Phase 2: Customer & Product Features (3-4 tuần) 🟡 HIGH

1. **Customer Management** (1.5 tuần)
   - [ ] Tool: `get_customer_info`
   - [ ] Tool: `update_customer_info`
   - [ ] CRM database schema

2. **Product Recommendation** (1.5 tuần)
   - [ ] Tool: `recommend_insurance_products`
   - [ ] Recommendation algorithm
   - [ ] Product knowledge base

3. **Document Generation** (1 tuần)
   - [ ] Tool: `generate_insurance_contract`
   - [ ] Template system
   - [ ] PDF generation

**Kết quả:** Agent có thể quản lý khách hàng và đề xuất sản phẩm

---

### Phase 3: Integration & Enhancement (3-4 tuần) 🟢 MEDIUM

1. **Payment Integration** (2 tuần)
   - [ ] Tool: `process_payment`
   - [ ] VNPay/MoMo integration
   - [ ] Payment status tracking

2. **Multi-Channel Support** (1 tuần)
   - [ ] Facebook Messenger
   - [ ] Zalo integration

3. **Reporting & Analytics** (1 tuần)
   - [ ] Basic analytics tools
   - [ ] Dashboard

**Kết quả:** Agent có thể tích hợp với các hệ thống bên ngoài

---

## 🎯 Tóm Tắt Gaps

### 🔴 Critical Gaps (Cần làm ngay)
1. ❌ Quote calculation - Tính toán phí bảo hiểm
2. ❌ Claim processing - Xử lý yêu cầu bồi thường
3. ❌ Policy management - Quản lý hợp đồng

### 🟡 High Priority Gaps (Làm sau Critical)
4. ❌ Customer management - CRM
5. ❌ Product recommendation - Đề xuất sản phẩm
6. ❌ Payment integration - Thanh toán

### 🟢 Medium Priority Gaps (Có thể làm sau)
7. ❌ Document generation - Tạo tài liệu
8. ❌ Multi-channel support - Đa kênh
9. ❌ Compliance checking - Kiểm tra tuân thủ
10. ❌ Reporting & analytics - Báo cáo

---

## 💡 Đề Xuất Implementation

### Kiến Trúc Đề Xuất

```
InsuranceAdvisorAgent
├── Core Tools (đã có)
│   ├── Knowledge Base Query ✅
│   ├── Knowledge Graph Query ✅
│   └── Calculator ✅
│
├── Transactional Tools (cần bổ sung)
│   ├── Quote Calculation Tool
│   ├── Claim Processing Tools
│   ├── Policy Management Tools
│   └── Payment Processing Tool
│
├── Customer Tools (cần bổ sung)
│   ├── Customer Info Tool
│   └── Product Recommendation Tool
│
└── Integration Tools (cần bổ sung)
    ├── Document Generation Tool
    └── External API Tools
```

### Database Schema Cần Thiết

```sql
-- Products & Pricing
CREATE TABLE insurance_products (...);
CREATE TABLE pricing_rules (...);

-- Policies
CREATE TABLE policies (...);
CREATE TABLE policy_history (...);

-- Claims
CREATE TABLE claims (...);
CREATE TABLE claim_documents (...);

-- Customers
CREATE TABLE customers (...);
CREATE TABLE customer_interactions (...);

-- Payments
CREATE TABLE payments (...);
CREATE TABLE payment_transactions (...);
```

---

## 📚 Tài Liệu Tham Khảo

### Industry Standards
- [Insurance Chatbot Best Practices](https://example.com)
- [Insurance API Standards](https://example.com)

### Technical Resources
- Payment Gateway Integration: VNPay, MoMo docs
- Document Generation: ReportLab, WeasyPrint
- Multi-channel: Facebook Messenger API, Zalo API

---

**Next Steps:**
1. Review và approve roadmap
2. Thiết kế database schema
3. Implement Phase 1 tools
4. Testing và validation
5. Deploy và monitor



