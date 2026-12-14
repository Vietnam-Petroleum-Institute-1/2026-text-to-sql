# Hạ tầng, hiệu năng và vận hành AI Query

**Phương án hạ tầng V1 chờ chốt.** Các con số staging bên dưới là cấu hình và ngưỡng đo đề xuất. Capacity, SLO và quyền production cần nghiệm thu trên môi trường đích. [Hồ sơ chốt thiết kế](DESIGN-REVIEW.md) · [Architecture](../docs/ARCHITECTURE.md) · [Spec](../docs/SPEC.md)

## Proxy và phân tải

| Chế độ | Bố trí triển khai |
|---|---|
| Dev | Một tiến trình FastAPI AI Query, model stub, PostgreSQL fixture riêng cho state và nguồn. Dùng router cùng hợp đồng production |
| Staging | Hai replica AI Query, một worker async mỗi replica, cùng image/config release, cùng state DB và cùng reader/catalog. Proxy chuyển đúng `/api/v1/ai-query` và đường dẫn con, giữ URI. Tái sử dụng cùng package `ai_service/ai_query/`. Với triển khai nhiều replica, dùng entry point AI Query riêng trong image để tránh tải lại OCR/embedding của app tài liệu |
| Production | Cùng hợp đồng như staging. Dùng `least_conn` khi upstream hỗ trợ. Trình cân bằng hoặc bộ quản lý upstream phải loại replica không ready trong giới hạn đã nghiệm thu. Hạn mức, idempotency, thread và cache dùng PostgreSQL chung. Topology một hay nhiều máy cần chủ hệ thống chốt |

