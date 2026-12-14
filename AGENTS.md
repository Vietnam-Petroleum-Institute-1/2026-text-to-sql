# Làm việc với CNKLHD Text-to-SQL

- Đọc `SESSION.md` và `docs/SPEC.md` để nắm kiến trúc và các ranh giới. Dùng `docs/ARCHITECTURE.md` cho cấu hình/vận hành, `docs/SCHEMA.md` cho mapping, và các hợp đồng chuyên đề được dẫn tại mục 4 của Spec.
- `demo/` là bản chạy local gồm chat tiếng Việt, Planner OpenRouter hoặc fixture, SQL chỉ đọc và lịch sử SQLite riêng. Phương án tích hợp Portal xét theo mục 5 của Spec.
- Chỉ bắt đầu Analyze → Plan → Task → Implement sau khi chủ dự án chốt mục 5 của `docs/SPEC.md` và giao bước tiếp theo.
- Lấy tên vật lý từ `docs/notebook/data/schema.json`. Dim/fact dùng tên sau chuẩn hóa. Hai view QTKS có hợp đồng tên cột riêng.
- Chỉ lưu giá trị cố định của dim phân loại trong `docs/notebook/data/unique-values.json`. Tra fact theo kỳ qua `dim_ngay."NGAY_GIO"`. Dùng `YYYY-MM-DD` ở biên API và phân biệt khóa `NG_YYYYMMDD`. Lưu thống kê độ phủ trong `docs/snapshot-audit.json`.
- Khi thiết kế thêm nguồn hoặc chỉ tiêu, dựng `SourceBinding`, `MetricDefinition` và mức khả dụng từ bảng quy trình và ví dụ trong `docs/SCHEMA.md`. Agent tự đối chiếu cột, FK, kiểu, mã dim, bản ghi trùng và phép thử fixture. Công thức nghiệp vụ, ngoại lệ và mapping scope chưa được duyệt giữ tắt trong registry runtime.
- **Khi kết thúc mỗi lượt công việc trong thư mục này, tự cập nhật các file `.md` liên quan và thêm một mục vào `SESSION.md` trước khi bàn giao.** Ghi ngày, phần hoàn thành, tệp bị ảnh hưởng, cách kiểm chứng, việc còn mở và quyết định cần theo dõi. Áp dụng cả khi công việc chỉ sửa tài liệu hoặc đang bị chặn. Đánh dấu đúng trạng thái hiện có và thiết kế đích.
- Khi đổi schema, nguồn, quy tắc ngày, prompt, model, API, quyền hoặc metric, đối chiếu `README.md` và các tài liệu liên quan. Mô tả cột chỉnh tại `scripts/catalog_metadata.py`, sau đó sinh lại `docs/COLUMNS.md` và các danh mục JSON từ cùng một dump.
- Khảo sát dump bằng `pg_restore` xuất ra luồng đọc. Chạy ca cần DDL/DML trên database thử nghiệm cách ly.
- Tích hợp auth của Portal, dùng lịch sử chung theo workspace và lấy ngữ cảnh theo thread. Giữ đường đọc qua kế hoạch có kiểu, compiler đóng trong FastAPI, pool chuyên biệt và giao dịch `READ ONLY`. Khi đổi dạng hiển thị hoặc cách diễn giải, đồng bộ hợp đồng trả kết quả và quy tắc dẫn bằng chứng. Thêm nguồn hoặc phép tính cùng quy tắc nghiệp vụ và ca test tương ứng.
- Khi đổi bộ nhớ hoặc quyền, đồng bộ cấu trúc lưu trữ và ranh giới trong `docs/ARCHITECTURE.md` với hợp đồng và điều kiện nghiệm thu trong `archive/API-AND-TESTS.md`. Kiểm tra phạm vi hiện tại trước khi dùng lịch sử, replay, Question Bank hoặc trả kết quả.
- Khi đổi luồng hỏi đáp hoặc đường đọc, đối chiếu ca hồi quy trong `archive/API-AND-TESTS.md`. Kiểm tra phản hồi làm rõ có khôi phục draft, resolver dùng đúng binding, và trace/preset giữ cùng quy tắc chỉ đọc.
