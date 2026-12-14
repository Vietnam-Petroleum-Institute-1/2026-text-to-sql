# Hợp đồng triển khai và bộ ca nghiệm thu

Base path `/api/v1/ai-query`. Tài liệu này bổ sung hình dạng payload và kết quả kiểm thử cho [Spec](../docs/SPEC.md). Các thuộc tính ổn định ghi vào Pydantic/OpenAPI ở `ai_service/ai_query/contracts/`. Xuất schema theo `contract_version` và dùng cùng payload fixture cho FE/BE. CI phải phát hiện khi schema xuất ra lệch fixture hoặc version công bố.

## Hợp đồng HTTP tối thiểu

| Route | Input và output cần giữ ổn định |
|---|---|
| `GET /capabilities` | Sau auth và kiểm scope, trả `workspace_id`, `workspace_label`, `can_use`, `can_review`. Feature tắt trả `404`, ngoài membership trả `403`. Frontend dùng để hiện menu và quyền reviewer, backend vẫn kiểm từng thao tác |
| `GET /csrf` | Trả `{csrf_token, expires_at}` cho phiên cookie hợp lệ. Token ký gắn với phiên, ngắn hạn và cùng secret giữa replica. Client lấy lại khi phiên đổi. Mutation với cookie cần đúng origin và `X-CSRF-Token` |
| `GET /threads` · `POST /threads` | List theo `(updated_at,id)` giảm dần, trả `{items,next_cursor}`. Một thread có `thread_id`, `title`, `revision`, `created_by`, `created_at`, `updated_at`. POST nhận `title` tùy chọn, dài 1–100 ký tự, trả `201` và revision 0 |
| `GET /threads/{thread_id}/turns` | Trả `thread_id`, `revision`, `items[]`, `next_cursor`. Mỗi lượt có `turn_id`, `sequence`, `author`, `question`, `created_at` và kết quả hoặc trạng thái chạy. Sắp theo `sequence` tăng dần. Cursor opaque, chỉ trong scope hiện hành |
| `POST /threads/{thread_id}/turns` | Nhận `expected_revision` số nguyên không âm và đúng một dạng input dưới đây. Header `Idempotency-Key` bắt buộc. Lượt mới chạy đồng bộ. Replay đang chạy trả `202` với `turn_id`. Replay lượt đã chốt dùng mã HTTP đã lưu |
| `GET /threads/{thread_id}/turns/{turn_id}` | `200` cho snapshot đã lưu, kể cả trạng thái `running` hoặc kết quả lỗi của lượt. Lỗi truy cập dùng `401`/`403`/`404` theo bước xác thực và quyền |
| `GET /question-bank` · `POST /question-bank` · `DELETE /question-bank/{entry_id}` | Reviewer list theo `status` và cursor. Entry có `entry_id`, `turn_id`, câu hỏi, người duyệt, `approved_at`, `expires_at`, trạng thái. POST nhận `turn_id`, `ttl_hours` mặc định 4, `review_note` tùy chọn. Tạo mới `201`, mục đã duyệt còn hiệu lực cùng lượt có thể trả `200`. Thu hồi `204`, lặp idempotent và chỉ trong scope reviewer hiện tại |
| `GET /saved-queries` | Trả `{items,next_cursor}` với `query_id`, tiêu đề, câu hỏi, `params_schema`, `default_params`, loại hiển thị. Lọc quyền trên toàn bộ phạm vi mặc định của thẻ. Việc mở danh sách không tự chạy Reader |
| `GET /turns/{turn_id}/query-trace` | Quyền `ai_query.trace.read` và scope của lượt. Trả `route`, `no_sql_reason` hoặc từng `statement` đã biên dịch và trạng thái chạy. [Trace](SQL-POLICY.md#6-truy-vết-câu-sql) |

ID bản ghi app là UUID dạng chuỗi. `option_id` là mã opaque, `query_id` là mã registry. `actor_id` lấy từ Portal, hiển thị qua ID và nhãn được phép. Timestamp RFC 3339 UTC, ngày nghiệp vụ `YYYY-MM-DD` theo `Asia/Ho_Chi_Minh`, decimal là chuỗi. Dùng `X-Request-Id` để đối soát. Body JSON UTF-8 tối đa 16 KiB, chỉ nhận trường đã khai báo. `Idempotency-Key` tối đa 128 ký tự ASCII in được. `Cache-Control: no-store`. Danh sách mặc định 20, tối đa 50, cursor gắn scope và thứ tự.

Cùng body/key, kiểm quyền rồi tìm replay trước khi đếm quota hoặc giữ slot mới. Với lượt mới, kiểm revision và thread bận trước khi cấp sequence. `expected_revision` cũ trả `REVISION_CONFLICT`. Cùng revision nhưng đã có lượt đang chạy trả `THREAD_BUSY`. Dùng transaction ngắn để chốt. Trong DB state có khóa unique cho `(thread_id, sequence)`, `(actor_id, thread_id, idempotency_key)` và tối đa một `RUNNING` mỗi thread. Lượt quá hạn được finalize lỗi nguyên tử, kết quả đến muộn bị bỏ.

Các trạng thái của lượt được giữ trong PostgreSQL app. Trình tự `RUNNING → COMPLETED/FAILED` và cập nhật revision là nguyên tử. Chỉ finalize khi `turn_id`, thread, sequence và trạng thái còn khớp. Cùng key qua replica khác vẫn đọc đúng lượt. Nếu slot đầy và chưa thấy một lượt đã commit cho key đó, client có thể nhận `429` và retry cùng key sau `Retry-After`. Nếu replica chết trước finalize, reaper chốt lỗi hết hạn một lần. Trạng thái bộ nhớ replica chỉ phục vụ điều tiết tải cục bộ. [Admission và deadline](DEPLOYMENT.md#ngân-sách-và-quá-tải)

Ví dụ kết quả `clarify` sau khi đã giữ lượt:

```json
{
  "request_id": "req-fixture-01",
  "thread_id": "2c061de0-fc82-43a3-90bf-618df766bea8",
  "turn_id": "0d2ceed2-e0d6-468e-8a9d-997b748fe50d",
  "sequence": 1,
  "revision": 1,
  "status": "clarify",
  "message": "Bạn muốn xem nhà máy nào?",
  "business_date": "2026-12-09",
  "dataset_version": "fixture-2026-12-09",
  "catalog_version": "v1",
  "next_step": {
    "kind": "confirm_scope",
    "clarification_id": "8832dc60-a6cc-4b11-83c7-b3d6937b7e1e",
    "field": "unit_id",
    "message": "Bạn muốn xem sản lượng Urê tháng 6/2026 của nhà máy nào?",
    "options": [{"option_id": "option-1", "label": "Đạm Cà Mau"}]
  }
}
```

| Dạng POST | Ví dụ body |
|---|---|
| Câu tự do | `{"expected_revision":0,"question":"Sản lượng Urê tháng 6/2026?","context_mode":"auto"}` |
| Bấm lựa chọn | `{"expected_revision":1,"clarification_reply":{"clarification_id":"8832dc60-a6cc-4b11-83c7-b3d6937b7e1e","option_id":"option-1"}}` |
| Tự gõ phản hồi | `{"expected_revision":1,"clarification_reply":{"clarification_id":"8832dc60-a6cc-4b11-83c7-b3d6937b7e1e","answer_text":"Cà Mau"}}` |
| Chạy preset | `{"expected_revision":2,"saved_query":{"query_id":"ure_month_yoy","params":{"unit_id":"DV_PVCFC","year":2026,"month":6}}}` |

Các trường trên loại trừ lẫn nhau. `question` và `answer_text` dài 1–1.200 ký tự. `context_mode` mặc định `auto`, nhận `standalone` và `follow_up`. `base_turn_id` tùy chọn chỉ với `follow_up`. `option_id` dành riêng cho đúng câu làm rõ. Khi tải lại, chỉ chủ lượt nhận được lựa chọn còn mở. Sai owner/thread trả `404`. Cùng owner nhưng đã đóng/hết hạn/cấu hình hoặc quyền không còn khớp trả `409 CLARIFICATION_STALE` nếu vẫn có quyền vào thread. Option chưa từng được cấp trả `400`. Replay hợp lệ được giải quyết trước kiểm trạng thái đã tiêu thụ.

`visualization` của preset có `kind=bar/line`, nhãn đơn vị, `categories[]` (khóa kỳ và nhãn) và `series[]` (khóa, nhãn và các giá trị decimal chuỗi hoặc `null` theo cùng thứ tự). Độ phủ nằm trong bảng đồng hành. Backend tạo cả bảng và biểu đồ từ cùng `ResultBuilder`. DTO chỉ cho enum và dữ liệu, không nhận mã render.

### Phản hồi và mã lỗi

Lượt kết thúc trả `request_id`, `thread_id`, `turn_id`, `sequence`, `revision`, `status`, `message`, `business_date`, `dataset_version`, `catalog_version`. Với `no_data`, dữ liệu có cấu trúc rỗng hoặc kỳ `value=null`. Lỗi dùng `{request_id,error:{code,message,retryable}}`, thêm `turn_id` khi đã giữ lượt. GET lượt lỗi đã lưu trả HTTP `200` và `status=error`. Proxy dùng cùng envelope. SQL, SQLSTATE và prompt nằm ngoài response chat.

| Phần của kết quả | Hợp đồng |
|---|---|
| `origin`, `scope`, `sources` | `origin=database/question_bank`. `scope` chứa `data_scope_id`, `unit_ids`, `from`, `to`, `scenario_id` nếu có. `sources[]` gồm `source_key` và vai trò `data/calendar/notes` |
| `data` | Records có `columns[{key,label,type}]` và `rows[]`. Metric có `metric_id`, `units[{unit_id,label,measure_unit_id,periods,comparisons}]`. Các kỳ `month`, `previous_year_month`, `ytd`, `previous_year_ytd` có `from`, `to`, `value`, `coverage_status`, `days_with_value`, `days_expected`. So sánh `.month/.ytd` là `{delta,percent}` hoặc `null` |
| `notes`, `explanation` | `notes={status,truncated,items}` với `available/no_matching_note`. `explanation.status=supported/insufficient_evidence`, `evidence[]` gồm `{evidence_id,source_key,source_ref,excerpt}` hoặc rỗng |
| `data_gaps`, `next_step` | Gap nêu mã, nguồn/chỉ tiêu, đơn vị/kỳ, thông báo, độ phủ và tối đa 10 khoảng thiếu đã xác minh. Mã `missing_observations`, `no_matching_rows`, `no_numeric_values`, `comparison_unavailable`, `cause_evidence_missing`, `metric_rule_pending`. `next_step.kind` là `confirm_scope`, `offer_other_period`, `provide_evidence`, `complete_source` hoặc `verify_metric_rule`. `clarify` có `clarification_id`, `field`, `message` và `options[{option_id,label}]` nếu có |
| `reason_code` khi `reject` | `outside_domain`, `unsupported_subject`, `clarification_unresolved`, `read_only_policy` |

| HTTP | Trạng thái hoặc mã lỗi |
|---|---|
| `200` / `202` | `200` với `ok`, `no_data`, `clarify`, `reject` và GET thành công. Replay đang chạy trả `202` |
| `400` / `401` / `403` / `404` | `BAD_REQUEST`, `UNAUTHENTICATED`, `FORBIDDEN`, `RESOURCE_NOT_FOUND`. Feature tắt hoặc ID tài nguyên ngoài scope trả `404` |
| `409` | `REVISION_CONFLICT`, `THREAD_BUSY`, `IDEMPOTENCY_CONFLICT`, `TURN_NOT_APPROVABLE`, `CLARIFICATION_STALE` |
| `413` / `429` | `PAYLOAD_TOO_LARGE` / `RATE_LIMITED` kèm `Retry-After` |
| `502` | `MODEL_UNAVAILABLE`, `PLAN_INVALID` |
| `503` / `504` | `AUTH_UNAVAILABLE`, `DATA_UNAVAILABLE`, `CATALOG_MISMATCH`, `STATE_UNAVAILABLE` / `DEADLINE_EXCEEDED` |

## Fixture và kiểm thử

| Lớp | Fixture bắt buộc |
|---|---|
| HTTP + UI | Thành viên A/B cùng workspace, một tài khoản ngoài scope, reviewer, người mất quyền, một cookie đúng/sai CSRF. Freeze thời gian và revision. Mẫu cho `running`, `ok`, `partial`, `no_data`, `clarify`, `reject`, lỗi và item đã duyệt |
| Truy vấn | PostgreSQL 17 cách ly. DDL tối thiểu đúng tên cột `dim_ngay`, `fact_san_luong` và ghi chú fixture. State/schema app tách quyền. Tạo reader riêng, dùng dữ liệu giả. Có ngày cuối kỳ, ngày đầu kỳ sau, 0, NULL, thiếu dòng, kỳ sai grain, dòng tổng và dòng thành phần |
| Planner | Stub chọn đầu ra theo các case ID. Cơ chế test tạo JSON sai schema, timeout, 429, 5xx hay từ chối xuất kế hoạch. Chạy riêng hai profile ở staging, dùng bộ câu tiếng Việt và catalog version đã chốt |
| Mốc Urê | Fixture đơn giản với tháng hiện tại 30 dòng × 110 tấn và tháng gốc 30 dòng × 100 tấn. Kỳ vọng `3300`, `3000`, chênh `300`, `10%`, 30/30 ngày mỗi kỳ. Test đối chiếu với số trong Spec chạy riêng trên snapshot đã duyệt |

| ID | Ca nghiệm thu và kết quả mong đợi |
|---|---|
| A01–A02 | A/B đọc cùng thread và thấy người gửi. Ngoài workspace trả `404` theo ID. Mất membership làm mất quyền đọc thread, turn và cache. |
| A03–A04 | JWT hết hạn và CSRF sai bị từ chối trước khi đọc lịch sử hoặc giữ lượt. Timeout Portal auth ra `AUTH_UNAVAILABLE`. Reviewer mất quyền không duyệt/thu hồi. |
| C01–C02 | Hai request đồng thời cùng thread chỉ giữ một lượt. Cùng key/body qua replica khác trả lại đúng lượt, key trùng khác body trả `409`. |
| C03–C04 | Revision cũ được báo cho UI. Dừng worker giữa lượt, reaper finalize đúng một lần, kết quả muộn bị loại, đọc trạng thái được qua replica khác. |
| Q01–Q02 | So khớp đúng tên cột PostgreSQL và FK ngày. Ngày cuối được bao gồm, ngày sau không vào kỳ. Áp scope server kể cả khi không có filter nhà máy. |
| Q03–Q05 | AST và role fixture thực thi rule chỉ đọc, kế hoạch không hợp lệ gọi Reader 0 lần, role không ghi được trên fixture. Pool cạn, timeout và lỗi truy vấn ghi chú rollback giao dịch. |
| M01–M02 | Planner chọn đúng `records`/`metric` hoặc `clarify`/`reject` theo câu tiếng Việt. Lỗi output loại sai, trường lạ hoặc kế hoạch ngoài registry dừng trước SQL. |
| M03–M04 | Timeout, 429, 5xx có fallback tối đa một lần trong deadline. Lỗi credential, schema hoặc plan dừng. Đổi profile giữ hợp đồng và thay policy revision theo cấu hình. |
| D01–D02 | So khớp fixture tháng đủ 3300/3000/10%. Bỏ một quan sát hiện tại cho `partial` đúng 29/30, đặt một ngày bằng 0 vẫn tính độ phủ. So sánh kỳ gốc 0 giữ chênh lệch và để `percent=null`. |
| D03–D04 | Dòng tổng trùng trả `ambiguous`; dòng thành phần không cộng lẫn. Thiếu hoặc có ghi chú lặp trả `insufficient_evidence`, vẫn trả số nếu truy vấn thành công. Chỉ nêu chính xác khoảng thiếu đã xác minh. |
| B01–B03 | Hit gọi Planner/Reader 0 lần. Miss khi scope/dataset/model-policy đổi, hết TTL hoặc thu hồi. Không duyệt lượt follow-up, thiếu dữ liệu cần thiết hoặc cache replay. |
| U01–U02 | Hiển thị cùng payload trên desktop và mobile. Phân biệt 0, `null`, partial, no-data và lỗi. Text từ DB/model không render thành HTML. |
| U03–U04 | Hỏi tiếp đúng thread, click làm rõ tự gửi một lần, mất kết nối giữ key và draft, revision conflict làm mới trước gửi lại. Reviewer dùng được luồng duyệt/thu hồi |
| L01–L02 | Một replica dev rồi hai replica staging qua cùng contract. Qua tải chuẩn và burst, tuân request deadline, đo p95 mỗi nhánh và ghi rõ số lỗi/quota kỳ vọng. |
| L03–L04 | Dừng một replica khi đang có lượt, kiểm reaper/replay. Đo thời gian phát hiện/loại upstream, thử cả drain có kiểm soát và mất worker. Khi chỉ còn một replica, các client dùng được GET/replay trong quyền và thấy tải bị giới hạn đúng. Thử đổi model, vô hiệu cache khi đổi lô, backup/restore riêng app state và rollback trên staging. |

Đầu ra nghiệm thu là mã case, fixture, lệnh chạy, số pass/fail, môi trường/revision và bằng chứng theo request ID. Bộ đầu vào giả là điều kiện CI. Source thật, quyền production và SLO chỉ được ghi đạt khi có bằng chứng môi trường tương ứng. [Ngân sách và bài tải](DEPLOYMENT.md)

## Hồi quy hành vi từ demo

| ID | Khi người dùng làm | Phản hồi cần kiểm |
|---|---|---|
| H01 | “Sản lượng Urê tháng 6/2026?” → bấm “Đạm Cà Mau” hoặc tự gõ “Cà Mau” | Gửi ngay một lượt hoặc dùng `answer_text`. Giữ sản phẩm/kỳ, bind `DV_PVCFC`, trả số, không hỏi lại. Lượt làm rõ ban đầu gọi Reader 0 lần |
| H02 | Câu có kỳ nhưng thiếu cả chỉ tiêu và nhà máy. Hoặc trả lời không liên quan nhiều lần | Chỉ hỏi trường đang cản kế hoạch. Sau khi có chỉ tiêu, chỉ hỏi nhà máy. Cùng trường và ứng viên được diễn đạt lại tối đa một lần rồi dừng với `clarification_unresolved` |
| H03 | “Sản lượng xăng tháng 6/2026?” ở fixture chỉ bật Urê. Cùng một câu nhưng ở cấu hình có đường đọc xăng | Fixture trả `unsupported_subject`, không đưa nút nhà máy đạm, Planner/Reader 0 lần với kết quả capability tất định. Ở cấu hình có quyền và template, đọc đúng xăng hoặc hỏi đúng loại xăng. Khi Reader đọc hợp lệ nhưng rỗng mới trả `no_data` |
| H04 | “Sản lượng Urê Đạm Cà Mau tháng 6/2026?” → “Còn lũy kế?” → “Còn Phú Mỹ?” trong `auto` | Giữ mã chỉ tiêu/sản phẩm, kỳ và mode so sánh. Đổi riêng mã đơn vị ở lượt cuối khi binding cho phép. Nếu đơn vị không có số, nêu đúng phạm vi đã tra |
| H05 | Chuyển thread, hỏi xăng sau Urê rồi hỏi “Còn tháng 7?”, đổi tài khoản, bấm lựa chọn cũ/của người khác | Không quay lại snapshot Urê sau khi đã đổi đề tài. Không mượn ngữ cảnh sai thread hoặc khác chủ. Trả `404`/`409` cho lựa chọn không còn dùng được. Retry cùng key trả đúng lượt |
| H06 | Kiểm payload Planner với stub. Dùng mã và tên trùng nhau trong danh mục | Payload có nguyên văn câu hỏi, term đã tách, draft và catalog đủ quyền. Câu hỏi hiển thị “nhà máy” thay cho `unit_id`. Code resolve qua `ID_DON_VI`, giữ ứng viên khi tên trùng. Plan tự đổi mã đã khóa gọi Reader 0 lần |
| H07 | Truy vấn thật trên fixture, cache hit, kế hoạch bị chặn và lỗi nguồn | Trace khóa theo `turn_id`, có đúng template/hash và trạng thái từng câu đã gửi. Cache hit/plan bị chặn có lý do và 0 câu. Response public không chứa SQL/params. Reviewer thiếu quyền trace không đọc được |
| H08 | Mở danh sách preset, bấm chạy và thay kỳ hợp lệ | Click chạy ngay, Planner 0 lần, áp scope/trace như chat. Bảng và chart khớp giá trị, giữ `null`. Tham số ngoài schema bị từ chối trước Reader. Tước quyền thì preset không còn trong danh sách |
