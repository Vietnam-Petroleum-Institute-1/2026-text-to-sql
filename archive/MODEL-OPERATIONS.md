# Cấu hình, thay model và nâng cấp

Tài liệu vận hành cho lớp model đích của CNKLHD AI Query trong FastAPI. Các biến môi trường và profile bên dưới là hợp đồng triển khai. [Lõi logic và adapter](MODEL.md) · [Kiến trúc hệ thống](../docs/ARCHITECTURE.md)

## 1. Quyết định phần cần thay

| Tình huống | Phần cần đổi | Điều kiện giữ prompt và lõi logic |
|---|---|---|
| Xoay API key, cùng tài khoản hoặc project và quyền tương đương | Thay secret mà `credential_env` tham chiếu. Khởi động lại tiến trình để client mới nạp secret. `model_id` và profile hành vi giữ nguyên | Gọi thử model với key mới, xác nhận quyền truy cập, quota và endpoint. Key là thông tin xác thực |
| Đổi model trong cùng provider hoặc gateway | Tạo profile với `model_id` và revision mới. Chọn profile đó. Điều chỉnh structured mode, token budget hoặc timeout nếu capability khác | Giữ adapter, prompt nghiệp vụ và hợp đồng nếu model mới qua test schema và câu hỏi nghiệp vụ |
| Đổi sang gateway khác có API tương thích | Đổi `base_url`, credential, `model_id` và profile. Kiểm thử cấu hình JSON, cách đếm token, lỗi, quota và phạm vi dữ liệu được gửi | Giữ adapter khi gateway hỗ trợ đúng giao thức đã chọn. Giữ prompt nếu qua bộ hồi quy. Nếu chỉ có JSON mode, đổi cấu hình hoặc lớp gọi, giữ schema và `PlanValidator` |
| Đổi provider sang API native khác | Dùng adapter đã có hoặc viết adapter mới, thêm dependency có khóa phiên bản và tạo profile. Map xác thực, message, structured output, usage và lỗi | Giữ catalog, quyền, SQL compiler, Pydantic contract và prompt chung. Chỉ điều chỉnh phần đóng gói ở adapter nếu giao thức khác |
| Nâng phiên bản LangChain hoặc SDK provider | Nâng dependency và lockfile trong `ai_service`. Chạy lại fixture của từng adapter và smoke test profile đang dùng. Sửa adapter nếu SDK đổi constructor, structured output hoặc kiểu lỗi | Giữ prompt và lõi nghiệp vụ nếu quyết định chuẩn hóa và kết quả hồi quy vẫn đạt |
| Model mới hiểu sai câu tiếng Việt hoặc hỏi lại thừa | Chạy tập hồi quy và xác định lỗi nằm ở dữ liệu ngữ cảnh, alias, metric hay cách đặt prompt. Nếu cần, thêm ví dụ và tăng `prompt_version` | Đổi prompt vì hành vi cần sửa. Đổi logic khi quy tắc nghiệp vụ thực sự thay đổi |
| Thêm khả năng mới như loại phép tính hoặc hành động Planner mới | Cập nhật registry và validator. Nếu đổi hình dạng quyết định, tăng `contract_version`, sửa prompt, fixture và nơi tiêu thụ hợp đồng liên quan | Đây là thay đổi tính năng của app. API key hay model mới tự thân không cấp khả năng này |

Một key mới có thể mở quyền gọi model mới. Để request thực sự dùng model đó, cấu hình phải chọn đúng `model_id` và `profile_id`. Trường hợp thay key sang project hoặc tenant khác cần duyệt lại phạm vi dữ liệu, dù tên model giống nhau.

## 2. Profile và cấu hình triển khai

FastAPI đọc file JSON qua `AI_QUERY_MODEL_PROFILES` khi khởi động. Mỗi profile là một cấu hình đã duyệt cho vai trò `planner` hoặc `answer`. File được đóng gói hoặc mount theo môi trường và chỉ chứa tham chiếu secret. Khi tải cấu hình, Pydantic kiểm tra provider, profile ID, model ID, mục đích sử dụng, revision và giới hạn. Kiểm tra URL theo allowlist egress, secret tồn tại, fallback cùng vai trò và cùng chính sách dữ liệu. Không nhận các trường này từ client.

