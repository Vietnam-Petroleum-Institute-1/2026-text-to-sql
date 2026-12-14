# CNKLHD AI Query

| Tài liệu | Nội dung |
|---|---|
| [Spec kiến trúc V1](docs/SPEC.md) | Ranh giới, luồng chính, thành phần và đường dẫn đến hợp đồng chuyên đề |
| [Kiến trúc V1](docs/ARCHITECTURE.md) | Sơ đồ Portal–FastAPI–DB–model, cấu trúc bộ nhớ, kiểm soát bảo mật, cấu hình, phân tải, deadline và phục hồi |
| [Schema và mapping](docs/SCHEMA.md) | Hướng dẫn agent dựng binding và registry, chọn cột/mã dim, kiểm kỳ và scope, hợp nhất nguồn cũ |
| [Từ điển cột](docs/COLUMNS.md) | Tra ý nghĩa, kiểu, NULL và khóa của từng cột |
| [Nhật ký bàn giao](SESSION.md) | Các thay đổi, xác minh đã thực hiện và việc còn mở |

**Trạng thái:** Demo local chạy trong repo. Bản tích hợp Portal chờ chốt mục 5 của Spec. Các hợp đồng chuyên đề đã dẫn trực tiếp trong Spec nằm tại [archive/](archive/).

## Chạy demo

Lần đầu, từ thư mục `text-to-sql`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m unittest tests.smoke_test
python -m demo
```

Mở `http://127.0.0.1:8765`. Hỏi bằng tiếng Việt, xem câu trả lời và bảng, rồi hỏi tiếp trong cùng đoạn chat. Dòng log phải có `Planner OpenRouter, thứ tự: openrouter/free` khi `.env` đã có key.

Tắt demo trong terminal đang chạy bằng `Ctrl+C`. Nếu terminal đó không còn, tắt tiến trình đang giữ cổng 8765 rồi chạy lại:

```powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue |
  ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }
cd D:\VPI_Projects\CNKLHD\text-to-sql
.\.venv\Scripts\Activate.ps1
python -m unittest tests.smoke_test
python -m demo
```

Nếu chưa có `AI_QUERY_SOURCE_DSN`, demo đọc fixture sản lượng Urê Đạm Cà Mau tháng 6/2026 và ghi lịch sử vào SQLite riêng. Nếu chưa có `OPENROUTER_API_KEY`, planner cục bộ xử lý các câu mẫu. Khi có key, planner gọi OpenRouter. Mặc định chỉ dùng `openrouter/free`. Muốn thêm model thì sửa `AI_QUERY_MODELS` trong `.env`, các id cách nhau bằng dấu phẩy.

Khi chỉ có file dump, khôi phục vào database cách ly rồi dán DSN reader vào `.env`:

```powershell
python -m demo restore
python -m demo
```

`AI_QUERY_DUMP_PATH` trỏ tới dump. `AI_QUERY_ADMIN_DSN` là kết nối quản trị trên máy local, dùng một lần để tạo database và role chỉ đọc. Demo từ chối DSN không đạt kiểm tra role đọc.

## Giá trị nào đưa cho LLM

Notebook nạp [schema JSON](docs/notebook/data/schema.json) và [danh mục dim cố định](docs/notebook/data/unique-values.json) từ cùng bản dump. Dùng FK để nối cột lọc fact với dim tương ứng. Fact đọc trực tiếp theo `from`/`to`, qua `dim_ngay."NGAY_GIO"`. [Đối soát dump](docs/snapshot-audit.json) dành cho người kiểm dữ liệu và CI.

## Tái tạo danh mục từ dump

Chạy từ thư mục `text-to-sql` với Python và `pg_restore` tương thích định dạng dump. Lệnh xuất dữ liệu từ tệp vào các danh mục local, không kết nối đến PostgreSQL.

```powershell
$catalogOutput = Join-Path $env:TEMP 'cnklhd-catalog'
python scripts/profile_dump.py $dumpPath `
  --pg-restore 'C:/Program Files/PostgreSQL/18/bin/pg_restore.exe' --output $catalogOutput
Copy-Item "$catalogOutput/schema.json", "$catalogOutput/unique-values.json" -Destination 'docs/notebook/data'
Copy-Item "$catalogOutput/snapshot-audit.json", "$catalogOutput/COLUMNS.md" -Destination 'docs'
```

Đặt `$dumpPath` trỏ tới bản dump dùng để cập nhật. Chỉnh mô tả nghiệp vụ tại `scripts/catalog_metadata.py` rồi tạo lại cả gói. Duy trì cùng SHA-256 giữa `schema.json`, `unique-values.json` và `snapshot-audit.json`. Kiểm tra tên cột, FK, định dạng ngày và độ phủ trước khi dùng gói mới.

