# Lõi logic và hợp đồng model của CNKLHD AI Query

Tài liệu này đặc tả lớp model của AI Query trong `ai_service` FastAPI. Model nhận câu hỏi, ngữ cảnh đã lọc theo quyền và hợp đồng đầu ra. FastAPI giữ phiên, xác định phạm vi, kiểm tra kế hoạch, tính số liệu và chạy SQL chỉ đọc. V1 dùng **một Planner LLM**. Bước `AnswerComposer` có thể bật riêng ở giai đoạn mở rộng. [Kiến trúc backend](../docs/ARCHITECTURE.md) · [Cấu hình, thay model và rollback](MODEL-OPERATIONS.md)

## 1. Trách nhiệm và vị trí cài đặt

| Thành phần đích | Trách nhiệm |
|---|---|
| `ai_query/planner/` | Dựng draft từ `ContextBuilder` và `KeywordResolver`. `CapabilityResolver` kiểm đường đọc. Adapter nhận `PlanRequest` và trả `PlanResponse` đã kiểm tra kiểu |
| `ai_query/model/` | Nạp model profiles, xây adapter qua `ModelFactory`, chuẩn hóa lỗi/usage và quản lý fallback theo deadline |
| `ai_query/contracts/` | Pydantic v2 là nguồn chuẩn cho schema. Xuất JSON Schema có version và validate cả object lồng nhau |
| `ai_query/prompts/` | Lưu system prompt và ví dụ theo vai trò, có version. Ví dụ `planner/v1.md`, `answer/v1.md` |
| `ai_query/query/` | `PlanValidator`, compiler, registry và Reader. Lớp này chỉ nhận quyết định nghiệp vụ hợp lệ, tách biệt hoàn toàn với adapter |
| `ai_query/answer/` | `ResultBuilder` V1 dựng câu theo mẫu từ kết quả. Khi bật mở rộng, `AnswerComposer` chọn ý bằng chứng và `AnswerValidator` kiểm tra trước khi hiển thị |

Trong mã hiện có, `ai_service/services/llm_service.py` dùng `ChatOpenAI` và `with_structured_output(FeatureExtract)` cho trích xuất văn bản. Mẫu tích hợp LangChain có thể tái sử dụng về kỹ thuật. AI Query dùng hợp đồng, prompt và cấu hình `AI_QUERY_*` riêng. Các biến `LLM_*` hiện có thuộc luồng trích xuất văn bản.

```text
TurnOrchestrator khóa quyền, phiên bản và route của lượt
  → ContextBuilder + KeywordResolver + CapabilityResolver
  → Nếu cần Planner, dựng system prompt + câu hỏi nguyên văn + terms + draft + catalog
  → ModelFactory lấy adapter của profile được chọn
  → Adapter gọi provider → parse đầu ra → Pydantic kiểm tra kiểu
  → PlanValidator kiểm tra scope, mã, kỳ và registry
  → QueryCompiler / Reader chạy đường chỉ đọc
  → ResultBuilder tính và trình bày số liệu
  → AnswerComposer tùy chọn chọn ý từ bằng chứng → AnswerValidator
```

`ModelFactory` chỉ tạo client và schema wrapper. `TurnOrchestrator` sở hữu thời hạn toàn lượt. Một lớp điều phối duy nhất quyết định fallback. Model, prompt hay provider không thể bật route SQL mới, mở quyền hoặc sửa lịch sử.

## 2. Hợp đồng nội bộ Planner

`await planner.plan(request: PlanRequest) -> PlanResponse` chạy trong tiến trình FastAPI. `PlanRequest` có `request_id`, deadline tuyệt đối và các trường sau:

| Nhóm | Nội dung |
|---|---|
| Phiên bản | `contract_version`, `catalog_version`, `prompt_version`, `model_policy_revision` đã chốt cho lượt |
| Câu đang xử lý | `question` là nguyên văn hiện tại đã qua chính sách egress, `context_mode` đã resolve, `business_date` theo `YYYY-MM-DD` |
| Từ khóa | `resolved_terms[]`, `ambiguous_terms[]`, `unresolved_mentions[]`. Term resolved giữ `field`, `canonical_value`, `label`, `provenance=current/context/option/registry`. Term ambiguous giữ tập mã tương ứng đã lọc quyền. Unresolved ghi loại hoặc đoạn cần hiểu từ câu hiện tại |
| Dự thảo truy vấn | `query_draft` giữ `intent`, `source_key` hoặc `metric_id`, kỳ, phép so sánh, `resolved_terms` và `locked_fields`, cùng trường làm rõ khi có. Backend chiếu dữ liệu từ tối đa 4 lượt đủ quyền. Kế thừa từ một lượt gốc. Không gửi nguyên văn câu cũ, số liệu, ghi chú hay danh tính |
| `candidate_catalog` | `sources[]`, `metric_candidates[]`, `dimension_candidates[]` và `source_bindings[]`. Tối đa 3 fact và 12 mã mỗi nhóm. Kèm quan hệ FK, kiểu/kỳ và scope cần cho câu hiện tại |

