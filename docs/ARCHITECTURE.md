# AI Query CNKLHD — Kiến trúc V1

**09/12/2026 · Phương án chờ chốt.** Sơ đồ mô tả hệ thống đích trong KMS Portal. Hành vi, hợp đồng API, quy tắc nghiệp vụ và điều kiện nghiệm thu nằm trong [SPEC.md](SPEC.md).

## 1. Thành phần và ranh giới

```text
KMS Portal (Vue/Vite) ── HTTPS cùng origin ── Nginx
                                             │ /api/v1/ai-query/*
                                             ▼
                                        FastAPI AI Query
  NestJS Portal ◀───────── Auth /api/v1/auth/me │
  PostgreSQL app ◀──────── Quyền, chat, làm rõ, Question Bank, SQL trace
  Provider đã duyệt ◀───── Planner → ModelFactory → LangChain adapter
  PostgreSQL dbtest ◀───── Validator → Compiler → Psycopg reader
                                             │
                                             └── ResultBuilder → JSON về Portal
```

| Thành phần | Vị trí và dependency | Trách nhiệm |
|---|---|---|
| Portal | Vue/Vite, router, HTTP client và `vue-echarts`/ECharts hiện có | Chat, nút trả lời làm rõ, thẻ truy vấn, bảng/biểu đồ theo hợp đồng và thao tác theo quyền |
| AI Query | `ai_service/ai_query/`, Python 3.11+, FastAPI, Pydantic, OpenAPI | Điều phối giữ lượt, resolve context/keyword, kiểm khả năng phục vụ, Planner/cache/preset, đọc có trace và chốt lượt. Xuất schema theo `contract_version` và đối chiếu fixture FE/BE trong CI |
| Kho app | PostgreSQL schema `ai_query`, SQLAlchemy 2 async, Alembic | Lưu trạng thái dùng chung giữa các replica. DSN app chỉ ghi schema app. Role migration riêng, chạy ngoài worker |
| Kho nghiệp vụ | PostgreSQL `dbtest`, Psycopg 3 và `psycopg_pool.AsyncConnectionPool` | DSN và pool riêng, role reader chỉ có quyền đọc quan hệ/cột đã duyệt. Template định danh đầy đủ theo schema, tham số bind, giao dịch `REPEATABLE READ READ ONLY` |
| Lớp model | `langchain-core`, `langchain-openai` cho endpoint tương thích, adapter riêng khi đổi giao thức | Chuyển hợp đồng Planner thành yêu cầu provider. Profile theo phiên bản, quyền chọn do backend giữ |
| Kiểm thử | pytest, pglast, PostgreSQL 17 fixture, stub provider, UI/browser test | Kiểm AST của template đã render trong CI, quyền thực thi trên PostgreSQL và hợp đồng từng nhánh. Dùng fixture cách ly |

