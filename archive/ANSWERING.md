# Hiển thị kết quả và hỏi đáp CNKLHD AI Query

## Hiện trạng và phạm vi phát hành

| Thành phần | Hiện có hoặc dự kiến |
|---|---|
| Tab **Query Beta** của Portal, đối chiếu ngày 08/12/2026 | Mã nguồn tại thời điểm đối chiếu có giao diện chat, câu hỏi làm rõ, trả lời văn bản, bảng, biểu đồ và ghi chú theo chế độ. Nhánh AI phụ thuộc cấu hình chạy và tài khoản. Phiên hỏi tiếp lưu trong bộ nhớ theo `sessionId` và tài khoản. Chưa xác minh trạng thái bật trên môi trường đang vận hành |
| Demo local trong `demo/` | SQLite có snapshot cho lượt có kết quả. Lượt làm rõ chỉ lưu tên trường và lý do. Câu trả lời ngắn có thể mất phần câu gốc, nút chỉ điền draft và khả năng phục vụ theo chủ đề chưa được tách thành bước kiểm riêng |
| AI Query V1 theo đặc tả | FastAPI điều phối ngữ cảnh, làm rõ có trạng thái, kiểm khả năng phục vụ, đọc chỉ đọc và hiển thị bảng. Preset có thể kèm biểu đồ đã cấu hình |
| Mở rộng sau V1 | Thêm bước LLM chọn ý để diễn giải khi đã có bằng chứng và kiểm tra đầu ra |

Các đường dẫn tệp Query Beta trước đây không còn trong checkout hiện tại. Dùng hợp đồng hiển thị V1 bên dưới khi triển khai giao diện đích.

## Cách hiển thị trong V1

| Dữ liệu trả về | Cách hiển thị |
|---|---|
| `metric` có một kết quả chính | Một câu trả lời trực tiếp với giá trị, đơn vị tính, kỳ, nhà máy và kịch bản. Mở phần chi tiết để xem bảng kỳ tháng, cùng kỳ và lũy kế |
| `metric` có nhiều đơn vị hoặc kỳ | Bảng so sánh theo đơn vị và kỳ, kèm chênh lệch tuyệt đối, phần trăm hợp lệ và độ phủ. Câu tóm tắt chọn chỉ tiêu chính mà người dùng hỏi |
| `records` | Bảng cột động từ `columns[]` và hàng từ `rows[]`. Hiển thị số dòng đang xem và thông báo khi `truncated=true`. Số đang thấy trong bảng không được trình bày như tổng của cả kỳ |
| `notes` | Khối ghi chú mở rộng theo ngày và nhà máy. Mỗi mục kèm `report_code` và `code_id` để đối chiếu. Hiển thị riêng khi có ghi chú nhưng chưa đủ căn cứ giải thích biến động |
| `clarify` / `reject` | `clarify` hỏi một dữ kiện và cho gửi ngay bằng nút hoặc gõ tự do. `reject` nêu rõ chủ đề chưa được phục vụ hoặc không thể hoàn tất việc làm rõ |
| `no_data` / lỗi | Nếu truy vấn thành công nhưng không có hàng phù hợp, nêu phạm vi đã tra. Nếu lỗi truy cập nguồn, hiện thông báo lỗi cùng `request_id`. Giữ `0`, `null` và kỳ có một phần dữ liệu là các trạng thái khác nhau |
| Question Bank | Dùng lại cùng cách trình bày, ghi rõ xuất xứ kết quả đã duyệt và kỳ dữ liệu. Cache hit không gọi lại model hay kho số liệu |

Giao diện định dạng số theo `vi-VN`, giữ đơn vị và độ chính xác nghiệp vụ. Ngày hiển thị theo ngày nghiệp vụ, API vẫn dùng `YYYY-MM-DD`. Với `partial`, hiển thị rõ số ngày có dữ liệu trên số ngày kỳ vọng. Khi kỳ so sánh không đủ, để trống tỷ lệ và ghi lý do. Khi mẫu số bằng 0, chỉ hiện chênh lệch tuyệt đối nếu cả hai kỳ đầy đủ. Thứ tự mặc định là **trả lời ngắn → phạm vi và độ phủ → bảng → ghi chú nguồn**.

