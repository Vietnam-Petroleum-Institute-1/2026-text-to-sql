# Đặc tả giao diện AI Query V1

Tài liệu chi tiết được dùng cùng Spec. Điểm vào là `/ai-query`, dùng Vue/Vite, HTTP client và thành phần Portal. `?thread=<thread_id>` mở lại hội thoại. [Spec](../docs/SPEC.md) · [Hợp đồng API và kiểm thử](API-AND-TESTS.md)

```text
AI Query  ·  Lịch sử chung của CNKLHD
┌───────────────────┬────────────────────────────────────┐
│ Đoạn chat mới     │ Chat | Số liệu nhanh               │
│ Tìm/tra thread    │ Câu hỏi · người gửi · giờ           │
│ Danh sách gần đây │ Trả lời → phạm vi → bảng → ghi chú │
│ Tải thêm          │ Bước tiếp theo nếu cần xác nhận    │
│ Question Bank (*) │ [Tự hiểu | Câu mới | Hỏi tiếp] [Gửi]│
└───────────────────┴────────────────────────────────────┘
 (*) Chỉ reviewer
```

`Tìm/tra thread` ở V1 là duyệt danh sách và tải thêm theo cursor. Khi có tìm kiếm phía giao diện, phạm vi chỉ là trang đã tải và có nhãn rõ. Desktop dùng danh sách bên trái khoảng 280 px và vùng chat co giãn. Dưới 768 px, danh sách thành drawer, vùng chat chiếm chiều ngang, bảng cuộn ngang trong vùng kết quả. Giữ ô nhập phía cuối vùng chat và dùng thành phần Portal. Giữ nhãn chia sẻ cạnh ô nhập thay vì ẩn trong tooltip.

## Luồng và trạng thái

| Tình huống | Hiển thị và hành động |
|---|---|
| Mở tính năng | Kiểm `GET /capabilities` sau xác thực Portal. Với `404` hoặc thiếu quyền, ẩn menu. Nếu mở đường dẫn trực tiếp, hiển thị thông báo phù hợp. Với `200`, lấy trang thread đầu, đọc `thread_id` từ URL nếu có |
| Thread mới | Tạo từ nút **Đoạn chat mới**, mặc định `auto`. Nút **Câu mới** ép `standalone`. Nút **Hỏi tiếp** trên lượt trước gửi `follow_up` cùng `base_turn_id`. Đổi thread dừng poll và xóa tham chiếu làm rõ của thread trước khỏi composer |
| Gửi câu hỏi | Giữ draft và tạo `Idempotency-Key` cho đúng lần gửi. Gửi `expected_revision` đang thấy và `X-CSRF-Token`. Hiện một dòng đang xử lý, khóa gửi thêm trong thread đang bận. Composer từ chối chuỗi chỉ có khoảng trắng |
| Phản hồi hoặc mất kết nối | Khi có `turn_id`, đọc trạng thái qua GET. Nếu mất kết nối trước lúc có ID, replay cùng body/key. Khi nhận `202`, poll sau 1, 2 rồi từng 4 giây, dừng khi terminal, rời trang hoặc đạt deadline client 45 giây. Giữ trạng thái có thể mở lại |
| `REVISION_CONFLICT` hoặc `THREAD_BUSY` | Làm mới thread/revision, giữ draft. Cho người dùng đọc lượt mới trước khi gửi lại. Lần gửi nội dung/revision mới dùng key mới |
| `clarify` | Hiện mục đích làm rõ và một trường, dùng nhãn như **nhà máy**. Click nút gửi `clarification_id` + `option_id` ngay và hiện lựa chọn trong lượt đang gửi. Giữ nội dung đang gõ. Khi gõ phản hồi và bấm gửi, dùng `answer_text` với ID đang mở. **Câu mới** thoát luồng làm rõ |
| Click lặp hoặc nút cũ | Khóa nút khi đang gửi. Retry mạng dùng đúng key và payload. Với `CLARIFICATION_STALE`, tải lại thread và vô hiệu nút cũ. Chỉ hiện lựa chọn đang mở của người đăng nhập. Thành viên khác thấy câu hỏi công khai theo scope, không thao tác trả lời bằng nút của người hỏi |
| `reject`, `no_data`, `error` | `unsupported_subject` báo chưa hỗ trợ đúng chủ đề. `clarification_unresolved` gợi ý viết lại. `no_data` nêu phạm vi vừa tra. Lỗi nguồn hiện `request_id` và nút thử lại theo `retryable`. Giữ kỳ và đơn vị trên kết quả rỗng |
| Reviewer | Hành động duyệt chỉ hiện trên lượt đủ điều kiện. Cho nhập TTL 1–24 giờ, mặc định 4 giờ, và ghi chú. Trang Question Bank dùng danh sách từ API. Xác nhận khi thu hồi và làm mới danh sách sau phản hồi |

