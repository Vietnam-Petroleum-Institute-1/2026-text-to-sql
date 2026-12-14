# Chính sách SQL chỉ đọc bắt buộc

**Bất biến của hệ thống.** Mọi truy vấn nghiệp vụ đi qua `ReadQueryService` trong `ai_service/ai_query/` của FastAPI. LLM chỉ trả quyết định nghiệp vụ có kiểu. Compiler phát hành SQL từ mã nguồn của release rồi Reader thực thi bằng pool chuyên biệt chỉ đọc của `dbtest`.

## 1. Chặn ở API và validator

| Lớp | Quy tắc cưỡng chế |
|---|---|
| HTTP | DTO chỉ cho phép trường công bố trong [SPEC](../docs/SPEC.md). Trường `sql`, `query_text`, `expression`, `function`, `join`, `order_by` hoặc trường lạ bị trả `400` ở biên. Câu hỏi là chuỗi dữ liệu, kể cả khi nội dung chứa cú pháp SQL |
| Planner response | Kiểm tra đúng phiên bản hợp đồng, Pydantic v2 strict và `extra=forbid` ở mọi cấp. Không ép kiểu, tự thêm mặc định hoặc tự bỏ trường lạ trong quá trình validate. Kế hoạch sai trả `PLAN_INVALID`, Reader không được gọi |
| PlanValidator | Giải mã `source_key`, `metric_id`, cột, mã dim và ngày qua catalog. Chỉ nhận tập thao tác khai báo, kiểm tra các hạn mức và scope bằng dữ liệu máy chủ. Từ chối quyền thiếu hoặc tổ hợp không được hỗ trợ trước khi compile |
| Policy scope | Workspace dùng chung vẫn có allowlist nguồn và scope đơn vị. Fact phải có điều kiện phạm vi do server đặt. Với bảng chuyển tiếp, dùng ánh xạ từ đơn vị được cấp phép sang nhãn nguồn. Nguồn thiếu ánh xạ được ẩn khỏi phạm vi đó. Bộ lọc người dùng có thể thu hẹp phạm vi |

Code dùng mặc định từ chối với bảng, trường, loại truy vấn, hàm và biểu thức ngoài catalog hoặc template. Từ khóa SQL trong câu hỏi không quyết định truy vấn được phép. Thông báo `clarify` hoặc `reject` của LLM là hành vi hội thoại và không giữ vai trò kiểm tra quyền.

| Nhóm nguồn | Ánh xạ scope bắt buộc trước khi bật |
|---|---|
| Fact và `dim_don_vi` | Scope server giới hạn `ID_DON_VI`. Dim khác chỉ công bố mã/nhãn đã duyệt dùng chung hoặc đã lọc theo chính sách. Quan hệ nối chỉ dùng FK có trong catalog |
| `report_products`, `report_capacity`, `report_notes`, `bao_cao_san_luong_ton_kho` | Dùng bảng ánh xạ đã duyệt từ mã đơn vị sang cột nhãn thật của từng bảng, ví dụ `factory` hoặc `nha_may`. Nhãn ngoài mapping hoặc mơ hồ bị loại. Số liệu và ghi chú áp cùng phạm vi đã xác thực |
| `reports` | Chỉ mở khi đường liên kết `report_code` có thể chứng minh dòng báo cáo thuộc scope và metadata được phép công bố. Văn bản báo cáo gộp nhiều đơn vị cần kiểm quyền toàn bộ phạm vi liên quan |
| `qtks_monthly_plan`, `qtks_plan_indicator` | Lọc qua `indicator_id → qtks_plan_indicator.id` và ánh xạ `unit_code` được duyệt. Chỉ mở cột cho phép trong Spec |