Backend lập index lúc khởi động từ schema, danh mục dim, binding, alias và registry đã duyệt. Dùng chung cho resolver, lựa chọn làm rõ, kiểm scope, Planner và Compiler. Registry khả năng phục vụ và preset theo môi trường quyết định đường đọc nào được bật. [Quy trình dựng mapping và cấu hình mẫu](SCHEMA.md#tạo-mapping-từ-dump-đến-registry) · [Cấu trúc bộ nhớ](#4-cấu-trúc-bộ-nhớ)

## 2. Cấu hình và nâng cấp model

| Nhóm | Cấu hình lúc khởi động |
|---|---|
| Tích hợp | Feature flag `AI_QUERY_ENABLED`, workspace `cnklhd_shared_v1`, URL nội bộ `GET /api/v1/auth/me`, tên cookie, origin cho phép và secret ký CSRF |
| Dữ liệu | DSN app, DSN reader, DSN migration riêng cho job deploy, version lô ETL và phiên bản catalog/metric/policy của release |
| Planner | `AI_QUERY_MODEL_PROFILES` trỏ file JSON. `AI_QUERY_ACTIVE_MODEL_PROFILE` chọn ID profile. `AI_QUERY_PROMPT_VERSION` chọn prompt có trong release. `AI_QUERY_MODEL_POLICY_REVISION` ràng buộc lựa chọn model với cache |
| Diễn giải mở rộng | `AI_QUERY_ACTIVE_ANSWER_MODEL_PROFILE` và `AI_QUERY_ANSWER_PROMPT_VERSION` chỉ cấu hình khi phát hành `AnswerComposer` |

Mỗi profile có `profile_id`, `revision`, `role`, `provider`, `model_id`, `base_url`, `credential_env`, `structured_mode`, `data_policy_id`, `max_input_tokens`, `max_output_tokens`, `timeout_ms`, `fallback_profile_id`. Khi nạp, kiểm endpoint egress, secret, kiểu đầu ra và fallback cùng vai trò/chính sách dữ liệu. Xoay key tương đương bằng secret manager rồi nạp lại client. Đổi model cùng giao thức bằng profile mới, chạy bộ hồi quy ở staging, đổi model policy revision rồi chuyển cấu hình. Chỉ đổi prompt khi logic lập kế hoạch cần thay và kiểm hồi quy lại. Khi rollback, dùng profile/prompt tương thích và xác nhận lại hiệu lực cache.

## 3. Hạ tầng và vận hành

- **Dev và staging.** Dev dùng một worker và fixture. Staging dùng hai replica nội bộ từ cùng image, mỗi replica một worker async và DNS Compose riêng. Dùng entry point AI Query riêng để tránh nạp OCR/embedding. Nginx giữ đường dẫn gốc và chuyển đúng `/api/v1/ai-query` cùng các đường dẫn con, giới hạn body 16 KiB. Dùng `least_conn`, không sticky session, không tự retry POST và không mở port AI Query ra host.
- **Readiness và failover.** Với Nginx OSS 1.25, probe `/internal/ai-query/health/ready` trước khi cập nhật upstream rồi kiểm cấu hình và reload khi đổi địa chỉ hoặc trạng thái. Có thể dùng LB có probe tương đương. Liveness `/health` kiểm tiến trình. Readiness kiểm cấu hình, migration, kết nối, catalog và grant reader. Provider thật kiểm bằng smoke test riêng. Khi drain, rút replica khỏi upstream và chờ ít nhất 40 giây. Worker chết giữa lượt thì reaper chốt lỗi, client đọc lại hoặc replay. Hai replica cùng host chịu lỗi tiến trình. Phương án chịu mất host cần tách miền lỗi cho replica và chốt độ sẵn sàng của các dependency.

| Lớp | Ngân sách staging đề xuất |
|---|---|
| Deadline | Client 45 giây. Nginx connect 2 giây, read timeout 40 giây giữa các lần đọc. FastAPI giữ deadline toàn lượt 35 giây, gồm 2 giây cuối dành cho finalize. Các trần theo bước sử dụng thời gian còn lại |
| Auth, model, nguồn | Auth ≤ 2 giây. Planner ≤ 20 giây kể cả fallback. Chờ pool nguồn ≤ 5 giây. Mỗi câu SQL ≤ 5 giây, chờ khóa ≤ 1 giây |
| Admission | 4 slot mỗi replica, toàn hệ thống 10 lượt/phút và 2 lượt đang chạy mỗi tài khoản, 1 lượt đang chạy mỗi thread. GET trạng thái và replay không giữ slot. Quá tải trả `429` với `Retry-After` |
| Pool và sizing | 4 kết nối app và 4 kết nối nguồn mỗi worker. Hai worker cần tối đa 8 kết nối mỗi loại pool, 12 nếu rolling deploy chồng một worker. Đối chiếu cấp phép DBA trước khi tăng replica |

**Nghiệm thu tải.** Sau 30 giây warm-up, chạy 5 phút ở 1 lượt/giây với ít nhất 8 tài khoản và tỷ lệ 60% cache hit, 30% truy vấn trực tiếp, 10% kèm ghi chú. Chạy burst 12 lượt và tắt một replica giữa lượt. Mục tiêu p95 cache ≤ 1 giây, truy vấn fixture với stub 300 ms ≤ 3 giây, pilot model thật ≤ 12 giây. Tỷ lệ lỗi hệ thống ngoài lỗi chèn ≤ 1% ở tải chuẩn. Ghi tải nhận được, p50/p95/p99, quota, pool wait, thời gian model/SQL, lỗi, fallback và thời gian loại upstream. SLO production chốt sau số đo thật.

**Quan sát và hồi phục.** Log `request_id`, `turn_id`, `template_id`, outcome, cache hit, số dòng, thời lượng và revision model. Giữ JWT, secret, prompt đầy đủ và dữ liệu thô ngoài log. Theo dõi lỗi auth/model/DB, deadline, slot, pool và lượt reaper. Nếu rollout lỗi, tắt feature hoặc quay về release tương thích. Sao lưu và phục hồi riêng app state, kiểm membership và version trước khi mở lại.

Migration chạy riêng trên schema app. Chỉ bật feature sau readiness và kiểm grant reader. Khi chưa xác nhận revision của lô ETL, trả `dataset_version=null` và tạm dừng tra cứu/duyệt Question Bank. Nếu bản phát hành đã lưu mục duyệt sai, reviewer thu hồi theo quy trình vận hành. [Nghiệm thu và tải](../archive/DEPLOYMENT.md)

## 4. Cấu trúc bộ nhớ

```mermaid
erDiagram
    WORKSPACE ||--o{ MEMBERSHIP : grants
    WORKSPACE ||--o{ THREAD : contains
    THREAD ||--o{ TURN : contains
    THREAD ||--o{ CLARIFICATION_STATE : holds
    TURN ||--o{ QUERY_TRACE : traces
    WORKSPACE ||--o{ QUESTION_BANK_ENTRY : owns
    TURN |o--o{ QUESTION_BANK_ENTRY : originates
    WORKSPACE ||--o{ AUDIT_EVENT : records
```

| Bảng logic trong schema `ai_query` | Trường và ràng buộc chính |
|---|---|
| `workspace`, `membership` | Mã workspace, `actor_id`, quyền use/review/trace, trạng thái và tham chiếu phạm vi. Unique `(workspace_id,actor_id)`. Danh tính và quyền lấy từ backend |
| `thread` | `workspace_id`, `title`, `created_by`, `revision`, mốc thời gian. Chỉ mục danh sách theo `(workspace_id,updated_at,id)` |
| `turn` | `thread_id`, `sequence`, `actor_id`, input, `context_mode`, `base_turn_id`, key/fingerprint, trạng thái và deadline. `scope_snapshot`, `context_snapshot` và kết quả public lưu khi finalize. Unique `(thread_id,sequence)` và `(actor_id,thread_id,idempotency_key)`. Một `RUNNING` mỗi thread |
| `clarification_state` | ID, `thread_id`, chủ lượt, lượt gốc, `query_draft`, trường cần xác nhận, tập lựa chọn có ID, version, `expires_at`, số lần không tiến triển và trạng thái. Một mục mở mỗi `(thread_id,actor_id)`, mặc định hết hạn sau 15 phút |
| `query_trace` | `turn_id`, `request_id`, thứ tự câu, route, `template_id`, phiên bản, hash/SQL còn placeholder, kiểu tham số đã ẩn, timing, row count, outcome. Scope tra theo lượt và policy hiện hành. Dọn cùng lượt |
| `question_bank_entry` | `workspace_id`, `source_turn_id` tùy chọn, khóa tra cứu, scope/version, snapshot kết quả và context đã chuẩn hóa, `approved_by`, `approved_at`, `expires_at`, `revoked_at`. Snapshot độc lập với dọn lịch sử. Thu hồi hoặc hết hạn làm mất khả năng dùng lại ngay |
| `audit_event` | Thời điểm, `actor_id`, hành động, đối tượng, `request_id`, kết quả và mã lý do. Vòng đời riêng. Payload câu hỏi, số liệu và ghi chú nằm trong kho app theo quyền, ngoài log/audit |

| Bước | Cách dựng bộ nhớ cho một lượt |
|---|---|
| Chọn | Sau auth, `ContextBuilder` đọc tối đa 4 lượt `ok/no_data` còn hạn, đúng thread, trước lượt hiện tại và đủ quyền. `auto` tìm lượt gốc cùng mạch câu hỏi của người gửi. Câu độc lập mới tạo ranh giới kể cả bị từ chối, tránh quay lại chủ đề cũ khi hỏi tiếp. `follow_up` có thể chỉ định lượt cũ còn quyền và tính lượt đó vào giới hạn 4. `standalone` có context chat rỗng |
| Ghép | Chọn một snapshot gốc hoặc draft của `clarification_id` cùng owner. `scope_snapshot` ghi phạm vi thực tế. `context_snapshot` lưu mã dim/alias đã phân giải, nguồn, chỉ tiêu, kỳ và ý định so sánh. `KeywordResolver` ghép câu hiện tại, kiểm lại quyền, binding và catalog. Trường hiện tại được xác thực ưu tiên |
| Gửi | Backend đẩy `PlanRequest` gồm nguyên văn hiện tại, từ khóa đã tách, draft và catalog đã lọc. Bỏ context cũ trước khi vượt ngân sách. Provider không chủ động đọc lịch sử hay schema DB |
| Cập nhật | Giữ lượt và kiểm trạng thái làm rõ dưới khóa thread. Finalize cập nhật kế hoạch làm rõ, kết quả và revision nguyên tử. Giữ câu hỏi mở qua lỗi tạm thời. Lựa chọn dùng lại, đổi scope hoặc hết hạn bị kiểm trước Planner/Reader |
| Dọn | Dọn lượt đã kết thúc theo mốc đến trước giữa 30 ngày và 200 lượt mỗi thread. Giữ `RUNNING` đến khi finalize hoặc reaper. Replay có hiệu lực khi còn bản ghi lượt. Thứ tự và revision tăng dần dù đã dọn dữ liệu |

### Vòng đời và Question Bank

| Thao tác | Quy tắc |
|---|---|
| Giữ lượt | Kiểm quyền và ưu tiên replay trước khi cấp slot. Với lượt mới, kiểm lại key, quota, revision dưới khóa membership/thread. Một `RUNNING` mỗi thread |
| Chốt lượt | `COMPLETED` cho `ok/no_data/clarify/reject`, lỗi kết thúc là `FAILED`. Finalize theo ID, thread, sequence, trạng thái và cập nhật revision nguyên tử. Reaper chốt lượt quá hạn, bỏ kết quả đến muộn |
| Duyệt | Chỉ lượt độc lập đọc trực tiếp, đủ dữ liệu, đúng scope và đủ bằng chứng nếu hỏi nguyên nhân. TTL 1–24 giờ tính từ khi lượt gốc hoàn thành, mặc định 4 giờ. Mục khác trùng khóa phải thu hồi trước khi thay |
| Tra cứu | Khóa gồm câu NFC, chữ thường và khoảng trắng chuẩn hóa, workspace, scope, ngày nghiệp vụ, revision của dataset/catalog/policy/metric/prompt/model và lớp diễn giải khi bật. Hit ghi lượt mới cùng context, gọi Planner/Reader 0 lần. Bỏ qua nếu hỏi tiếp, lệch phiên bản/scope, hết TTL, thu hồi hoặc thiếu revision lô |

## 5. Kiểm soát bảo mật

```mermaid
flowchart TD
    A["HTTPS và kiểm request"] --> B["Portal auth, CSRF và quyền hiện tại"]
    B --> C["Giữ lượt và kiểm scope bộ nhớ"]
    C --> D["Resolve từ khóa, kiểm khả năng phục vụ"]
    C -->|Preset| F["Kiểm schema, quyền và quy tắc nghiệp vụ"]
    D -->|Thiếu hoặc ngoài phạm vi| I["Kiểm quyền trả kết quả và finalize"]
    D -->|Cache hợp lệ| I
    D -->|Cần hiểu câu| E["Kiểm egress rồi gọi Planner"]
    E --> F
    F -->|Làm rõ hoặc từ chối| I
    F -->|Kế hoạch hợp lệ| G["Compiler, bind tham số và ghi trace"]
    G --> H["Psycopg và giao dịch READ ONLY"]
    H --> I
    I --> J["JSON đã lọc về giao diện"]
    A -.-> K["Bị chặn hoặc lỗi: trả mã theo hợp đồng API"]
    B -.-> K
    C -.-> K
    E -.-> K
    F -.-> K
    G -.-> K
    H -.-> K
    I -.-> K
```

| Ranh giới | Cơ chế cưỡng chế |
|---|---|
| Browser → FastAPI | Nginx giữ HTTPS và giới hạn request. Backend xác thực cookie JWT hoặc Bearer qua Portal, chặn hai credential mâu thuẫn và kiểm origin/CSRF cho mutation cookie. `AccessContext` lấy giao của membership với nguồn/cột/đơn vị được policy duyệt. Filter câu hỏi chỉ thu hẹp phạm vi. Kiểm `ai_query.use`, `ai_query.review` hoặc `ai_query.trace.read` theo thao tác, cả với danh sách, đọc theo ID và replay |
| FastAPI → provider | Endpoint và kiểu dữ liệu qua allowlist egress và TLS, credential lấy từ secret manager. Tách system prompt khỏi dữ liệu runtime. Chỉ gửi payload được phép theo hợp đồng, giới hạn token và timeout. Adapter không có tool DB, credential Portal hoặc DSN. Phản hồi model phải qua Pydantic strict rồi validator quyền, mã và kỳ |
| FastAPI → `dbtest` | Compiler nhận `ValidatedPlan` và `AccessContext`, lấy SQL từ template mã nguồn và bind toàn bộ giá trị. CI kiểm đúng một `SelectStmt` mỗi template, gồm CTE/subquery, hàm, quan hệ, khóa và placeholder. Role reader tối thiểu, `REPEATABLE READ READ ONLY`, `default_transaction_read_only`, `search_path=pg_catalog` và idle timeout. DBA cấu hình quyền và preflight kiểm quyền hiệu lực, gồm grant trực tiếp, kế thừa, `PUBLIC`, `TEMP`, `EXECUTE` và quyền chuyển role. Lỗi nguồn/hết hạn thì hủy và rollback |
| Kho app → phản hồi | Kiểm scope cho live, history, replay, Question Bank, preset và trace. Trước finalize, kiểm lại membership/scope trong giao dịch app. Khi mất quyền, lưu lỗi đã làm sạch và bỏ số liệu. Trace và chat có quyền riêng. UI nhận nội dung text và cấu hình biểu đồ từ enum đã duyệt |
| Toàn hệ thống | Tách role app, reader và migration, bí mật qua secret manager. Mã hóa kho app và bản sao lưu theo chính sách hạ tầng. Giới hạn quyền truy cập log/audit, chỉ dùng mã lý do và ID đối soát. Provider không dùng payload để huấn luyện và áp chính sách lưu giữ đã duyệt trước khi bật thật |

Mọi nhánh dùng cùng [bảng mã chặn của API](../archive/API-AND-TESTS.md#phản-hồi-và-mã-lỗi). Việc ghi chat, duyệt và audit đi qua DSN app. `dbtest` chỉ nhận SQL nghiệp vụ qua Reader.
