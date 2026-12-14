# AI Query CNKLHD — Spec kiến trúc V1

**Phương án chờ chốt.** AI Query nằm trong KMS Portal. V1 hỗ trợ hỏi đáp tiếng Việt theo thread, bảng số liệu và ghi chú có nguồn, Question Bank và truy vấn có sẵn kèm biểu đồ đã cấu hình. [Kiến trúc chi tiết](ARCHITECTURE.md)

## 1. Kiến trúc đích

| Thành phần | Trách nhiệm |
|---|---|
| KMS Portal và Nginx | Dùng đăng nhập Portal, giao diện cùng origin và route `/api/v1/ai-query` về FastAPI |
| FastAPI | Xác thực và áp scope, điều phối lượt, tách từ khóa, dựng ngữ cảnh, gọi Planner hoặc chọn preset/cache. Backend giữ quyền biên dịch, thực thi và chốt kết quả |
| LLM | Nhận câu hiện tại, từ khóa đã tách, ngữ cảnh và catalog đã lọc. Trả kế hoạch có kiểu. Chọn model bằng profile cấu hình qua adapter |
| PostgreSQL app | Lưu lịch sử chung theo workspace, draft làm rõ theo người/thread, ngữ cảnh có mã dim, Question Bank và trace. Quyền thành viên, reviewer và trace được cấp riêng |
| PostgreSQL nghiệp vụ | Psycopg dùng DSN riêng, template có tham số và giao dịch chỉ đọc. Fact được đọc theo kỳ. Các nguồn chuyển tiếp chỉ được mở theo mapping đã duyệt |

## 2. Luồng chạy

~~~text
Portal → FastAPI xác thực và giữ lượt
  ├─ Truy vấn có sẵn → nạp kế hoạch đã duyệt
  └─ Chat → lấy ngữ cảnh → tách từ khóa → kiểm nguồn được hỗ trợ
       ├─ Question Bank hợp lệ → dùng kết quả đã duyệt
       ├─ Thiếu dữ kiện → lưu draft, bấm lựa chọn để gửi ngay
       ├─ Chủ đề chưa hỗ trợ → thông báo đúng chủ đề
       └─ Cần hiểu câu → Planner trả kế hoạch có kiểu
Kế hoạch → kiểm scope và mapping → Compiler → Reader chỉ đọc
          → tính/hiển thị kết quả → lưu context và trace → Portal
~~~

Backend cấp ngữ cảnh cho Planner. Chat lưu bộ lọc đã xác thực, mã dim, chỉ tiêu và kỳ để hỏi tiếp. Khi đủ dữ kiện từ nguồn đã duyệt, backend có thể đi thẳng đến Validator. Kết quả chỉ phát hành sau kiểm lại quyền và chốt lượt vào kho app.

## 3. Các ranh giới bắt buộc

| Ranh giới | Bất biến |
|---|---|
| Ánh xạ dữ liệu | `schema.json` là nguồn định danh vật lý. `unique-values.json` chứa mã dim cố định. `SourceBinding` ánh xạ field và scope, metric registry giữ công thức/grain, capability registry xác định tổ hợp được bật. Dữ liệu fact nằm ở nguồn nghiệp vụ. [Quy trình dựng mapping](SCHEMA.md#tạo-mapping-từ-dump-đến-registry) |
| Phân quyền và SQL | Backend xác thực và kiểm scope trên mọi đường đọc, kể cả history, cache, preset và trace. Compiler chỉ phát hành template đã duyệt. Reader cưỡng chế bằng role tối thiểu và giao dịch `READ ONLY` |
| Tính đúng của hội thoại | Giữ các dữ kiện đã xác thực khi hỏi bổ sung. Cache hit và preset bỏ qua Planner. Hỏi lại khi dữ kiện làm đổi kế hoạch, báo không hỗ trợ khi không có đường đọc phù hợp. `no_data` chỉ sau lần đọc hợp lệ |
| Tải và phục hồi | Dùng kho app chung giữa các replica. Timeout, quota, replay, readiness và rollback có cấu hình và tiêu chí đo. [Hạ tầng](ARCHITECTURE.md#3-hạ-tầng-và-vận-hành) |

## 4. Tài liệu tra cứu theo phần việc

| Cần thiết kế | Tài liệu |
|---|---|
| Nguồn, bảng/cột, mã, grain, kỳ và duyệt mapping | [Schema & mapping](SCHEMA.md) · [Từ điển cột](COLUMNS.md) |
| Thành phần, cấu hình, vòng đời, bộ nhớ và năng lực vận hành | [Architecture](ARCHITECTURE.md) · [Deployment](../archive/DEPLOYMENT.md) |
| Hành vi hội thoại, giao diện và preset | [Hỏi đáp](../archive/ANSWERING.md) · [Giao diện](../archive/UI-SPEC.md) |
| Planner, keyword, profile và nâng cấp model | [Hợp đồng model](../archive/MODEL.md) · [Vận hành model](../archive/MODEL-OPERATIONS.md) |
| HTTP, điểm chặn, trace và nghiệm thu | [API và bộ ca nghiệm thu](../archive/API-AND-TESTS.md) · [SQL chỉ đọc và trace](../archive/SQL-POLICY.md) |

## 5. Các quyết định cần chốt

Chủ dự án xác nhận nguồn/chỉ tiêu được bật, mapping nghiệp vụ và scope, quyền reader/reviewer/trace, chính sách gửi và lưu dữ liệu của model, topology, SLO và thời hạn audit. Giá trị production xác nhận bằng số đo và kiểm quyền trên môi trường đích. Các đề xuất hành vi còn mở nằm trong [hồ sơ rà soát](../archive/DESIGN-REVIEW.md#5-hành-vi-cần-chốt-sau-khi-rà-spec).
