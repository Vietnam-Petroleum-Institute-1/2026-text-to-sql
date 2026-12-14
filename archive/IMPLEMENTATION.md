# Bản nháp bàn giao triển khai cho agent

**09/12/2026 · Bản nháp cũ, chưa duyệt.** Giữ để đối chiếu. Các bước và mục chia việc bên dưới chưa được giao. Trong giai đoạn hiện tại, dùng [Hồ sơ chốt thiết kế](DESIGN-REVIEW.md), [Spec](../docs/SPEC.md) và [Architecture](../docs/ARCHITECTURE.md). Plan và task sẽ được lập sau khi chủ dự án chốt phương án và yêu cầu agent phân tích checkout.

## Đánh giá mức sẵn sàng

| Bước | Spec trước khi rà soát | Điều kiện bàn giao sau rà soát |
|---|---|---|
| Analyze | Đủ xác định phạm vi V1, quyền, các nguồn và biên SQL | Đối chiếu repository thật, lấy điểm tích hợp, danh sách còn thiếu và phân loại rủi ro. Tách `/ask` tham chiếu cũ khỏi API đích |
| Plan | Có sơ đồ và thứ tự chung. Thiếu hợp đồng chi tiết giữa UI/backend, trạng thái đồng thời và cách kiểm chứng hạ tầng hai replica | Dùng danh sách task và dependency dưới đây. Chốt payload, migration, nguồn truy vấn và ngân sách trước khi ghép UI/live source |
| Task | Chưa đủ tiêu chí hoàn thành có thể kiểm tra cho từng luồng | Mỗi task gắn mã ca test, đầu ra và dependency. Chạy bằng fixture/stub đến khi hạ tầng và quyền thật có sẵn |
| Implement | Chưa đủ để ghép độc lập và bật production | Bộ tài liệu đủ để bắt đầu nhánh dev/staging cách ly. Đóng các việc có thể chứng minh bằng test. Production chỉ bật sau xác nhận nghiệp vụ, quyền, provider và capacity đã đo |

### Bằng chứng từ workspace

- Repository đích là `cnklhd-kms-portal/cnklhd-kms-portal/`. `frontend/src/router/index.ts` và `frontend/src/api/client.ts` là điểm tích hợp. HTTP client Portal gửi cookie. `backend/src/modules/auth/auth.controller.ts` có tuyến `me` dùng JWT guard.
- `ai_service/pyproject.toml` và `uv.lock` đã có FastAPI, Pydantic, LangChain. Chưa thấy module `ai_service/ai_query/` trong checkout khi rà. Kiểm tra và bổ sung dependency còn thiếu trong lockfile đích khi thực hiện task. `text-to-sql/src/` chỉ dùng làm nguồn đối chiếu logic thử nghiệm, không phải entry point của Portal.
- Nginx hiện định tuyến `/api/` sang backend và `/ai-service/` sang FastAPI. AI Query cần tuyến riêng. Compose hiện có tên container cố định, mapping cổng host và dịch vụ AI còn tải tài nguyên cho các chức năng khác. Không coi stack hiện tại là cấu hình nhiều replica đã nghiệm thu. [Chi tiết triển khai](DEPLOYMENT.md)

## Quy trình agent

1. **Analyze.** Đọc các chỉ dẫn trong repo đích. Kiểm tra module, route, lockfile, DDL, API auth thật trên mã và môi trường được phép. Ghi vị trí file, phần đã tồn tại, thay đổi cần làm và các điểm cần xác thực trên staging. Dùng gói `schema.json`, `unique-values.json` từ cùng dump. Không khôi phục hoặc chạy migration vào DB nghiệp vụ.
2. **Plan.** Liệt kê task theo dependency, các file/contract tác động, fixture cần tạo, cách rollback và ca nghiệm thu. Cho UI chạy bằng payload fixture và backend bằng model giả song song. Kế hoạch không phụ thuộc vào secret hay dữ liệu production để hoàn thành phần dev.
3. **Task.** Mỗi task ghi `mục tiêu → dependency → file/đầu ra → ca nghiệm thu → trạng thái`. Dùng mã test trong [Hợp đồng và bộ test](API-AND-TESTS.md). Nếu luồng đã có, nhận diện phần có thể tái sử dụng và xác nhận bằng test trước khi sửa.
4. **Implement.** Làm theo lát cắt từng luồng. Chạy test gần phần vừa đổi, sau đó chạy bộ tích hợp của lát cắt. Bàn giao lệnh chạy, số liệu test, giới hạn đã xác minh và cập nhật `SESSION.md`. Tách trạng thái code hoàn tất, chạy staging và bật production.

Mẫu giao việc cho một agent mới:

> Đọc `AGENTS.md`, `SPEC.md`, `ARCHITECTURE.md` và tài liệu từng task. Phân tích checkout Portal đang có, lập kế hoạch T0–T6 và thực hiện từng task theo dependency. Khởi đầu với fixture và model stub. Mỗi task ghi đầu ra, ca pass/fail và điều kiện chưa xác minh. Chỉ dùng môi trường thật cho bước đã được duyệt. Cập nhật `SESSION.md` trước bàn giao.

| Task | Phụ thuộc | Đầu ra và điều kiện xong |
|---|---|---|
| T0 · Contract và fixture | — | DTO OpenAPI/Pydantic, schema Planner xuất có version, payload UI fixture, mã mẫu lỗi và DB PostgreSQL 17 cách ly. Kiểm tra sai field/kiểu và contract FE/BE khớp |
| T1 · Auth và app state | T0 | Router, `/auth/me` client, CSRF, workspace/membership, Alembic, thread, turn, idempotency và deadline/reaper. Test `A01–A04`, `C01–C04` |
| T2 · Catalog và Reader | T0 | `source_catalog`, `MetricRegistry`, compiler đóng, preflight role/DDL, pool riêng, AST và runtime permission fixture. Test `Q01–Q05` |
| T3 · Planner và adapter | T0, T2 cho kết nối end-to-end | Prompt, factory, model stub/thật ở staging, profiles/fallback, ghi revision và validation hai lớp. Test `M01–M04` |
| T4 · Kết quả và Bank | T1–T3 | Urê, records, độ phủ, ghi chú, `data_gaps`, `next_step`, cache/version, reviewer. Test `D01–D04`, `B01–B03` |
| T5 · UI Portal | T0 cho fixture, T1/T4 để ghép | Route, API client, chat chung, trạng thái, bảng, ghi chú và reviewer. Test `U01–U04` |
| T6 · Staging hai replica | T1–T5 | Cấu hình proxy, readiness, load test, kill/restore test, chuyển model và rollback. Test `L01–L04`. Bật thật chỉ sau các phê duyệt bên dưới |

## Rule chốt để agent tự làm

- **Nguồn được phép** là nguồn đã có trong catalog và có `scope binding` được chứng minh. Facts áp `ID_DON_VI` theo scope server. Với `dim_don_vi` chỉ trả mã trong scope. Dim phân loại khác chỉ phát mã/nhãn được duyệt dùng chung hoặc đã lọc theo policy. `report_*`, `reports`, `bao_cao_*` và `qtks_*` chỉ được bật sau khi ánh xạ nhà máy/đơn vị đã xác nhận. Ví dụ bảng con dùng nhãn `factory`, `reports` cần đường nối được duyệt, kế hoạch QTKS dùng `indicator_id` → indicator theo cơ sở policy. Nguồn chưa chứng minh mapping giữ trạng thái tắt. [Schema](../docs/SCHEMA.md) · [SQL policy](SQL-POLICY.md)
- **Grain và lựa chọn metric.** `records` đọc hàng, giữ null, giới hạn và thứ tự xác định. Không tự cộng các hàng. Câu hỏi tổng hợp đi `MetricRegistry` đã đăng ký. Urê V1 theo mẫu Urê thực tế, giữ quy ước đơn vị và kịch bản. Trong fixture so sánh tấn đến 3 chữ số thập phân và phần trăm hiển thị 2 chữ số. Phép tính và kiểm đủ kỳ thực hiện trước khi làm tròn. Báo `clarify` khi mốc đối chiếu thực sự còn thiếu. Cấu hình Phú Mỹ thiếu mã đơn vị mặc định tắt đến khi chủ dữ liệu duyệt.
- **Mặc định an toàn.** Source chưa duyệt, model chưa đạt readiness và Question Bank thiếu `dataset_version` giữ tắt theo phần liên quan. Dev/staging cách ly dùng hai người dùng fixture, nguồn giả lập và profile stub. Giao diện dùng component, định dạng và mẫu bố cục của Portal. Dùng mốc tải kiểm thử trong tài liệu triển khai làm gate staging, không suy ra khả năng production từ cấu hình mẫu.

| Cần xác nhận trước khi bật thật | Chủ trách nhiệm | Agent làm tiếp khi chưa có |
|---|---|---|
| Scope workspace, thành viên/reviewer, mapping nguồn chuyển tiếp và quy ước Phú Mỹ | Chủ nghiệp vụ và quản trị Portal | Dùng membership fixture, tắt nguồn/ngoại lệ chưa duyệt |
| Reader grants, `dbtest`/state DSN và quota kết nối | DBA/hạ tầng | SQL AST và test role trong PostgreSQL cách ly, giữ feature tắt ở môi trường chưa duyệt |
| Provider được nhận dữ liệu, secret/quota, ngưỡng SLO, số replica, lưu audit và backup | Chủ hệ thống/hạ tầng | Stub và test hai replica cách ly, ghi số đo, dùng feature flag và cấu hình staging, chưa mở production |
