# Hồ sơ chốt thiết kế CNKLHD AI Query V1

**09/12/2026 · Chờ chủ hệ thống chốt.** Hồ sơ này gom các quyết định để duyệt trước khi giao agent phân tích và lập kế hoạch. Các con số tải và topology dưới đây là phương án đề xuất cho staging. Production cần số đo và phê duyệt riêng.

Mục 1–4 lưu kết quả rà soát ban đầu. Mục 5 đối chiếu với Spec hiện hành và ghi các hành vi đề xuất để chủ dự án chốt.

## 1. Spec đã sẵn sàng đến đâu?

| Mức | Kết luận rà soát |
|---|---|
| Chốt phương án | Đủ để xét phạm vi V1, biên Portal/FastAPI/PostgreSQL/LLM, trải nghiệm, case lỗi và phương án hạ tầng. Các điểm cần quyết định nằm ở mục 3 |
| Đưa agent Analyze | Sau khi chốt mục 3, agent có thể đối chiếu repo và phát hiện công việc cần làm mà không phải tự chọn lại hành vi chính. Repo hiện có `/api/v1/auth/me`, `/health`, Nginx và Compose. Route và worker AI Query đích cần được đối chiếu riêng khi Analyze |
| Lập Plan/Task và Implement | Dùng phạm vi và lựa chọn đã duyệt, rồi mới xác định thiết kế chi tiết theo checkout. Hợp đồng Markdown và ca nghiệm thu là đầu vào. OpenAPI sinh máy, fixture chạy được, migration, cấu hình triển khai và số đo là bằng chứng cần tạo hoặc thu được về sau |
| Bật môi trường thật | Phụ thuộc grants DBA, mapping scope, profile model được phép nhận dữ liệu, hạ tầng sẵn sàng, kiểm thử tải thật và các điều kiện vận hành. Thiếu các giá trị triển khai này thì vẫn phân tích được với fixture/stub, còn luồng tương ứng giữ tắt ở môi trường thật |

**Kết luận.** `SPEC.md` và `ARCHITECTURE.md` đủ làm cửa vào. Hai tệp này cần được đọc cùng các hợp đồng chuyên sâu, nhất là những luồng có nhiều trạng thái hoặc ảnh hưởng quyền, số liệu và tải. Chưa dùng bản chia task cũ làm quyết định thiết kế.

## 2. Bộ tài liệu cần giao cho agent