## Quy tắc hiển thị kết quả

- Hiện theo thứ tự `message` → kỳ/nhà máy/kịch bản/đơn vị/độ phủ → bảng → ghi chú → `next_step`. `origin=question_bank` thêm nhãn **Đã duyệt**. Ngày hiển thị theo `Asia/Ho_Chi_Minh`, số định dạng `vi-VN`. Giữ giá trị decimal trong dữ liệu dưới dạng chuỗi để tránh làm sai số trước khi hiển thị.
- `records` dùng `columns[]` làm thứ tự và nhãn, `rows[]` làm dữ liệu. Nếu `truncated`, hiện số dòng đang thấy và thông báo chỉ hiển thị trong giới hạn. Với metric, cột gồm nhà máy, kỳ hiện tại, kỳ gốc, chênh lệch, %, độ phủ. Lũy kế nằm ở nhóm riêng. Kỳ thiếu hiện ví dụ **179/181 ngày · Tạm tính**. `null` hiển thị **—** kèm lý do khi có, 0 hiển thị **0**.
- Ghi chú có nhà máy, ngày và tham chiếu `report_code` / `code_id`. Nếu thiếu căn cứ giải thích, vẫn hiện kết quả số và thông báo ngắn. Render văn bản dưới dạng text. Biểu đồ chỉ dùng cấu hình có kiểu từ preset. Xuất dữ liệu nằm ngoài V1.
- Nút gửi, chọn thread và mở ghi chú dùng được bằng bàn phím. Điều hướng focus khi đổi thread. Dùng nhãn chữ cho lỗi, thiếu dữ liệu và đang chạy. Thông báo trạng thái có vùng live phù hợp và bảng có tiêu đề/caption.
- Nếu phiên hết hạn, chuyển theo luồng đăng nhập Portal và giữ draft trong phiên UI nếu phù hợp. Nếu quyền bị thu hồi hoặc thread trả `404`, gỡ kết quả thread đang xem khỏi UI rồi quay về danh sách/trạng thái ngoài quyền. Khi rời trang, dừng poll. Lượt đã được backend giữ vẫn có thể truy hồi khi mở lại với quyền hợp lệ.

UI được xây từ payload fixture trước khi nối backend. Dùng các fixture cho thành công số, `partial`, `no_data`, `clarify`, lỗi, replay và mục duyệt. Nghiệm thu ở desktop và màn hẹp theo `U01–U04`. [Logic trả lời chi tiết](ANSWERING.md)

## Truy vấn thường dùng

| Trạng thái hoặc thao tác | Hành vi |
|---|---|
| Mở **Số liệu nhanh** | Hiện câu hỏi thường dùng từ `GET /saved-queries`, tên chỉ tiêu, kỳ mặc định và đơn vị nếu có. Nút **Xem số liệu** chạy thẳng với mặc định của thẻ hoặc tham số đã chọn |
| Kết quả | Giữ kết quả trong thread. Giao diện ECharts chọn `bar` cho các kỳ rời rạc và `line` cho chuỗi thời gian theo config preset. Trục, nhãn và bảng lấy cùng payload; không nhận HTML, JavaScript hoặc tùy chọn biểu đồ tùy ý |
| Thiếu số hoặc không còn quyền | Giá trị `null` tạo khoảng trống. Kỳ tạm tính có nhãn/độ phủ. Nếu `no_data`, giữ bộ lọc đã tra, bỏ biểu đồ rỗng. Nếu mất quyền, xóa thẻ/kết quả khỏi màn đang mở |
| Fixture mẫu | Hai thẻ **Sản lượng tháng và cùng kỳ** và **Lũy kế đến tháng** dùng Urê Cà Mau tháng 6/2026 để kiểm cùng số với chat. Danh sách Portal lấy từ registry môi trường |