`PlanResponse` có `request_id`, `contract_version`, `model_profile_revision` thực tế và `decision`. Quyết định buộc đủ `action`, `message`, `clarification`, `records`, `metric`, nhánh không dùng là `null`. `clarification` có `field`, `reason=missing/ambiguous` và `draft_patch` tùy chọn. `field` thuộc `metric_id`, `source_key`, `indicator_id`, `unit_id`, `product_id`, `volume_kind_id`, `scenario_id`, `measure_unit_id`, `period`, `comparison_basis`. `draft_patch` chỉ cho trường có kiểu trong `query_draft` như ý định/kỳ/chỉ tiêu/bộ lọc. Backend kiểm rồi mới ghép vào draft, giữ dữ kiện khi lượt kết thúc bằng `clarify`. Pydantic dùng strict và `extra=forbid`. `PlanValidator` kiểm quyền, mã, kỳ và trường đã khóa. [Ranh giới kiến trúc](../docs/SPEC.md#3-các-ranh-giới-bắt-buộc)

### Resolve từ khóa và rút gọn catalog

| Bước | Cách xử lý |
|---|---|
| Lập index | Từ `unique-values.json`, metric registry và alias đã duyệt. Lưu kiểu field, mã chuẩn và nhãn gốc. `SourceBinding` quyết định term này dùng được cho nguồn/cột nào |
| Chuẩn hóa | Unicode NFC, chữ thường, khoảng trắng và biên từ. Hỗ trợ chỉ mục phụ không dấu cho tiếng Việt. Ưu tiên đúng mã, nhãn có dấu, rồi alias hợp lệ. Giữ nhiều ứng viên nếu cùng mức. Không sửa giá trị hoặc nhãn gốc của DB |
| Xếp ứng viên | Giao giữa từ khóa, trường được phép, kỳ từ parser và chủ đề được hỗ trợ. Dùng cụm dài nhất hợp lệ. Giữ điều kiện đặc thù như “xăng” hoặc “kế hoạch” kể cả khi chưa chốt loại hoặc mã. Phạm vi rõ ở câu mới thay dữ kiện kế thừa tương ứng |
| Gửi Planner khi cần | Dùng một lời gọi để hiểu phần chưa giải được. Gửi cả nguyên văn lần hiện tại và cấu trúc đã tách. Backend đánh giá lại mã/nguồn model chọn qua cùng index. Khi không đủ căn cứ, hỏi đúng tên hoặc trường mơ hồ. Không mặc định chọn nguồn dự phòng không liên quan |

Ví dụ sau “Sản lượng Urê tháng 6/2026?”, draft đã có `metric_id`, `SP_URE` và kỳ tháng 6. Nút Cà Mau xác nhận `DV_PVCFC`. Nếu registry đủ trường, tiếp tục sang validate/compiler mà không gọi Planner lần nữa. Với “Còn lũy kế?”, payload mới chứa cụm nguyên văn, `comparison_basis` mới và các mã kỳ/đơn vị đã giữ từ lượt gốc. [Bảng ánh xạ schema](../docs/SCHEMA.md#ánh-xạ-trường-logic-sang-schema)

`comparison_basis` V1 dùng `month`, `month_yoy`, `ytd`, `ytd_yoy` theo registry. Ví dụ phần đầu vào của Planner khi cần phân giải câu nối tiếp:

```json
{
  "question": "Còn lũy kế?",
  "context_mode": "follow_up",
  "resolved_terms": [
    {"field": "unit_id", "canonical_value": "DV_PVCFC", "label": "Đạm Cà Mau", "provenance": "context"},
    {"field": "product_id", "canonical_value": "SP_URE", "label": "Urê", "provenance": "context"},
    {"field": "comparison_basis", "canonical_value": "ytd", "label": "Lũy kế", "provenance": "current"}
  ],
  "ambiguous_terms": [],
  "unresolved_mentions": [],
  "query_draft": {
    "intent": "metric",
    "metric_id": "ure_production_actual",
    "period": {"year": 2026, "month": 6},
    "locked_fields": ["metric_id", "period", "unit_id", "product_id", "comparison_basis"]
  }
}
```

| Nhánh quyết định | Giới hạn |
|---|---|
| `clarify` / `reject` | `message` tối đa 320 ký tự. Backend dựng câu hỏi và lựa chọn từ draft cùng registry hiện hành |
| `records` | `source_key`, 1–10 khóa cột, tối đa 8 `{field,value}` theo binding, `from`, `to`, `limit`. Nguồn theo thời gian cần hai mốc, riêng `dim_ngay` cho phép bỏ cả hai. Khoảng từ năm 1900 đến 2100, tối đa 367 ngày. Mặc định 25, tối đa 100 dòng |
| `metric` | `metric_id`, `period={year,month}`, `units[]`, `scenario_id?`, `comparison_basis?`, `include_notes`, `explanation_requested`. Registry quyết định các tổ hợp hợp lệ. Câu hỏi “vì sao” đặt `explanation_requested=true` |

## 3. Giao diện adapter và cách gọi model

`ModelFactory` chọn adapter từ danh sách nhà cung cấp đã đăng ký. Khởi tạo client theo `(profile_id, profile_revision)` trong mỗi tiến trình. Schema wrapper có thể tái sử dụng theo `(profile_id, profile_revision, role, contract_version)`. Request dùng chung client bất biến, thông điệp và deadline riêng mỗi lượt. Dùng thời hạn tuyệt đối từ đồng hồ monotonic của tiến trình để tính thời gian còn lại trước mỗi lần gọi.

```python
class StructuredModelAdapter(Protocol):
    async def invoke_structured(
        self,
        messages: Sequence[BaseMessage],
        schema: type[BaseModel],
        *,
        deadline: float,
    ) -> StructuredCallResult: ...
```

`StructuredCallResult` mang object đã parse cùng metadata cung cấp được như usage, request ID của provider và lý do kết thúc. Adapter xử lý khác biệt SDK và chuẩn hóa lỗi. Tầng gọi luôn ép qua `schema.model_validate(..., strict=True)` và kiểm tra nghiệp vụ. Giới hạn kích thước trước parse, chấp nhận đúng một JSON object hoàn chỉnh. Bất kỳ từ chối, output bị cắt, sai schema hoặc sai ngữ nghĩa đều dừng trước Reader.

| Chế độ | Cài đặt |
|---|---|
| `native_schema` | Ưu tiên khi endpoint và model hỗ trợ schema response. Với `ChatOpenAI`, dùng `with_structured_output(ProviderSchema, method="json_schema")` theo capability đã kiểm tra. Adapter gửi wire schema tương thích với provider. Pydantic và kiểm tra ngữ nghĩa vẫn chạy độc lập. [ChatOpenAI structured output](https://docs.langchain.com/oss/python/integrations/chat/openai#structured-output) |
| `json_object` | Dành cho endpoint đã kiểm thử có JSON mode nhưng chưa nhận JSON Schema. Với endpoint hỗ trợ OpenAI Chat Completions, adapter có thể bind `response_format={"type": "json_object"}` trên `ChatOpenAI` và yêu cầu đúng một object trong thông điệp. Backend parse JSON và áp cùng hợp đồng vì JSON hợp lệ về cú pháp vẫn có thể sai schema. [Structured Outputs và JSON mode](https://developers.openai.com/api/docs/guides/structured-outputs) |

Wire schema có thể chuyển cú pháp sang tập con provider hỗ trợ, chẳng hạn cách biểu diễn `null`. Adapter không được đổi ý nghĩa, tự điền `action`, sửa mã dim hoặc tự bỏ khóa lạ. Ưu tiên root object với các khóa bắt buộc và nhánh nullable. Nếu provider không biểu diễn được wire schema, chỉ dùng `json_object` khi profile đó đã nghiệm thu. Cả hai chế độ đều dùng các quy tắc readiness và lỗi trong [Vận hành model](MODEL-OPERATIONS.md).

### Khi nào viết adapter mới?

| Nhà cung cấp hoặc endpoint | Quyết định thiết kế |
|---|---|
| OpenAI API hoặc gateway có giao thức OpenAI tương thích đã kiểm thử | Dùng adapter `openai_compatible` dựa trên `langchain-openai` và cấu hình `base_url`, credential, model ID, structured mode. Kiểm tra từng endpoint vì khả năng xử lý schema, token và lỗi có thể khác nhau |
| Gemini qua API native | Đăng ký adapter `google_genai` với `langchain-google-genai` sau khi chốt dependency. Map credential và output mode theo SDK, kiểm tra schema thực tế bằng cùng tập fixture. [Tích hợp Gemini và structured output](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai#structured-output) |
| Provider khác hoặc endpoint tự host | Nếu đã qua kiểm thử giao thức tương thích thì khai báo profile trên adapter sẵn có. Nếu đổi giao thức, kiểu xác thực, định dạng phản hồi hoặc semantics của lỗi, thêm adapter tương ứng. Lõi truy vấn vẫn dùng `PlanResponse` |

SDK resize ngân sách input/output theo capability đã khai báo. Cấu hình khởi điểm của Planner tối đa 8.000 token đầu vào, 1.024 token đầu ra và 20 giây cho cả bước model. Backend ưu tiên loại lịch sử cũ và ứng viên xếp hạng thấp để vừa ngân sách, giữ câu hỏi, các trường bắt buộc và các mã cần phân biệt. `temperature` chỉ gửi khi provider hỗ trợ. Nghiệm thu theo quyết định đã chuẩn hóa và kết quả nghiệp vụ.

## 4. Prompt và đường trả lời

| Phần | Nhịp thay đổi |
|---|---|
| **System prompt Planner** | Giữ vai trò, phạm vi CNKLHD, luật về kỳ và trường cần làm rõ, cách chọn `records`/`metric`/`clarify`/`reject` và vài ví dụ chuẩn. Dùng cùng version cho model tương thích. Tăng version khi hành vi mong muốn thay đổi |
| **Ngữ cảnh runtime** | Backend chuyển câu hiện tại, terms, draft và catalog dưới dạng cấu trúc. Khi catalog thiếu ứng viên, kiểm resolver hoặc binding trước. Field đã xác thực được khóa, Planner không đặt lại thành trạng thái thiếu |
| **Wire instructions** | Thuộc adapter. Ví dụ cách bật JSON mode, nhắc chỉ xuất một object hoặc ánh xạ loại message. Chỉ đổi lớp này khi provider có cách truyền yêu cầu khác |
| **Câu trả lời V1** | `ResultBuilder` lấy số liệu đã tính, `data_gaps` và `next_step` để trả phần biết được, nói rõ khoảng thiếu và hỏi đúng thông tin cần xác nhận |
| **AnswerComposer tùy chọn** | Dùng prompt và profile riêng, nhận `EvidenceBundle` đã qua quyền, chỉ trả cấu trúc chọn ý có ID. Backend dựng số và kết luận từ bằng chứng. Khi bước này lỗi, giữ kết quả V1 |

- Câu thiếu nhà máy, kỳ hoặc mốc đối chiếu mà việc đoán có thể đổi kết quả phải trả `clarify` đúng một trường. Câu “vì sao?” với metric xác định được đặt `explanation_requested=true`. FastAPI kiểm tra có nguồn ghi chú được phép đọc rồi xác định dữ liệu, độ phủ và mức bằng chứng.
- Khi diễn giải, chỉ nêu ngày thiếu cụ thể đã được đối chiếu. Tài liệu do người dùng cung cấp giữ trạng thái chưa đối chiếu. Câu hỏi, lịch sử và nhãn nghiệp vụ là dữ liệu đầu vào. Planner và Composer không có DB tool hoặc cơ chế tự sửa SQL. [Cách trả lời khi thiếu dữ liệu](ANSWERING.md#thiếu-ở-đâu-cần-thêm-gì-cần-xác-nhận-gì)

**Fine-tuning là lựa chọn sau khi đo được lỗi lặp lại.** Đầu tiên kiểm tra profile có nhận schema, rồi kiểm tra catalog/alias, ví dụ và prompt. Nếu model vẫn thường xuyên chọn sai metric, hỏi thừa hoặc diễn đạt sai trên tập kiểm thử độc lập, cân nhắc fine-tune với dữ liệu đã khử thông tin nhạy cảm và được duyệt. Bản fine-tune trở thành một `model_id`/profile mới và đi qua cùng bộ nghiệm thu. Số liệu mới, độ phủ và nguyên nhân vẫn đến từ dữ liệu runtime.