| Luồng | Tài liệu chuẩn | Agent có thể dựa vào |
|---|---|---|
| Phạm vi V1, quyền và pipeline | [Spec](../docs/SPEC.md) · [Architecture](../docs/ARCHITECTURE.md) | Chức năng nằm trong hay ngoài V1, trách nhiệm mỗi service, auth, workspace, thread, SQL chỉ đọc và điểm tích hợp |
| Giao diện, hiển thị và hỏi tiếp | [UI Spec](UI-SPEC.md) · [Trả lời và dữ liệu thiếu](ANSWERING.md) | Bố cục desktop/mobile, trạng thái chờ/lỗi, dữ liệu 0/NULL/partial, lựa chọn làm rõ, phục hồi request và luồng reviewer |
| Hợp đồng giữa client và backend | [API và ca nghiệm thu](API-AND-TESTS.md) | Endpoint, payload, mã lỗi, idempotency, revision và kết quả mong đợi. Schema OpenAPI xuất máy dùng cùng version khi triển khai |
| Nghiệp vụ và cách truy vấn | [Schema](../docs/SCHEMA.md) · [Từ điển cột](../docs/COLUMNS.md) · [SQL Policy](SQL-POLICY.md) · [Quy tắc chỉ tiêu](../docs/SCHEMA.md#tính-chỉ-tiêu-và-xác-nhận-độ-phủ) | FK, mã dim, ngày và grain, nguồn được cấp phép, phạm vi đơn vị, template chỉ đọc, công thức, giới hạn và đối soát fixture |
| Model, prompt và giải thích | [Lõi model](MODEL.md) · [Vận hành model](MODEL-OPERATIONS.md) | Hợp đồng Planner, adapter, profile, fallback, thay model và phần diễn giải dựa trên bằng chứng |
| Thời gian, tải và phát hành | [Deployment](DEPLOYMENT.md) | Deadline theo lớp, admission, pool, load balancing, readiness, bài tải, chỉ số, failover và rollback |
| Giá trị thật cần người có thẩm quyền cung cấp | Mục 3–4 của hồ sơ này và hồ sơ triển khai nội bộ | Quyền, provider, topology, ngân sách tài nguyên, SLO, retention. Tài liệu repo chỉ ghi tên biến và tham chiếu secret |

Tập tài liệu này bao phủ quyết định hành vi. Lúc triển khai dùng thêm **hợp đồng và bằng chứng có thể chạy** gồm OpenAPI/JSON Schema theo version, bộ test với PostgreSQL cách ly, model stub, fixture quyền và số liệu, cùng cấu hình proxy/migration. Chúng là đầu ra triển khai sau khi duyệt, chưa phải artifact đã có.

## 3. Phương án đề xuất để duyệt

| Mục chốt | Đề xuất | Khi cần chọn phương án khác |
|---|---|---|
| P1 · Trải nghiệm và phạm vi V1 | Một route Portal `/ai-query`. Chat dùng lịch sử chung theo workspace, hỏi độc lập mặc định và hỏi tiếp có chủ ý. Hiện câu tóm tắt, bảng, ghi chú, độ phủ và trạng thái. Urê là metric tổng hợp đầu tiên. Request/response đồng bộ, phục hồi bằng ID hoặc key. [Giao diện](UI-SPEC.md) | Nếu biểu đồ, xuất file, streaming hoặc câu phân tích dài phải có ngay, chốt thành thay đổi phạm vi và hợp đồng riêng |
| P2 · Phạm vi nguồn và nghiệp vụ | Chỉ mở nguồn có quy tắc scope được duyệt. Fact lọc theo `ID_DON_VI`. Dim phân loại dùng mã được phép. Tắt mặc định các nguồn chuyển tiếp chưa map và ngoại lệ Phú Mỹ thiếu mã đơn vị. Thiếu nguồn ghi chú vẫn trả phần số nếu metric có kết quả. [SQL Policy](SQL-POLICY.md) | Nếu cần thêm báo cáo, notes hoặc QTKS ở V1, chủ nghiệp vụ xác nhận mapping, dữ liệu công bố và ca đối chiếu cho từng nguồn |
| P3 · Hạ tầng và load balancing | Staging dùng Nginx hiện hữu, hai replica AI Query nội bộ, một worker async mỗi replica, dùng chung PostgreSQL trạng thái và hai DSN tách role. Phân tải `least_conn` khi upstream hỗ trợ, không sticky session và không replay POST ở proxy. Hai replica cùng máy chỉ giúp chịu lỗi tiến trình. [Topology, proxy và failover](DEPLOYMENT.md#proxy-và-phân-tải) | Nếu production cần chịu lỗi mất máy, chốt LB có health probe chủ động, replica ở các máy/miền lỗi độc lập, cùng phương án HA cho proxy và PostgreSQL. Nếu chỉ cần pilot nhỏ, chốt single host và chấp nhận phạm vi gián đoạn |
| P4 · Giới hạn thời gian và tốc độ | Giữ deadline app **35 giây**, Planner tối đa **20 giây**, mỗi câu SQL tối đa **5 giây**, proxy read **40 giây**, client **45 giây**. Giữ quota 10 lượt/phút, 2 lượt song song/tài khoản, 1 lượt/thread. Staging khởi điểm 4 slot mới và 4 kết nối nguồn mỗi worker. Gate đề xuất p95 cache ≤ 1 giây, live với stub ≤ 3 giây, pilot model thật ≤ 12 giây. [Ngân sách và bài tải](DEPLOYMENT.md#ngân-sách-và-quá-tải) | Nếu cần nhiều người dùng hoặc độ trễ khác, chốt yêu cầu tải và nhu cầu đáp ứng trước. Quyết định production dựa vào số đo mẫu đại diện, quota provider và tổng kết nối được DBA cấp |
| P5 · Model và phạm vi dữ liệu gửi đi | Planner một lần trên đường thường, ưu tiên profile JSON Schema đã thử. V1 sinh câu trả lời theo mẫu. Chỉ bật fallback đã duyệt cho cùng nhóm dữ liệu. Chưa mở model diễn giải và chưa yêu cầu fine-tune. [Quy trình model](MODEL-OPERATIONS.md) | Nếu bắt buộc dùng provider khác, phê duyệt vùng dữ liệu, endpoint, hạn mức và năng lực structured output. Nếu bật diễn giải, duyệt riêng dữ liệu/gói bằng chứng được gửi |
| P6 · Vận hành, truy cập và lưu giữ | Giữ lịch sử 30 ngày và tối đa 200 lượt/thread. Reviewer cấp quyền riêng. Question Bank chỉ dùng kết quả đã duyệt có revision đáng tin cậy. Tách audit và backup app state khỏi dữ liệu nghiệp vụ. [Vòng đời](../docs/ARCHITECTURE.md#vòng-đời-và-question-bank) | Chủ hệ thống chốt danh sách hoặc rule cấp quyền, thời hạn audit, người trực, cảnh báo, mục tiêu phục hồi và giới hạn quyền đọc trước production |

## 4. Giá trị nào phải chốt trước khi giao, giá trị nào để nghiệm thu?

| Mốc | Cần có |
|---|---|
| Trước khi giao Analyze | Ghi lựa chọn P1–P6, đặc biệt phạm vi UI/metric, nguồn được phép mặc định, đồng bộ hay xử lý nền, topology mục tiêu và ngân sách thời gian. Mọi thay đổi so với đề xuất cần ghi vào Spec hoặc Deployment để agent chỉ dùng một phương án |
| Trước staging nối môi trường thật | Danh sách test hoặc rule membership/reviewer, scope đơn vị được kiểm, grant và budget kết nối, thông tin schema nguồn, profile test cùng quota, cấu hình proxy và cách gắn `dataset_version`. Có thể dùng fixture/stub cho phần chưa được duyệt |
| Trước production | Kết quả tải và lỗi theo từng nhánh, SLO chính thức, mức chịu sự cố và phạm vi HA, thời hạn audit, lịch backup, mục tiêu mất dữ liệu/phục hồi, người nhận cảnh báo, phê duyệt egress và quyền nguồn. Xác nhận quy ước Phú Mỹ nếu muốn bật ngoại lệ |

Ghi quyết định đã duyệt trong [SESSION.md](../SESSION.md) và cập nhật tài liệu liên quan. Sau đó mới giao agent quy trình Analyze → Plan → Task → Implement theo yêu cầu của chủ dự án.

## 5. Hành vi cần chốt sau khi rà Spec

Đối chiếu `SPEC.md`, kiến trúc, hợp đồng UI/model và các ca `H01–H08`. Các đề xuất bên dưới phục vụ duyệt phương án. Hợp đồng hiện hành vẫn nằm trong Spec. [Spec](../docs/SPEC.md) · [Ca hồi quy](API-AND-TESTS.md#hồi-quy-hành-vi-từ-demo)

### Ưu tiên chốt trước khi giao agent

| Hành vi | Khoảng trống đã thấy | Mặc định V1 đề xuất và ca kiểm |
|---|---|---|
| Mốc so sánh | Ví dụ làm rõ từng gợi ý “tháng trước” và đã được sửa cho khớp hợp đồng. Enum hiện có `month`, `month_yoy`, `ytd`, `ytd_yoy` | Chỉ đưa lựa chọn mà registry hỗ trợ. Với “so tháng trước”, trả hướng xử lý rõ ràng nếu chỉ tiêu chưa hỗ trợ. Khi nghiệp vụ duyệt thì bổ sung `month_mom` đồng thời vào registry, output, UI và fixture. [Ví dụ làm rõ](ANSWERING.md#phân-loại-trước-khi-dựng-câu-trả-lời) · [Enum model](MODEL.md#resolve-từ-khóa-và-rút-gọn-catalog) |
| Ngày tương đối và kỳ chưa chốt | Đã có `business_date` và cách join lịch. Thiếu quy tắc giải “hôm qua”, “tháng này”, “tháng 6” thiếu năm, kỳ tương lai và “kỳ mới nhất” | Chốt `business_date` khi giữ lượt và dùng xuyên suốt. “Tháng này” hiện số đến ngày nguồn đã chốt cho chỉ tiêu/đơn vị. Tách ngày chưa đến, ngày nguồn chưa chốt và ngày đáng lẽ có số nhưng bị thiếu. Tháng thiếu năm dùng năm của lượt gốc nếu đang hỏi tiếp rõ ràng, còn lại hỏi đúng năm. Kiểm giao năm, ngày nhuận và nguồn cập nhật chậm. [Hợp đồng ngày](../docs/SCHEMA.md#hợp-đồng-ngày-đã-kiểm-tra) |
| Phạm vi “tất cả” và yêu cầu chỉ được phép một phần | Scope được kiểm trước khi đọc. Chưa có quy tắc cho “tất cả nhà máy”, chọn đích danh hai nhà máy mà chỉ được đọc một, hoặc một nhà máy có số còn nhà máy kia không có quan sát | “Tất cả” là tập đơn vị có quyền và được chỉ tiêu hỗ trợ. Hiện phạm vi đã dùng. Yêu cầu đích danh ngoài quyền thì báo chung và cho người dùng chọn lại hoặc xác nhận chỉ xem phần được phép. Với nhiều đơn vị đều được phép, giữ hàng thiếu số theo đơn vị và hiển thị độ phủ. Kiểm `0` riêng với `null`. [Quyền](../docs/ARCHITECTURE.md#5-kiểm-soát-bảo-mật) · [Quy tắc chỉ tiêu](../docs/SCHEMA.md#tính-chỉ-tiêu-và-xác-nhận-độ-phủ) |
| Câu có nhiều yêu cầu hoặc vượt khả năng biểu đạt | Plan `metric` có một `metric_id`. Chưa có đầu ra cụ thể khi một câu yêu cầu nhiều chỉ tiêu, nhiều mốc hoặc cách tổng hợp chưa đăng ký | V1 thực hiện một kế hoạch có kiểu mỗi lượt. Ghi nhận các ý đã hiểu và hỏi chọn phần xử lý trước hoặc đề nghị tách câu. Giữ nguyên phần đã rõ. Kiểm “sản xuất và tồn kho rồi so kế hoạch” với cấu hình chỉ có một chỉ tiêu được duyệt. [Hợp đồng kế hoạch](MODEL.md#2-hợp-đồng-nội-bộ-planner) |
| Mất mạng, thử lại và đổi màn hình | Đã có key và replay. UI còn cần quy tắc cho lỗi terminal, request đến muộn sau khi đổi thread và replay khi lượt cũ đã bị dọn | Lượt chưa biết kết quả dùng lại cùng body/key. Lỗi terminal `retryable` dùng key mới và revision hiện hành sau khi kiểm quyền/draft. Khi đổi thread, dừng polling và giữ đúng `thread_id`/`turn_id` để đọc lại khi quay về. Phản hồi đến muộn không hiện nhầm thread. Qua thời hạn giữ lượt chỉ cho người dùng chủ động gửi lại. Kiểm đổi thread giữa lúc chờ và retry sau dọn lịch sử. [Vòng đời lượt](../docs/ARCHITECTURE.md#4-cấu-trúc-bộ-nhớ) · [Hợp đồng HTTP](API-AND-TESTS.md#hợp-đồng-http-tối-thiểu) |
| Nội dung nhạy cảm trong lịch sử chung | Có scope kết quả và chặn egress. Chưa quy định cách hiển thị nguyên văn câu hỏi nếu người dùng dán bí mật hoặc dữ liệu ngoài scope của kết quả | Tách phần câu hỏi được phép hiển thị khỏi input xử lý. Khi phát hiện nội dung cấm theo policy, chặn hoặc che trước khi lưu bản công khai và gửi provider. Lượt `clarify`/`reject` cũng qua cùng phép chiếu. Kiểm bằng chuỗi bí mật giả và hai tài khoản có scope khác nhau. [Bộ nhớ](../docs/ARCHITECTURE.md#4-cấu-trúc-bộ-nhớ) · [Kiểm soát bảo mật](../docs/ARCHITECTURE.md#5-kiểm-soát-bảo-mật) |

### Nên chốt trước nghiệm thu pilot

| Hành vi | Đề xuất |
|---|---|
| Dữ liệu đổi giữa lúc hỏi hoặc cache bị thu hồi | Hiện ngày dữ liệu mới nhất theo chỉ tiêu/đơn vị, tách khỏi giờ trả lời. Gắn số liệu và trace với revision của lô thực sự đọc. Trước khi trả một cache hit, kiểm lại trạng thái mục duyệt và revision. Nếu đổi lô giữa hai lượt, giữ bộ lọc và ghi rõ hai kết quả dùng lô khác nhau. [Vận hành](../docs/ARCHITECTURE.md#3-hạ-tầng-và-vận-hành) |
| Provider gián đoạn | Câu mới cần Planner báo `MODEL_UNAVAILABLE` và gợi ý truy vấn có sẵn đúng phạm vi. Với sự cố provider tạm thời, vẫn cho phép chạy preset, đọc lịch sử và dùng Question Bank nếu kho và quyền tương ứng hoạt động. Kiểm các nhánh này gọi Planner 0 lần. [Cấu hình model](../docs/ARCHITECTURE.md#2-cấu-hình-và-nâng-cấp-model) |
| Phản hồi số sai và hiệu lực câu đã duyệt | Cho người dùng báo theo `turn_id`, reviewer kiểm nguồn/trace và quyết định thu hồi. Mục bị thu hồi ngừng dùng lại. Lượt lịch sử đã lấy từ mục đó có nhãn cần kiểm tra theo policy. [Vòng đời Question Bank](../docs/ARCHITECTURE.md#vòng-đời-và-question-bank) |

**Thứ tự đề nghị.** Ưu tiên kỳ và mốc so sánh, phạm vi khi có nhiều đơn vị, nội dung của lịch sử chung và ngữ nghĩa retry. Đây là các điểm cần thống nhất giữa UI, backend và ca kiểm thử.