**Điểm ghép với repo hiện có.** Nginx trong repo pin `nginx:1.25-alpine`, resolver Docker và tuyến `/api/` về backend, `/ai-service/` về FastAPI. Compose của `ai_service` có `container_name` và cổng `8000:8000`. Giữ các tuyến tài liệu và Portal cũ. Thêm route AI Query riêng và worker nội bộ, không publish port AI Query lên host. Tránh scale trực tiếp service còn tên container cố định. [Docker Compose về `container_name`](https://docs.docker.com/reference/compose-file/services/#container_name) · [Nginx upstream và DNS](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)

**Cách làm hai replica trên Compose staging.** Overlay khai báo hai service nội bộ với DNS riêng, chẳng hạn `ai-query-1` và `ai-query-2`. Đợi readiness mỗi replica, tạo upstream Nginx chỉ gồm các replica sẵn sàng, kiểm tra cấu hình rồi reload. Khi recreate hoặc đổi membership, xác minh readiness và tái tạo/reload upstream để mất địa chỉ cũ. Giữ quy ước DNS của repo cho các tuyến hiện có. Với Nginx OSS 1.25, dùng quy trình reload này, hoặc dùng LB có health probe của môi trường. Việc chuyển traffic trong production phải chứng minh replica mất readiness được loại khỏi upstream. [Nginx load balancing](https://nginx.org/en/docs/http/load_balancing.html)

**Phạm vi failover.** Hai worker trên cùng host chỉ chịu được một số lỗi tiến trình. Nếu cần chịu mất host, bố trí replica ở các miền lỗi độc lập và chốt cả độ sẵn sàng của proxy, auth và PostgreSQL. Với Nginx OSS, phân biệt health check thụ động với thành phần chủ động kiểm `/internal/ai-query/health/ready`. Khi staging dùng reload có kiểm soát, đo riêng thời gian phát hiện và loại upstream. Khi production yêu cầu loại replica nhanh, dùng LB có probe chủ động hoặc cơ chế cập nhật upstream tự động đã kiểm thử. [Nginx health checks](https://nginx.org/en/docs/http/load_balancing.html)

**Reverse proxy.** Giới hạn body 16 KiB cho tuyến AI Query. Giữ origin, cookie, request ID và JSON lỗi riêng cho tuyến. Dùng TLS tại biên. Không bật retry proxy đối với thao tác thay đổi trạng thái. Client phục hồi POST bằng cùng key/body; lượt đã giữ trên một replica truy vấn được ở replica còn lại. [Nginx proxy timeouts và retry](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)

Khi drain một replica, rút replica khỏi luồng nhận request mới trước khi dừng, rồi cho lượt đã giữ hoàn tất trong deadline. Với cấu hình đề xuất, thời gian chờ dừng có kiểm soát ít nhất 40 giây. Nếu worker mất đột ngột, reaper chốt lỗi, client đọc lại hoặc replay cùng key. Thiết kế V1 dùng HTTP đồng bộ, PostgreSQL chung là nguồn trạng thái lượt, không dựa vào phiên giữ trong process.

## Ngân sách và quá tải

| Lớp | Mặc định V1 |
|---|---|
| Client và proxy | Client 45 giây cho POST. Proxy connect 2 giây, thời gian chờ đọc upstream 40 giây. Thời gian chờ đọc proxy là giới hạn giữa các lần đọc; deadline tổng do app bảo đảm |
| FastAPI | 35 giây cho toàn lượt, tính từ khi tiếp nhận. Auth nội bộ tối đa 2 giây. Mỗi giới hạn bước là trần riêng, không cộng dồn. Dự trữ 2 giây cuối cho finalize. Khi không đủ thời gian cho bước kế tiếp, kết thúc theo deadline. Reaper chốt lượt bỏ dở và loại kết quả đến muộn |
| Planner | Tối đa 20 giây kể cả fallback. Một fallback có điều kiện, không nhân retry giữa SDK và orchestrator. AnswerComposer mở rộng tối đa 6 giây trong thời gian còn lại |
| PostgreSQL nguồn | Chờ lấy kết nối tối đa 5 giây. Mỗi câu nghiệp vụ tối đa 5 giây, chờ khóa tối đa 1 giây. Cùng kết nối và transaction cho tối đa hai câu. Rollback khi lỗi hoặc hết hạn |
| Admission | 10 lượt/phút và 2 lượt đang chạy mỗi tài khoản trên toàn hệ thống, 1 lượt mỗi thread. Mỗi replica nhận tối đa 4 lượt mới đang xử lý, từ chối sớm bằng `429` khi hết slot. Tra replay trước khi tính quota/slot mới. Không để retry hoặc GET trạng thái giữ slot model |
| Pool | Pool nguồn khởi điểm 4, state khởi điểm tối đa 4 kết nối mỗi worker. Hai replica một worker cần tối đa 8 kết nối mỗi loại, tính riêng hai DSN. Kiểm ngân sách `replica × worker × pool_max`, cộng replica chồng trong rolling deploy và dự phòng hạ tầng. Hạ pool/replica nếu vượt cấp phép DBA |

Khi quá tải theo tài khoản, `Retry-After` theo cửa sổ rate limit. Khi đầy slot replica, dùng `429 RATE_LIMITED` và `Retry-After` khởi điểm 1 giây. Mất DB/preflight lỗi là `503`; quá deadline là `504`. Giữ quan sát tách quota, pool wait, SQL và model để chọn đúng điểm cần tăng. [Psycopg pool](https://www.psycopg.org/psycopg3/docs/advanced/pool.html)

Quyết định admission trong FastAPI gồm hai lớp. Slot theo replica giới hạn tải tiến trình. PostgreSQL app là nguồn chuẩn cho quota theo tài khoản, khóa theo thread và idempotency giữa replica. Kiểm replay trước. Với lượt mới, thử lấy slot trước khi mở giao dịch khóa. Nếu có slot, kiểm lại key/quota/revision dưới khóa rồi ghi `RUNNING`. Nhả slot khi giữ lượt thất bại hoặc lượt kết thúc. GET trạng thái và replay không giữ slot model.

Ví dụ sizing đề xuất với 2 replica × 1 worker. Có tối đa 8 slot admission và 8 kết nối mỗi loại pool. Nếu rolling deploy chồng thêm một worker, tính tối đa 12 kết nối mỗi loại trước phần dự phòng đã chốt với DBA. Mất một replica còn tối đa 4 slot với cấu hình này. Slot và pool không phải số lượt/giây. Đo riêng throughput, quota model và số kết nối dùng thực tế trước khi tăng replica. CPU, RAM, giới hạn kết nối và topology production cần ghi trong hồ sơ môi trường sau bài tải.

## Mục tiêu đo và cách chạy tải

| Nhóm đo | Gate staging đề xuất |
|---|---|
| Stub, hai replica, warm cache | p95 Question Bank ≤ 1 giây. Tỷ lệ lỗi hệ thống ngoài các lỗi chủ động chèn ≤ 1% ở tải chuẩn |
| Stub, truy vấn trực tiếp | p95 ≤ 3 giây với PostgreSQL fixture và stub model 300 ms. Ownership/rollback đúng, mọi lượt kết thúc trong deadline cấu hình |
| Profile thật đã duyệt | Mục tiêu pilot p95 ≤ 12 giây cho câu tiêu biểu có truy vấn. Đo riêng lookup, Planner và SQL. Chủ hệ thống chốt SLO/chi phí production sau khi có báo cáo tải thật |
| Burst và mất replica | Không chạy lặp một lượt, không phát sinh khoá treo, client đọc lại đúng `turn_id`. Quá tải được trả `429`/`503` theo nguyên nhân. Sau failover tải chuẩn phục hồi mà không cần sticky session |

Kịch bản chuẩn dùng ít nhất 8 tài khoản fixture, mỗi tài khoản dùng thread hợp lệ và lịch gửi phân tán. Warm up 30 giây, sau đó chạy 5 phút ở 1 lượt/giây với 60% Question Bank hit, 30% đọc/số liệu và 10% đọc số liệu kèm ghi chú. Burst riêng 12 lượt độc lập trên các thread khác khi các slot đang bận, dùng các tài khoản còn quota nếu cần đo riêng cạn slot. Chạy thêm ca dừng một replica giữa lượt. Đo độ trễ từ client gửi đến phản hồi cuối, tách cache hit, truy vấn live, lookup status và request bị từ chối. Ghi topology, commit, version kích hoạt, RPS yêu cầu/thực nhận, p50/p95/p99, lỗi ngoài dự kiến, thời gian chờ pool, fallback và số lần Planner/Reader được gọi. Kết quả stub kiểm tra hiệu năng app. Profile thật kiểm tra chi phí và độ trễ toàn luồng. [Ca tải L01–L04](API-AND-TESTS.md)

## Hồi phục, log và phát hành

1. **Triển khai.** Tạo Alembic chỉ cho schema app với role migration riêng. Seed membership đã duyệt. Kiểm schema/catalog/reader, secret, provider profile, readiness và mock egress. Sau đó chạy staging nghiệm thu rồi bật feature. Cổng AI Query và health nội bộ không public.
2. **Health.** `/health` hoặc liveness của worker riêng chỉ phản ánh tiến trình. `/internal/ai-query/health/ready` kiểm release, state DB, quyền/schema Reader và profile qua kiểm tra có giới hạn. Kiểm provider thật qua smoke test, không gọi model mỗi probe. App chưa ready dừng nhận lượt mới. Lượt đang giữ chỉ tiếp tục trong deadline.
3. **Theo dõi.** Log `request_id`, `turn_id`, outcome, profile/revision, `template_id`, thời lượng, cache hit và số dòng. Metric gộp theo route/outcome/profile, không dùng ID người dùng hoặc lượt làm nhãn. Không log JWT, DSN, secret, prompt đầy đủ hay dữ liệu thô. Báo động theo rollout stage, p95, lỗi Planner/DB, slot/pool wait và reaper.
4. **Rollback.** Tắt feature hoặc đổi profile/policy về release tương thích. Khi đổi lô ETL, vô hiệu lookup/duyệt nếu chưa xác nhận version. Restore riêng kho app theo phương án Portal, xử lý lượt hết deadline và xác nhận membership/version trước khi bật lại. Không rollback DDL có thể phá lịch sử nếu chưa có phương án dữ liệu được duyệt.