**Ví dụ từ bản dump đã đối chiếu.** Với câu “Sản lượng Urê thực tế của Đạm Cà Mau tháng 6/2026 so với cùng kỳ?”, phần chat hiển thị “Đạm Cà Mau sản xuất **86.322,330 tấn Urê** trong tháng 6/2026, tăng **7,19%** so với tháng 6/2025. Cả hai kỳ có số liệu **30/30 ngày**.” Bảng chi tiết có giá trị kỳ trước **80.532,463 tấn** và chênh lệch **5.789,867 tấn**. Nếu cùng thread người dùng hỏi “Còn lũy kế?”, V1 giữ nhà máy, chỉ tiêu, kịch bản và tháng kết thúc, rồi hiển thị **455.688,283 tấn · 179/181 ngày**. Tỷ lệ lũy kế cùng kỳ để trống vì thiếu ngày đối chiếu. [Ví dụ mapping](../docs/SCHEMA.md#ví-dụ-cấu-hình-chỉ-tiêu-và-kiểm-tra)

Biểu đồ của preset dùng cột cho các kỳ rời rạc hoặc đường cho chuỗi thời gian có trong API. Tách tháng và lũy kế, mỗi trục cùng đơn vị đo. Kỳ `null` là khoảng trống, kỳ `partial` có nhãn độ phủ. [Hiển thị số liệu nhanh](UI-SPEC.md#truy-vấn-thường-dùng)

## Pipeline hỏi đáp và hỏi tiếp

```text
Câu hỏi + snapshot hợp lệ hoặc draft làm rõ
  → Resolve mã, keyword, kỳ và phạm vi
  → Kiểm tổ hợp nguồn/chỉ tiêu có thể phục vụ
      ├─ Chủ đề chắc chắn không hỗ trợ → reject/unsupported_subject
      └─ Có đường khả thi → cache nếu độc lập, Planner nếu cần
          ├─ Thiếu dữ kiện → lưu draft + câu hỏi → nhận option_id hoặc answer_text
          ├─ Vẫn mơ hồ sau khi diễn đạt lại → reject/clarification_unresolved
          └─ Đủ dữ kiện → validate → đọc một lần → kết quả hoặc no_data
```

| Tín hiệu / trạng thái | Cách xử lý |
|---|---|
| `auto` có tham chiếu rõ | “Còn lũy kế?”, “so với cùng kỳ?”, “còn tháng 7?” dùng snapshot `ok/no_data` của chính người gửi trong mạch hiện tại. Nếu sau câu độc lập bị từ chối về xăng không còn lượt gốc hợp lệ, hỏi làm rõ hoặc nhắc xăng chưa được hỗ trợ. Không lấy nhầm snapshot Urê trước đó. `follow_up` cho chỉ định lượt gốc hợp lệ nếu muốn quay lại |
| Đề tài mới hoặc xung đột với snapshot | “Sản lượng xăng” sau câu hỏi Urê giữ chủ đề xăng. `auto` bắt đầu draft mới. Áp dụng cả khi `answer_text` nêu chủ đề mới rõ ràng và không trả lời trường đang hỏi. Kiểm khả năng đọc xăng trước khi hỏi nhà máy |
| Draft mở | Trường đã có được đánh dấu `confirmed` hoặc `resolved`; dùng cùng dữ kiện đã lưu khi nhận “Cà Mau”. Backend hỏi theo thứ tự của registry. Chỉ hiện lựa chọn còn tương thích với chủ đề, slot đang hỏi và quyền |
| Có tiến triển | Sau mỗi câu trả lời được xác thực, đóng ID cũ và hoặc đọc dữ liệu, hoặc phát ID mới cho trường còn lại. Chọn lại giá trị đã biết hoặc nhập văn bản không làm giảm mơ hồ thì tính là không tiến triển |
| Không tiến triển | So cùng trường, tập mã ứng viên và dữ kiện đã xác nhận. Lần đầu trả một câu diễn đạt mới kèm ví dụ hoặc danh sách hẹp hơn nếu chứng minh được. Lần sau dừng với `clarification_unresolved`, nêu cách viết lại câu đầy đủ và không mở prompt mới |
| Hết hạn hoặc lựa chọn đổi | `409 CLARIFICATION_STALE` khi người dùng còn quyền vào thread. Không giải mã option cũ thành trường mới. Với lỗi tạm thời, giữ draft và lượt replay theo cùng key. Sau khi làm mới, retry lỗi terminal bằng key mới nếu draft vẫn còn hợp lệ |

Trạng thái làm rõ giữ cho từng người trong thread chung. Câu mới tường minh hoàn tất hoặc một phản hồi được xác thực sẽ thay trạng thái tương ứng khi finalize. Người khác có thể đọc câu hỏi theo scope nhưng không tiêu thụ lựa chọn của chủ lượt. [Payload trả lời làm rõ](API-AND-TESTS.md#hợp-đồng-http-tối-thiểu)

- “Vì sao giảm?” khi đã xác định được metric và kỳ trở thành yêu cầu giải thích biến động. Planner đánh dấu yêu cầu này. FastAPI chạy metric và chỉ lấy bằng chứng bổ sung nếu có nguồn đã đăng ký và được phép đọc. [Xử lý khi thiếu dữ liệu nguyên nhân](#hỏi-tự-nhiên-khi-chưa-có-dữ-liệu-nguyên-nhân)
- V1 gọi planner một lần trên đường thông thường, rồi `ResultBuilder` sinh câu Việt từ mẫu đã duyệt. Nhánh lỗi nhà cung cấp có thể dùng fallback profile theo hợp đồng planner. SQL, số liệu và tỷ lệ do backend kiểm soát. Hỏi đáp nhiều lượt không đòi hỏi thêm model thứ hai. [Hợp đồng planner và profile model](MODEL.md)

## Hỏi tự nhiên khi chưa có dữ liệu nguyên nhân

Có thể phát hành hỏi đáp tiếng Việt chỉ với fact và dim. Sau “Cà Mau làm được bao nhiêu Urê tháng 6/2026?”, câu “So với năm ngoái thì sao?” và “Sao lại tăng?” dùng mã, đối tượng và kỳ đã xác thực nếu backend nhận diện được là hỏi nối tiếp. `ResultBuilder` trình bày số và phần bằng chứng thực sự có.

| Tình huống | Luồng xử lý và kết quả |
|---|---|
| Chỉ hỏi số liệu hoặc chênh lệch | Giải mã đơn vị, chỉ tiêu, kỳ và mốc so sánh. Đọc fact và tính bằng metric đã đăng ký. Trả số, đơn vị và độ phủ phù hợp |
| Hỏi số liệu kèm “vì sao”, nguồn ghi chú chưa được cấu hình hoặc không có ghi chú phù hợp | Vẫn đọc fact và trả phần số liệu nếu có. Khi có kết quả số, trả `status=ok` và `explanation.status=insufficient_evidence`. Câu trả lời cho biết dữ liệu hiện có chưa xác định được nguyên nhân |
| Hỏi “vì sao giảm?” nhưng dữ liệu cho thấy tăng | Nêu kết quả thực tế theo mốc so sánh đã giải. Giữ nguyên phạm vi và trả lời theo số đã kiểm tra. Nếu mốc so sánh đang mơ hồ, hỏi lại trước khi nhận định chiều biến động |
| Có chuỗi ngày hoặc sản phẩm đã chuẩn hóa | Có thể chỉ ra biến động **tập trung ở đâu** nếu có phép phân rã đã đăng ký và dữ liệu đủ. Đây là mô tả đóng góp theo số liệu. Phần giải thích **vì sao xảy ra** vẫn yêu cầu bằng chứng trực tiếp |
| Nguồn đã cấu hình nhưng truy vấn lỗi | Áp hợp đồng lỗi nguồn hiện hành. Lỗi chạy SQL không được diễn giải thành không có ghi chú hay không có dữ liệu |
| Có bằng chứng trực tiếp đã duyệt | Trả `explanation.status=supported`, dẫn nguồn và gắn đúng nhà máy, kỳ và chỉ tiêu. Ghi chú trùng, cùng thời điểm hoặc ghi sự kiện chung chỉ làm ngữ cảnh |

**Ví dụ giả định chưa có bằng chứng nguyên nhân.** Người dùng hỏi “Tháng 6/2026 Đạm Cà Mau làm được bao nhiêu Urê, sao lại tăng so với năm ngoái?”. Câu trả lời có thể là “Đạm Cà Mau sản xuất **86.322,330 tấn**, tăng **5.789,867 tấn (+7,19%)** so với tháng 6/2025. Dữ liệu hiện có cho thấy mức tăng, nhưng chưa đủ căn cứ để xác định nguyên nhân.” Số liệu lấy từ ví dụ đã đối chiếu. Điều kiện thiếu bằng chứng trong ví dụ là tình huống giả định, vì dump có dòng ghi chú cho kỳ này.

Kiến thức chung của model có thể giúp hiểu cách diễn đạt và các thuật ngữ. Máy chủ chỉ gắn nguyên nhân cho một nhà máy khi có bằng chứng đủ điều kiện. Nếu người dùng muốn biết **cần kiểm tra gì**, có thể nêu nguồn đối chiếu như nhật ký vận hành, số ngày chạy máy và kế hoạch bảo dưỡng dưới dạng thông tin cần xác minh. Các mục đó không được ghi thành nguyên nhân của kỳ đang hỏi.

## Thiếu ở đâu, cần thêm gì, cần xác nhận gì

### Phân loại trước khi dựng câu trả lời

| Tình huống | Backend xác định từ đâu | Câu trả lời và bước tiếp theo |
|---|---|---|
| Chưa rõ ý hỏi | Thiếu nhà máy, kỳ, chỉ tiêu, kịch bản hoặc mốc so sánh trong câu hỏi và thread. Hoặc có nhiều mã phù hợp | `clarify`. Hỏi đúng một thông tin có thể đổi kết quả. Ví dụ “Bạn muốn xem số tháng này hay so với cùng tháng năm ngoái?” |
| Chủ đề nêu rõ nhưng môi trường chưa có nguồn/template | Kiểm capability đã bật theo môi trường, tổ hợp trường và scope. Từ khóa có thể tồn tại trong dim | `reject/unsupported_subject`. Ví dụ “Môi trường này chưa hỗ trợ truy vấn sản lượng xăng”. Không đề xuất chọn nhà máy đạm |
| Có số nhưng thiếu độ phủ | Registry cho tập ngày kỳ vọng. SQL trả số ngày có dòng, có số hữu hạn và trạng thái theo ngày trong phạm vi đã cấp quyền | `ok` và báo số tạm tính. Hiện phần thiếu theo nhà máy, kỳ và chỉ tiêu. Chỉ nêu ngày cụ thể nếu đã đối chiếu được. Nếu cần số chính thức, ghi rõ dữ liệu nào cần bổ sung |
| Đủ kỳ hiện tại nhưng kỳ đối chiếu thiếu | Cùng đơn vị, chỉ tiêu và kịch bản, kỳ gốc chưa đủ độ phủ hoặc mẫu số bằng 0 | Trả số kỳ hiện tại. Nêu giới hạn của phép so sánh và hỏi có muốn đổi mốc nếu có lựa chọn phù hợp. Tách mẫu số bằng 0 khỏi dữ liệu thiếu |
| Kỳ không có số đo | Truy vấn hợp lệ và thành công, nhưng không có dòng phù hợp hoặc các dòng liên quan không có giá trị hữu hạn | `no_data`. Nêu phạm vi đã tra và phân biệt không có dòng với có dòng nhưng trống giá trị, nếu Reader xác định được. Có thể đề nghị kiểm tra kỳ khác, giữ câu hỏi ban đầu làm ngữ cảnh |
| Thiếu bằng chứng nguyên nhân | Số liệu đã đọc nhưng thiếu ghi chú hoặc ghi chú chưa chứng minh mối liên hệ | Trả phần số liệu và trạng thái `insufficient_evidence`. Nêu loại tài liệu cần đối chiếu theo chỉ tiêu, kỳ và nhà máy. Có thể mời người dùng cung cấp mã báo cáo hoặc trích đoạn |
| Cần xác nhận quy ước nghiệp vụ | Registry đang chờ phê duyệt cấp quan sát, đơn vị tính hoặc cách gộp | Chỉ trả phần đã xác minh. Nêu điểm cần chủ dữ liệu xác nhận. Việc người dùng chọn kỳ hoặc nhà máy không làm thay đổi quy ước đã đăng ký |
| Lỗi thực thi hoặc quyền | Timeout, nguồn lỗi, phiên hết hạn hoặc scope không đủ | Trả đúng mã lỗi API và lựa chọn thử lại nếu phù hợp. Không kết luận rằng kỳ này không có dữ liệu từ lỗi hệ thống |

### Pipeline V1

```text
Câu hỏi và ngữ cảnh được phép
  → Planner đánh dấu thông tin cần làm rõ hoặc đề xuất kế hoạch
  → Validator kiểm tra phạm vi, kiểu dữ liệu và quy tắc metric
  → Reader đối chiếu quan sát với lịch và kỳ kỳ vọng
  → ResultBuilder tạo data_gaps và next_step
  → Trả phần đã biết, nêu điểm thiếu, thêm một bước tiếp theo phù hợp
```

1. Với tham số còn mơ hồ, backend chọn trường cần làm rõ và có thể dùng đề xuất của Planner sau kiểm tra. Khi đã chạy được và phần thiếu thuộc dữ liệu nguồn, trả kết quả trước rồi đề nghị bước bổ sung.
2. Với thiếu dữ liệu theo ngày, đối chiếu lịch được metric đăng ký với các hàng thuộc đúng phạm vi. Phân biệt `row_absent` và `value_unavailable` khi truy vấn có thể chứng minh. Đếm số ngày thiếu theo kỳ. Chỉ gửi khoảng thiếu cụ thể khi Reader tính được từ lịch và dữ liệu, tối đa 10 khoảng mỗi mục. Nếu chỉ có số đếm, nêu `179/181 ngày` và số ngày còn thiếu, không gán vào ngày cụ thể. Ngày có dữ liệu gần nhất của toàn bảng không tự đại diện cho một nhà máy hoặc một chỉ tiêu.
3. FastAPI tạo `data_gaps` và một `next_step` theo `SPEC.md`. Hướng xử lý lấy từ registry hoặc trường cần làm rõ. Đề xuất một kỳ thay thế cụ thể khi backend đã xác minh kỳ đó có dữ liệu đúng phạm vi. Yêu cầu bổ sung nhật ký hoặc báo cáo nên ghi rõ ngày, nhà máy và chỉ tiêu cần đối chiếu. Nếu không có hành động hữu ích thì dừng ở phần giới hạn.
4. Khi người dùng trả lời, lưu thông tin đã xác nhận về ý hỏi trong thread rồi dựng lại kế hoạch theo quyền và phiên bản dữ liệu hiện tại. Mã báo cáo hoặc trích đoạn do người dùng đưa được gắn nhãn **người dùng cung cấp, chưa đối chiếu** cho đến khi tìm được bằng chứng qua nguồn được duyệt. Dữ liệu bổ sung không tự cập nhật PostgreSQL nghiệp vụ, không tạo `approved_cause` và không đủ điều kiện đưa vào Question Bank dưới dạng kết luận đã xác minh.

**Ví dụ về khoảng thiếu:** “Lũy kế Urê Đạm Cà Mau đến hết tháng 6/2026 hiện là **455.688,283 tấn**, có số liệu **179/181 ngày**. Còn thiếu số của **2 ngày** trong kỳ tháng 1–6, nên đây là số tạm tính. Để chốt lũy kế, cần bổ sung bản ghi sản lượng của hai ngày còn thiếu.” Ví dụ chỉ dùng độ phủ đã đối chiếu, chưa gán ngày cụ thể.

**Ví dụ về bằng chứng cần bổ sung:** “Sản lượng đã tăng so với cùng kỳ. Dữ liệu hiện tại chưa xác định được nguyên nhân. Để đối chiếu, cần nhật ký vận hành hoặc báo cáo dừng máy của Đạm Cà Mau trong tháng 6/2026. Nếu bạn có mã báo cáo hoặc đoạn liên quan, có thể bổ sung ở lượt sau.” Tài liệu được đề nghị là nguồn kiểm chứng, không hàm ý đã xảy ra việc dừng máy.

## Bước diễn giải bằng model khi mở rộng

1. Sau khi Reader đóng giao dịch, `ResultBuilder` tạo `EvidenceBundle` trong FastAPI. Mỗi mục có `evidence_id`, loại (`metric_value`, `comparison`, `coverage`, `report_note`, `approved_cause`), dữ liệu chuẩn hóa và tham chiếu nguồn. Chỉ cấp `approved_cause` khi nội dung nguồn và mối liên hệ đã được chủ dữ liệu xác nhận hoặc có quy tắc nghiệp vụ đã duyệt. Gói gồm câu hỏi, phạm vi đã xác thực và bằng chứng của chính lượt đó.
2. `AnswerComposer` dùng prompt và profile cấu hình riêng, có thể dùng cùng nhà cung cấp hoặc model khác đã được phép nhận dữ liệu. Chỉ gọi cho yêu cầu cần diễn giải khi còn ngân sách, giới hạn 6 giây và trong deadline toàn lượt. Model trả danh sách tối đa 5 ý dưới dạng `{template_key, evidence_ids}`. Ví dụ `trend` cần một mục `comparison`, `quote_note` cần `report_note`, `cause` cần `approved_cause`. Backend giữ quyền dựng câu Việt và lấy mọi con số trực tiếp từ bằng chứng.
3. `AnswerValidator` kiểm tra schema, giới hạn, loại bằng chứng, scope và ID thuộc gói. Câu xu hướng chỉ dùng phép so sánh hợp lệ. Trích dẫn ghi chú lấy nguyên văn từ đoạn đã cấp phép. Khi model thiếu bằng chứng, trả ID không hợp lệ hoặc hết giờ, dùng phần trả lời theo mẫu cùng bảng số liệu. Lỗi đọc DB vẫn trả trạng thái lỗi nguồn.
4. `AnswerComposer` không có DB tool, quyền chạy SQL hoặc truy cập lịch sử khác. Câu trả lời chỉ dùng bản ghi đã qua quyền của FastAPI. Lưu phiên bản prompt và model policy của bước diễn giải cùng kết quả. Khi bước này được bật, phiên bản chính sách diễn giải phải nằm trong bộ khóa Question Bank trước khi tra cache để vô hiệu hóa câu đã duyệt theo chính sách cũ.

## Tiêu chí nghiệm thu giao diện và hội thoại

| Ca kiểm tra | Kỳ vọng |
|---|---|
| Câu có đủ đơn vị, kỳ, chỉ tiêu | Trả câu ngắn và bảng đúng phạm vi, có đơn vị và nguồn |
| Câu thiếu nhà máy hoặc có nhiều đối tượng tham chiếu | Hỏi làm rõ. Lượt tiếp theo trong cùng thread kế thừa các trường đã xác thực, thread khác không kế thừa |
| Giá trị `0`, `null`, tháng thiếu ngày | Phân biệt giá trị 0, thiếu dữ liệu và số liệu một phần. Mẫu số 0 hoặc kỳ thiếu không sinh phần trăm |
| Số liệu khác phiên bản | Hiển thị phiên bản của lượt và không dùng Question Bank cũ khi khóa phiên bản đổi |
| Câu “bao nhiêu và vì sao?” khi chỉ có fact | Trả `ok` với số liệu nếu metric có kết quả. `explanation.status=insufficient_evidence`, vẫn hiển thị bảng. Không cần bật nguồn ghi chú để phát hành hỏi đáp |
| Câu hỏi mặc định “giảm” nhưng kỳ đối chiếu tăng | Câu trả lời phản ánh chiều biến động thực tế sau khi kiểm tra mốc. Khi mốc chưa rõ, hỏi lại |
| Chỉ có `179/181` và chưa xác minh danh sách ngày thiếu | Nêu độ phủ, số ngày thiếu và dữ liệu cần bổ sung. Không liệt kê ngày thiếu cụ thể |
| Người dùng cung cấp trích đoạn chưa đối chiếu | Hiện nhãn nguồn người dùng. Phân tích có điều kiện, chưa ghi nguyên nhân đã xác nhận và chưa đưa kết luận vào Question Bank |
| Ghi chú không liên hệ trực tiếp với biến động | Hiển thị bằng chứng theo nguồn, chưa kết luận nguyên nhân |
| LLM diễn giải hết giờ hoặc tham chiếu ID ngoài gói | Trả câu theo mẫu, giữ truy vấn và dữ liệu đã xác thực. Không chạy SQL lần nữa |
| Biểu đồ preset gặp giá trị thiếu hoặc khác đơn vị | Dữ liệu thiếu tạo khoảng trống. Tách đơn vị đo và giữ bảng để đối chiếu |