| Biến cấu hình | Vai trò |
|---|---|
| `AI_QUERY_MODEL_PROFILES` | Đường dẫn tuyệt đối đến file JSON profile |
| `AI_QUERY_ACTIVE_MODEL_PROFILE` | ID profile chính của Planner |
| `AI_QUERY_PROMPT_VERSION` | Version prompt Planner đã có trong bản phát hành |
| `AI_QUERY_MODEL_POLICY_REVISION` | Revision của chính sách chọn model, gồm profile chính/dự phòng, chế độ đầu ra, giới hạn hành vi và vai trò được bật. Được chốt trước lúc tra Question Bank |
| `AI_QUERY_ACTIVE_ANSWER_MODEL_PROFILE` | Tùy chọn. Khi triển khai bước diễn giải, biến này chọn profile cho `AnswerComposer`. Nếu vắng, dùng câu trả lời theo mẫu V1 |
| `AI_QUERY_ANSWER_PROMPT_VERSION` | Bắt buộc khi chọn AnswerComposer. Cùng profile và validator tạo chính sách diễn giải, có trong bộ phiên bản dùng cho cache |

Ví dụ file cấu hình với ID và URL minh họa. Điền catalog model thực tế của môi trường và xác minh năng lực trước khi chọn.

```json
{
  "profiles": [
    {
      "profile_id": "planner-current",
      "revision": "r1",
      "role": "planner",
      "provider": "openai_compatible",
      "model_id": "approved-model-id",
      "base_url": "https://llm.example.invalid/v1",
      "credential_env": "AI_QUERY_PROVIDER_KEY",
      "structured_mode": "native_schema",
      "data_policy_id": "cnklhd-approved-egress",
      "max_input_tokens": 8000,
      "max_output_tokens": 1024,
      "timeout_ms": 12000,
      "fallback_profile_id": null
    },
    {
      "profile_id": "planner-candidate",
      "revision": "r1",
      "role": "planner",
      "provider": "openai_compatible",
      "model_id": "candidate-model-id",
      "base_url": "https://llm.example.invalid/v1",
      "credential_env": "AI_QUERY_PROVIDER_KEY",
      "structured_mode": "json_object",
      "data_policy_id": "cnklhd-approved-egress",
      "max_input_tokens": 6000,
      "max_output_tokens": 1024,
      "timeout_ms": 12000,
      "fallback_profile_id": "planner-current"
    }
  ]
}
```

Để nâng cấu hình mẫu, đăng ký `planner-candidate` ở staging và chạy kiểm thử, rồi đặt `AI_QUERY_ACTIVE_MODEL_PROFILE=planner-candidate` và phát hành `AI_QUERY_MODEL_POLICY_REVISION` mới. Giữ `AI_QUERY_PROMPT_VERSION` nếu không sửa prompt. `credential_env` chỉ là tên biến secret. Xoay giá trị của biến này tại secret manager và khởi động lại client. Cùng kiểu xoay key, cùng endpoint/project và quyền hiệu lực thì có thể giữ model policy revision.

Ví dụ biến môi trường cho tiến trình FastAPI tại staging. Ghi file JSON vào đường dẫn cấu hình thực tế và cấp `AI_QUERY_PROVIDER_KEY` qua secret của môi trường.

```powershell
$env:AI_QUERY_MODEL_PROFILES = 'D:/config/ai-query-models.json'
$env:AI_QUERY_ACTIVE_MODEL_PROFILE = 'planner-candidate'
$env:AI_QUERY_PROMPT_VERSION = 'planner-v1'
$env:AI_QUERY_MODEL_POLICY_REVISION = 'planner-policy-r2'
```

`profile_id` dùng để chọn cấu hình. `revision` định danh chính xác một bản profile. Tăng revision khi thay đổi model ID, endpoint hoặc cách gọi. Ưu tiên model ID có phiên bản cố định nếu provider hỗ trợ. Nếu chỉ có alias, theo dõi hành vi bằng smoke test định kỳ vì alias có thể đổi bản model phía provider dù cấu hình Portal giữ nguyên.

## 3. Chọn model linh hoạt trong mỗi lượt