Nguồn chưa có ánh xạ hoặc quy tắc chưa được xác nhận có thể dùng fixture kiểm thử, nhưng giữ tắt trên môi trường thật. Đối chiếu nhãn/cột theo [từ điển](../docs/COLUMNS.md) thay vì suy ra từ tên trường gần giống. Với `records`, cố định thứ tự ngày và PK hoặc tie-break do catalog khai báo. Chỉ tiêu tổng hợp chạy theo registry có công thức và ca đối soát. [Nguồn và grain](../docs/SCHEMA.md) · [Quy tắc chỉ tiêu](../docs/SCHEMA.md#tính-chỉ-tiêu-và-xác-nhận-độ-phủ)

## 2. Compiler và biên Reader

```text
PlanDecision → PlanValidator → ValidatedPlan → QueryCompiler → Reader
                                      ├─ bảng/cột từ mã enum máy chủ
                                      ├─ template và join từ Registry của release
                                      └─ ngày, mã và scope → mảng tham số bind
```

1. Public service của module nhận `ValidatedPlan` và `AccessContext`. Hàm chạy câu lệnh của Reader nằm nội bộ. Không export hàm nhận SQL string hoặc pool cho controller, planner, module khác hoặc công cụ quản trị.
2. `records` dùng các mảnh cấu trúc đóng cho `SELECT`, `FROM`, join FK lịch, phép bằng hoặc `IS NULL`, điều kiện ngày/scope, sort cố định và limit. `metric` dùng template immutable đăng ký trong mã backend. `template_id` lấy từ registry của backend, không nhận từ client hay planner. Mọi identifier map từ bảng/cột có sẵn và được quote chuẩn. Mốc lịch lọc bằng khoảng nửa mở, tham số `date`.
3. Dùng `%s` của Psycopg 3 và truyền tham số riêng khi gọi `execute` cho toàn bộ ngày, mã, nhãn, scope và giới hạn. Identifier lấy từ catalog đã duyệt. Template, compiler và tham số được tạo trong backend. Template không nhận fragment SQL từ request, model, kết quả truy vấn, cấu hình động hoặc câu trả lời đã lưu. Cấu hình deploy chỉ bật/tắt registry. [Tham số hóa bằng Psycopg 3](https://www.psycopg.org/psycopg3/docs/basic/params.html)
4. Tách một câu đọc cho số liệu và tối đa một câu đọc cho ghi chú. Mỗi câu có giới hạn, ưu tiên cast/định dạng ở lớp kết quả. Reader tự đóng giao dịch ở mọi nhánh. Lỗi rollback dẫn đến loại kết nối khỏi pool.

## 3. Phạm vi câu lệnh và kiểm tra độc lập

| Nhóm | Chính sách đối với câu nghiệp vụ |
|---|---|
| Được phát hành | Một câu `SELECT` trên quan hệ đã cấp phép. CTE, join, hàm và biểu thức chỉ dùng theo template cố định đã kiểm duyệt. Hàm chỉ dùng built-in `pg_catalog` cần thiết và đã liệt kê theo template |
| Chặn sửa dữ liệu | `INSERT`, `UPDATE`, `DELETE`, `MERGE`, `TRUNCATE`, thao tác sửa nằm trong CTE và `SELECT INTO` |
| Chặn thao tác quyền và schema | `CREATE`, `ALTER`, `DROP`, `GRANT`, `REVOKE`, lệnh thay đổi role, session hoặc tham số DB từ đầu vào |
| Chặn thực thi hoặc xuất dữ liệu ngoài vòng đọc | `CALL`, `DO`, `COPY`, `PREPARE`, `EXECUTE`, `EXPLAIN ANALYZE`, batch nhiều câu, khóa hàng bằng truy vấn đọc |
| Chặn truy cập ngoài catalog | Quan hệ hệ thống qua luồng nghiệp vụ, bảng tạm, sequence, foreign table, view chưa duyệt, hàm tự định nghĩa, hàm có tác dụng phụ hoặc gọi hệ ngoài |

CI trích các biến thể SQL từ compiler, xuất placeholder đã định danh dưới dạng `$1`, `$2`, … để parser PostgreSQL đọc. Runtime vẫn dùng `%s` với Psycopg. Dùng `pglast` trong môi trường test Python đã chốt phiên bản, hoặc parser PostgreSQL tương đương đã được duyệt. Walker yêu cầu đúng một `SelectStmt`, kiểm tra đệ quy CTE/subquery, bảng, function, `intoClause`, locking clause và số placeholder. Khai báo danh sách quan hệ và hàm cho từng template. Biến thể không phân tích được hoặc sai chính sách làm fail build. AST là kiểm chứng độc lập cho đầu ra của compiler. Backend runtime vẫn chỉ nhận `ValidatedPlan` và compile theo cấu trúc đã khóa. [Cây cú pháp PostgreSQL với pglast](https://pglast.readthedocs.io/en/v7/)

## 4. PostgreSQL cưỡng chế quyền đọc

| Kiểm soát | Yêu cầu phát hành |
|---|---|
| Danh tính | DSN riêng cho role đăng nhập AI Query, kết nối TLS theo chính sách máy chủ. Không là chủ object, không superuser, không `CREATEDB`, `CREATEROLE`, `BYPASSRLS`, replication, không thể chuyển sang role ghi |
| Quyền hiệu lực | `CONNECT`, `USAGE` schema cần thiết và `SELECT` đúng quan hệ/cột. Không quyền ghi, tạo object/tạm, quyền sequence hoặc chạy hàm ứng dụng. Kiểm tra cấp trực tiếp, membership và quyền qua `PUBLIC`. Vì `PUBLIC` có thể cấp `TEMP` hoặc `EXECUTE` mặc định, DBA cần kiểm tra trên endpoint đích và xử lý theo phạm vi ảnh hưởng. Readiness fail khi điều kiện quyền hiệu lực không đạt |
| Phiên truy vấn | `default_transaction_read_only` bật cho role. Reader mở transaction `REPEATABLE READ READ ONLY`, dùng cùng một kết nối của `AsyncConnectionPool`, đặt `search_path=pg_catalog`, `statement_timeout=5s`, `lock_timeout=1s` và timeout idle trong giao dịch. Pool này dành riêng cho các truy vấn chỉ đọc AI Query |
| Số lượng kết quả | Pool riêng khởi điểm tối đa 4 kết nối/replica, deadline chờ pool và statement bắt buộc. Một lượt tối đa một câu số liệu và một câu ghi chú. Mẫu đọc hàng giới hạn `limit + 1`. Kết quả ghi chú giới hạn 21 hàng để phát hiện cắt ở 20, tối đa 1.600 ký tự mỗi trường văn bản công bố. Dừng khi mất kết nối hoặc lỗi bất kỳ câu nào |
| Kiểm tra khởi động | Kiểm tra role hiện hành, quyền hiệu lực, schema/cột/kiểu và các template cần thiết bằng preflight chỉ đọc. Không tự sửa GRANT hoặc DDL trong app. Tính năng giữ trạng thái chưa sẵn sàng nếu cấu hình sai |

`READ ONLY` và `default_transaction_read_only` là lớp cưỡng chế trên DB, đi cùng quyền tối thiểu và compiler đóng. PostgreSQL có quyền mặc định và ngoại lệ liên quan bảng tạm, vì vậy dùng các lớp bảo vệ cùng nhau. [Giao dịch chỉ đọc PostgreSQL 17](https://www.postgresql.org/docs/17/sql-set-transaction.html) · [Quyền PostgreSQL 17](https://www.postgresql.org/docs/17/ddl-priv.html) · [Quản lý giao dịch qua Psycopg 3](https://www.psycopg.org/psycopg3/docs/basic/transactions.html)

Yêu cầu ghi qua API hoặc kế hoạch được chặn trước Reader. `clarify` và `reject` trả `200` và không chạy SQL nghiệp vụ. API trả `502 PLAN_INVALID` khi giải mã hoặc xác thực kế hoạch thất bại. Lỗi kết nối hoặc schema nguồn trả `503`. Quá deadline trả `504`. Kết quả `no_data` chỉ sau lần đọc thành công. [Bảng mã lỗi](API-AND-TESTS.md#phản-hồi-và-mã-lỗi)

## 5. Ca kiểm thử bắt buộc cho agent triển khai

| Lớp test | Điều kiện pass |
|---|---|
| API/Plan | Trường ngoài hợp đồng, loại thao tác ghi, bảng/cột lạ, phép gọi hàm tự do và phạm vi sai đều bị chặn. Mock Reader ghi nhận 0 lần gọi |
| Compiler/AST | Mỗi mẫu hợp lệ có đúng tham số và đúng quan hệ. Fixture với các nhóm bị cấm trong bảng chính sách bị checker từ chối, kể cả nhánh lồng trong cây cú pháp |
| PostgreSQL cách ly | Role reader đọc được nguồn đã cấp và giao dịch báo `read_only=on`. Role không thể thêm/sửa/xóa, tạo đối tượng hoặc đọc nguồn bị loại với dữ liệu giả. Hai câu của một lượt chạy cùng client |
| Giới hạn và lỗi | Hết deadline, pool cạn, mất kết nối hoặc lỗi câu ghi chú kết thúc lượt, rollback và không trả số liệu một phần. `no_data` chỉ dùng sau truy vấn thành công |
| Hồi quy quyền | Lịch sử, Question Bank, metric và đường đọc hàng áp cùng scope. Đổi quyền vô hiệu hóa cache cũ. Người dùng không nhận được SQL nội bộ, SQLSTATE, credential hoặc chi tiết hệ thống trong lỗi HTTP |

## 6. Truy vết câu SQL

```text
Plan hợp lệ → Compiler sinh BoundQuery(template_id, sql, params)
  → ghi trace với SQL còn placeholder → Reader dùng chính BoundQuery đó
  → cập nhật trạng thái, thời lượng và số dòng → chốt lượt
```

| Mức | Nội dung |
|---|---|
| Theo lượt | `turn_id`, `request_id`, `route=planner/preset/question_bank/clarification/rejected`, phiên bản release/binding/catalog/dataset/model. Ghi `no_sql_reason` cho cache hit, làm rõ, ngoài phạm vi hoặc kế hoạch bị chặn. `statement_count` đếm số câu đã chuyển Reader |
| Theo câu | Số thứ tự, `template_id`, `sql_shape` còn placeholder, SHA-256 của SQL compiler đã phát hành, kiểu/số tham số, thời điểm, thời lượng, row count và `outcome`. Giá trị bind giữ trong `BoundQuery` lúc chạy và ẩn trong trace. Gồm trạng thái chưa gửi, đã gửi, thành công, lỗi, hủy hoặc chưa xác định khi worker mất kết nối |
| Truy cập | Chat và log thường chỉ có ID đối soát, route, thời gian và mã lỗi đã lọc. Endpoint trace dùng quyền riêng `ai_query.trace.read`, kiểm scope trước khi trả và ghi audit thao tác xem. Chỉ operator có quyền thấy SQL placeholder. Dọn cùng lượt, sao lưu theo kho app. Không có chức năng chạy lại SQL từ trace |

Ghi trace trước khi chuyển câu cho Reader. Nếu không ghi được bản ghi, trả `503 STATE_UNAVAILABLE` và dừng. Khi finalize, cập nhật trace và kết quả theo cùng điều kiện giữ lượt. Nếu mất worker sau khi gửi, reaper ghi outcome chưa xác định, replay trả trạng thái đã lưu. Log và API không chứa bind values, SQLSTATE gốc, DSN, token, prompt hay dòng dữ liệu. Khóa thiết kế này áp dụng cho cả truy vấn chat và preset.

**Cải thiện chất lượng truy vấn.** Dùng trace để gom theo `template_id`, phiên bản và hash, đối chiếu với kế hoạch/ngữ cảnh chuẩn và số kỳ vọng của fixture. Ưu tiên sửa mapping/registry hoặc template chậm, sau đó chạy AST, fixture số liệu và kiểm độ trễ trên staging. Planner vẫn sinh kế hoạch có kiểu. Thay đổi cấu trúc SQL đi qua review backend. [Ca nghiệm thu](API-AND-TESTS.md#hồi-quy-hành-vi-từ-demo)