1. Sau khi kiểm quyền, Orchestrator chốt policy revision và route đã được phép nhận dữ liệu. Thực hiện trước khi tra Question Bank. Replay idempotent trả lượt đã ghi theo route gốc. Mỗi lượt chạy với bản cấu hình bất biến đến khi hoàn tất.
2. Một profile chính cho Planner. `AnswerComposer` khi bật có thể trỏ model khác, kể cả provider khác, nếu đã được duyệt cho gói bằng chứng có số liệu và ghi chú. Quyền nhận metadata Planner không tự cấp quyền nhận toàn bộ evidence. Client chọn chức năng, backend chọn model theo cấu hình.
3. Với lỗi tạm thời như timeout, 429 hoặc 5xx, Orchestrator được chuyển sang đúng một profile dự phòng đã cấu hình nếu còn thời gian. Adapter vô hiệu hoặc kiểm soát retry SDK để tránh nhiều tầng retry. Tôn trọng thời hạn toàn lượt, trong đó Planner tối đa 20 giây kể cả fallback. Fallback nhận cùng scope nhưng dựng lại thông điệp vừa budget của profile mới.
4. Khi provider báo 401/403, model ID sai, schema không được hỗ trợ hoặc phản hồi sai hợp đồng, dừng lượt Planner và báo lỗi chuẩn hóa. Không tự chuyển sang gọi tự do để tiếp tục. Với lỗi `AnswerComposer`, giữ kết quả dữ liệu và câu theo mẫu của V1. Với cache hit, bỏ qua cả Planner lẫn kho dữ liệu.

V1 có thể phát hành theo môi trường. Khi cần canary production, chọn nhóm thử bằng cấu hình máy chủ. Không dùng chung kết quả Question Bank của nhóm thử với route ổn định. Có thể tắt lookup/duyệt ở nhóm thử để đo chất lượng model trực tiếp. Nếu bật bank cho nhóm thử, phải dùng policy revision riêng. Thay đổi profile chính/dự phòng hoặc prompt tạo phiên bản cache mới theo hợp đồng API.

## 4. Quy trình thay, phát hành và rollback

| Bước | Kiểm tra phải thực hiện |
|---|---|
| 1. Chốt loại thay đổi | Phân loại secret, model ID, endpoint, provider, prompt hay hợp đồng. Nâng đúng revision cần đổi và ghi bản cấu hình đang chạy để rollback |
| 2. Thêm ứng viên ở staging | Dùng secret theo môi trường, kiểm tra URL và phạm vi dữ liệu, khóa SDK, chạy thử schema của model mới với dữ liệu giả. Xác nhận hỗ trợ chế độ đã cấu hình, giới hạn input/output, timeout, metadata và cách xử lý lỗi |
| 3. Hồi quy đối chiếu baseline | Chạy cùng catalog, prompt và tập câu tiếng Việt về mã dim, tháng, cùng kỳ, hỏi tiếp, hỏi làm rõ, dữ liệu thiếu và từ chối. So sánh `action`, mã, kỳ và kết quả hiển thị thay vì so nguyên văn câu chữ. Giữ model/prompt cũ làm baseline |
| 4. Chặn lỗi trước khi phát hành | Mọi ca bắt buộc phải qua schema, validator nghiệp vụ và biên SQL. Kế hoạch lỗi dừng trước Reader. Test profile fallback, trường thừa, cắt JSON, 401, 429, timeout, policy revision và thiếu bằng chứng. Đặt ngân sách p95 và chi phí theo môi trường trước khi đo |
| 5. Phát hành | Đổi biến chọn profile và policy revision. Chạy readiness của cấu hình mới trước khi nhận traffic. V1 dùng rolling deploy hoặc restart có kiểm soát. Lượt đang chạy giữ snapshot cũ. Không cần thay dữ liệu nguồn |
| 6. Quan sát và rollback | Theo dõi `PLAN_INVALID`, `clarify` sai/thừa, p95, tỷ lệ fallback, token và chi phí. Ghi profile thực dùng cùng revision, phiên bản prompt và `request_id`. Quay về gói profile, prompt và policy tương thích đã kiểm tra nếu chất lượng suy giảm hoặc lỗi vượt ngưỡng |

Readiness không lộ secret, endpoint riêng hay prompt. Log dùng thông tin rút gọn gồm provider, profile/revision, model ID cấu hình, structured mode, độ trễ, usage và mã lỗi chuẩn hóa. Phần body, credentials và dữ liệu nghiệp vụ giữ ngoài log thường. Các ca sử dụng hai profile chạy bằng adapter giả trong CI và profile thật ở staging trước khi bật người dùng.
