# Schema dữ liệu cho CNKLHD AI Query

Danh mục được sinh từ snapshot chỉ đọc `dbtest-ai-query-20261210084048.dump` của `dbtest` ngày 10/12/2026. Có **29 bảng, 2 view, 13 dim và 7 fact**. Bảy fact có **167.845 dòng**.

| Tệp | Nội dung |
|---|---|
| [Từ điển cột](COLUMNS.md) | Kiểu PostgreSQL, NULL, PK/FK và ý nghĩa từng cột trên 31 quan hệ |
| [Schema JSON](notebook/data/schema.json) | DDL, tên vật lý, mô tả cột, khóa, index và hợp đồng ngày để nạp bằng code |
| [Giá trị cố định](notebook/data/unique-values.json) | Mã–nhãn, giá trị phân biệt, số lần xuất hiện và NULL trong 12 dim phân loại |
| [Đối soát bản dump](snapshot-audit.json) | Số dòng, NULL và thống kê ngày theo bảng để đối soát lô dữ liệu |

```text
public
├── dim_ngay + 12 dim phân loại ── 7 fact nghiệp vụ
├── reports ── report_products, report_capacity, report_notes
├── bao_cao_san_luong_ton_kho
├── qtks_plan_indicator ── qtks_monthly_plan ── hai view QTKS
└── quản trị ── qtks_monthly_plan_history, data_entry_auth
```

## Dim và ánh xạ bộ lọc

| Dim | Mã nối | Thuộc tính chính |
|---|---|---|
| `dim_ngay` | `ID_NGAY` | `NGAY_GIO`, `NAM`, `THANG`, `QUY` |
| `dim_don_vi` | `ID_DON_VI` | `TEN_DON_VI` |
| `dim_don_vi_tinh` | `ID_DON_VI_TINH` | `TEN_DON_VI_TINH` |
| `dim_kich_ban` | `ID_KICH_BAN` | `TEN_KICH_BAN` |
| `dim_loai_san_luong` | `ID_LOAI_SAN_LUONG` | `LOAI_SAN_LUONG` |
| `dim_san_pham` | `ID_SAN_PHAM` | `TEN_SAN_PHAM`, `NHOM` |
| `dim_nguon_san_luong` | `ID_NGUON_SAN_PHAM` | `TEN_NGUON_SAN_PHAM` |
| `dim_nguon_tieu_hao` | `ID_NGUON_TIEU_HAO` | `TEN_NGUON_TIEU_HAO` |
| `dim_muc_dich` | `ID_MUC_DICH` | `TEN_MUC_DICH` |
| `dim_chi_tieu` | `ID_CHI_TIEU` | Tên, loại, kiểu giá trị, đơn vị tính |
| `dim_linh_vuc` | `ID_LINH_VUC` | `TEN_LINH_VUC` |
| `dim_nhom` | `ID_NHOM` | `TEN_NHOM`, `LOAI_NHOM` |
| `dim_hang_muc` | `ID_HANG_MUC` | `MA_HANG_MUC`, `TEN_HANG_MUC` |

- Fact nối sản phẩm qua `ID_SAN_PHAM`, mục đích qua `ID_MUC_DICH`. `KHOA_SAN_PHAM` và `KHOA_MUC_DICH` là PK số kỹ thuật của dim. Cột chữ hoa cần dấu ngoặc kép khi tạo SQL.
- Ví dụ ánh xạ `Urê → SP_URE`, `Thực tế → KB_TT`, `Sản xuất → LSL_SLSX`, `Tấn → DVT_TAN`. Điện tiêu hao `FTH_0011` của Đạm Cà Mau dùng `KWh → DVT_KWH`. Nếu tên trùng hoặc khớp nhiều mã, yêu cầu làm rõ. Mã hợp lệ trong dim có thể chưa có quan sát trong fact ở kỳ được hỏi.
- `lookup` giữ mã–nhãn cùng dòng. `values` giữ giá trị gốc, tần suất và NULL. `Dầu` và `Dầu ` vẫn là hai giá trị gốc. Tệp giá trị cố định không chứa lịch, khóa số kỹ thuật, dữ liệu fact hay nhãn nguồn chuyển tiếp.

### Ánh xạ trường logic sang schema

Backend nạp `SourceBinding` theo `source_key`. Binding là hợp đồng giữa từ khóa tiếng Việt, kế hoạch có kiểu và cột vật lý. Mỗi trường khai báo tên logic, nhãn UI, kiểu, cột vật lý, dim/khóa hoặc mapping đã duyệt, cùng cách áp quyền. Compiler dùng binding đã duyệt để định danh bảng, cột và quan hệ nối. [Hợp đồng Planner](../archive/MODEL.md#resolve-từ-khóa-và-rút-gọn-catalog)

| Trường logic | Nguồn vật lý / mã chuẩn | Từ người dùng |
|---|---|---|
| `unit_id`, `unit_ids[]` | Fact `ID_DON_VI` → `dim_don_vi.ID_DON_VI`, nhãn `TEN_DON_VI`. `Cà Mau → DV_PVCFC`, `Phú Mỹ → DV_PVFCCO` khi đúng ngữ cảnh | Nhà máy hoặc đơn vị. Một mã hoặc tập mã theo template |
| `product_id`, `scenario_id` | `ID_SAN_PHAM` → `dim_san_pham.ID_SAN_PHAM`. `ID_KICH_BAN` → `dim_kich_ban.ID_KICH_BAN`. Ví dụ `Urê → SP_URE`, `thực tế → KB_TT` | Sản phẩm, thực tế hoặc kế hoạch |
| `volume_kind_id`, `measure_unit_id` | `ID_LOAI_SAN_LUONG` → `dim_loai_san_luong.ID_LOAI_SAN_LUONG`. `ID_DON_VI_TINH` → `dim_don_vi_tinh.ID_DON_VI_TINH` | Sản xuất, tiêu thụ, tồn kho, tấn… |
| `metric_id`, `indicator_id` | `metric_id` chọn công thức trong registry. `indicator_id` ánh xạ `ID_CHI_TIEU` → `dim_chi_tieu.ID_CHI_TIEU` ở fact có chiều này. Với QTKS dùng binding riêng `indicator_id` → `qtks_plan_indicator.id` | Tên phép tính hoặc tên chỉ tiêu, phân giải theo nguồn và scope |
| `production_source_id`, `consumption_source_id`, `purpose_id` | `ID_NGUON_SAN_PHAM` → `dim_nguon_san_luong`, `ID_NGUON_TIEU_HAO` → `dim_nguon_tieu_hao`, `ID_MUC_DICH` → `dim_muc_dich.ID_MUC_DICH` | Nguồn sản lượng, nguồn tiêu hao, mục đích sử dụng |
| `domain_id`, `group_id`, `category_id` | `ID_LINH_VUC` → `dim_linh_vuc`, `ID_NHOM` → `dim_nhom`, `ID_HANG_MUC` → `dim_hang_muc` | Lĩnh vực, nhóm và hạng mục |
| `period`, `from`, `to` | Fact `ID_NGAY` → `dim_ngay.ID_NGAY`, lọc `NGAY_GIO`. Nguồn cũ dùng biểu thức ngày đã duyệt | Ngày, tháng, năm hoặc khoảng kỳ |
| Scope nguồn chuyển tiếp | `factory`, `nha_may`, `report_code` hoặc `unit_code` ánh xạ mã đơn vị theo nguồn | Cùng từ khóa nhà máy, giữ một hệ mã nghiệp vụ |

Mã như `SP_XRON95` và `SP_XRON92E5` có trong dim sản phẩm. Danh sách truy vấn phục vụ được phải xác định theo nguồn/template, chiều và môi trường đã bật. Fixture Urê có thể nhận diện “xăng” mà vẫn phải báo chủ đề chưa được hỗ trợ tại môi trường đó.

### Tạo mapping từ dump đến registry

```text
schema.json ─────────→ quan hệ, cột, kiểu, FK, ngày, khóa sắp xếp
unique-values.json ──→ mã dim, nhãn gốc → index từ khóa và alias
quy tắc đã duyệt ────→ SourceBinding → MetricDefinition → CapabilityRegistry
                                             │                 │
câu hỏi + ngữ cảnh → resolve mã và kỳ ────────┴──→ catalog lọc quyền cho Planner
kế hoạch được xác thực → Compiler lấy binding → Reader đọc fact theo kỳ
```

| Đầu ra | Agent tự dựng từ đâu | Quy tắc duyệt hoặc kiểm tra |
|---|---|---|
| Catalog vật lý | `schema.json.relations` lấy `columns`, `foreign_keys`, `primary_key`, `time`, `derived_columns`. Đối chiếu diễn giải trong `COLUMNS.md` | Dùng đúng định danh PostgreSQL. Phân biệt PK kỹ thuật và khóa nghiệp vụ được FK tham chiếu. FK chỉ xác nhận được đường nối |
| Index giá trị | `unique-values.json.tables[dim].lookup` cho mã và nhãn cùng dòng. Dùng `values` và `snapshot-audit.json` để kiểm lệch, NULL và độ phủ snapshot | Chỉ mục tìm kiếm được chuẩn hóa Unicode và thêm biến thể không dấu. Giữ nguyên mã/nhãn DB để bind và hiển thị. Alias gắn loại trường và nguồn. Nếu “Phú Mỹ” có nhiều kết quả thì giữ ứng viên đúng scope và hỏi lại khi còn trùng |
| `SourceBinding` | Một mục theo `source_key`. Khai báo `relation`, `fields`, `time`, `scope`, khóa sắp xếp và phép lọc. Mỗi field có `column`, `type`, `label`, quyền sử dụng và `lookup` nếu là chiều | Chia trường đọc ra, lọc và nội bộ. `scope` do backend cấp. Nhãn bảng cũ cần bảng đối chiếu được duyệt theo nguồn. Giữ tắt binding thiếu cột, có FK sai hoặc chưa có đường lọc quyền |
| `MetricDefinition` | Một mục theo `metric_id`. Khai báo nguồn, cột số, bộ lọc cố định, trường bắt buộc, cấp quan sát, công thức, đơn vị tính, grain của kỳ, so sánh, độ phủ, xử lý NULL/trùng và nguồn ghi chú nếu có | Mã và cột được kiểm tự động. Chủ dữ liệu xác nhận phép cộng, kỳ chốt, công thức tỷ lệ và ngoại lệ. Hai metric cùng nhãn có thể khác công thức, nguồn hoặc kịch bản |
| `CapabilityRegistry` | Giao giữa binding, metric/template, cặp chiều được hỗ trợ, cấu hình triển khai và quyền hiện tại. Preset tham chiếu metric/template đã duyệt | Có mã dim chưa đủ để bật truy vấn. Môi trường có thể chỉ bật một số nguồn/kịch bản. Catalog khả dụng khác tập quan sát trong fact. Chỉ Reader xác nhận kỳ truy vấn thật có số hay rỗng |
| Catalog cho Planner | Từ câu hiện tại và draft, chọn nguồn/cột/FK liên quan, mã dim đã match, kỳ hợp lệ, công thức có thể chọn và các trường cần bổ sung | Dùng cùng registry với Resolver, Validator và Compiler. Chỉ đẩy metadata và ngữ cảnh đã lọc. Fact, dòng ghi chú, DSN và cột quản trị nằm ngoài payload Planner |

`SourceBinding` được quản lý theo phiên bản release, cùng SHA-256 dump của danh mục vật lý và mã dim. Khi đổi lô, CI so schema, khóa nối, kiểu, trường scope và mã. Lúc khởi động, preflight chỉ đọc kiểm cột/quyền schema nguồn với cấu hình môi trường. Một binding lỗi bị loại khỏi registry khả dụng; nếu lỗi thuộc đường đọc bắt buộc thì readiness báo chưa sẵn sàng. [Quy tắc SQL và quyền reader](../archive/SQL-POLICY.md)

### Ví dụ cấu hình chỉ tiêu và kiểm tra

Ví dụ sau mô tả cấu trúc tích hợp. `metric.fixed_filters` dùng tên logic trong binding, `template_id` chọn template trong mã backend. `capability` mô tả cấu hình fixture được phép phục vụ tập đơn vị đã kiểm thử. Scope thực thi luôn được tính lại từ quyền và cấu hình môi trường.

```json
{
  "source_binding": {
    "source_key": "fact_san_luong",
    "relation": {"schema": "public", "name": "fact_san_luong"},
    "time": {"column": "ID_NGAY", "join": "dim_ngay.ID_NGAY", "date_column": "NGAY_GIO"},
    "scope": {"field": "unit_id", "mode": "server_unit_allowlist"},
    "record_sort": ["date", "record_id"],
    "fields": {
      "record_id": {"column": "ID_BAN_GHI", "mode": "internal"},
      "date": {"derived": "calendar_date", "mode": "read"},
      "unit_id": {"column": "ID_DON_VI", "lookup": "dim_don_vi.ID_DON_VI", "label": "Nhà máy", "mode": "read_filter"},
      "product_id": {"column": "ID_SAN_PHAM", "lookup": "dim_san_pham.ID_SAN_PHAM", "mode": "read_filter"},
      "volume_kind_id": {"column": "ID_LOAI_SAN_LUONG", "lookup": "dim_loai_san_luong.ID_LOAI_SAN_LUONG", "mode": "read_filter"},
      "production_source_id": {"column": "ID_NGUON_SAN_PHAM", "lookup": "dim_nguon_san_luong.ID_NGUON_SAN_PHAM", "mode": "read_filter"},
      "measure_unit_id": {"column": "ID_DON_VI_TINH", "lookup": "dim_don_vi_tinh.ID_DON_VI_TINH", "mode": "read_filter"},
      "scenario_id": {"column": "ID_KICH_BAN", "lookup": "dim_kich_ban.ID_KICH_BAN", "mode": "read_filter"},
      "value": {"column": "GIA_TRI", "type": "double precision", "mode": "read"}
    }
  },
  "metric": {
    "metric_id": "ure_production_actual",
    "source_key": "fact_san_luong",
    "template_id": "production_total_by_period",
    "required_fields": ["unit_id", "period"],
    "value_field": "value",
    "observation_grain": "day_unit_product_volume_kind_scenario_measure_unit",
    "request_grain": "month",
    "from_year": 2025,
    "aggregation": "sum_daily_total",
    "fixed_filters": [
      {"field": "product_id", "op": "eq", "value": "SP_URE"},
      {"field": "volume_kind_id", "op": "eq", "value": "LSL_SLSX"},
      {"field": "production_source_id", "op": "is_null"},
      {"field": "scenario_id", "op": "eq", "value": "KB_TT"},
      {"field": "measure_unit_id", "op": "eq", "value": "DVT_TAN"}
    ],
    "comparisons": ["month", "month_yoy", "ytd", "ytd_yoy"],
    "coverage": "finite_observation_per_expected_day",
    "duplicate_policy": "ambiguous",
    "measure_unit_id": "DVT_TAN"
  },
  "capability": {
    "environment": "fixture",
    "source_key": "fact_san_luong",
    "metric_id": "ure_production_actual",
    "unit_ids": ["DV_PVCFC"],
    "enabled": true
  }
}
```

Các kiểu và nhãn mặc định của field được nạp từ catalog theo cột khi mapping không ghi đè. `calendar_date`, `sum_daily_total` và `op` là tên thao tác đã đăng ký trong backend. Bảng cấu hình chỉ tham chiếu các tên đó.

| Kiểm thử | Kết quả cần đạt |
|---|---|
| Resolve và compile | “Sản lượng Urê Đạm Cà Mau tháng 6/2026” → `ure_production_actual`, `DV_PVCFC`, `SP_URE`, `LSL_SLSX`, `KB_TT`, tháng `2026-06`. SQL dùng `fact_san_luong`, FK lịch, điều kiện scope và mã bind. Các dòng chi tiết theo nguồn không vào tổng |
| Khả năng phục vụ và quyền | Alias mơ hồ chỉ hiện ứng viên còn quyền. Fixture Urê nhận diện “xăng” nhưng trả `unsupported_subject`. Với đường đọc đã duyệt, kỳ truy vấn không có quan sát thì trả `no_data` đúng kỳ |
| Kiểm dữ liệu | Kiểm ngày cuối kỳ, khóa PK/FK, 0/NULL, đơn vị tính hỗn hợp, trùng quan sát, trường hợp số và văn bản, dữ liệu chỉ có tháng và lũy kế thiếu ngày. Dùng mẫu tay có số kỳ vọng trước khi mở scope nguồn |
| Đổi schema hoặc nguồn | Xóa cột, đổi kiểu, thiếu mã lookup, lệch binding scope hoặc phát hiện nhân đôi khi join đều bị kiểm trước khi bật. Khi thay nguồn cũ bằng fact, so theo cùng mã, kỳ, đơn vị tính, kịch bản và grain rồi chuyển tuyến một nguồn duy nhất |

## Fact và cấp quan sát

Mọi fact có PK `ID_BAN_GHI` và FK đến ngày, đơn vị, đơn vị tính và kịch bản. Các chiều bổ sung quyết định cách diễn giải một bản ghi.

| Fact | Dòng | Trường logic bổ sung | Trường giá trị | Ngày mới nhất có dòng |
|---|---:|---|---|---|
| `fact_san_luong` | 82.634 | `volume_kind_id`, `product_id`, `production_source_id` | `GIA_TRI` | 2026-12-07 |
| `fact_van_hanh_san_xuat` | 41.948 | `domain_id`, `group_id`, `category_id`, `indicator_id` | `GIA_TRI_SO`, `GIA_TRI_VAN_BAN` | 2026-12-07 |
| `fact_chat_luong_san_pham` | 17.642 | `domain_id`, `product_id`, `indicator_id` | `GIA_TRI` | 2026-12-07 |
| `fact_tieu_hao` | 11.285 | `domain_id`, `consumption_source_id`, `purpose_id` | `GIA_TRI` | 2026-12-07 |
| `fact_an_toan_moi_truong` | 7.760 | `domain_id`, `group_id`, `indicator_id` | `GIA_TRI` | 2026-12-07 |
| `fact_bao_duong_sua_chua` | 4.230 | `domain_id`, `group_id`, `indicator_id` | `GIA_TRI` | 2026-12-06 |
| `fact_dien` | 2.115 | `domain_id`, `purpose_id` | `GIA_TRI` | 2026-12-06 |

`fact_san_luong` có unique index theo ngày, đơn vị, loại, sản phẩm, nguồn, đơn vị tính và kịch bản với `NULLS NOT DISTINCT`. Sáu fact còn lại có PK kỹ thuật. Khi tính chỉ tiêu, chọn cấp ngày/tháng, kịch bản, đơn vị tính và dòng nghiệp vụ trước. Sản lượng tổng có thể cùng tồn tại với dòng theo nguồn. Tồn kho chốt kỳ, công suất, chất lượng và tỷ lệ cần quy tắc riêng. NULL là thiếu dữ liệu, 0 là giá trị quan sát được.

**Ánh xạ ví dụ nghiệm thu** cho `ure_production_actual`. Đọc `fact_san_luong.GIA_TRI` ở cấp ngày trong kỳ tháng từ năm 2025, lọc `SP_URE`, `LSL_SLSX`, `KB_TT`, `ID_NGUON_SAN_PHAM IS NULL` và `DVT_TAN` theo Cà Mau `DV_PVCFC` hoặc Phú Mỹ `DV_PVFCCO`. Phú Mỹ có dòng tổng thiếu mã đơn vị tính. Chỉ bật ngoại lệ sau khi chủ dữ liệu xác nhận, khi đó số đối chiếu tháng 6/2026 là **71.660,068 tấn, −5,92%**. Ví dụ hiển thị 3 chữ số thập phân với tấn và 2 với phần trăm.

### Tính chỉ tiêu và xác nhận độ phủ

| Tình huống | Quy tắc backend |
|---|---|
| Công thức hoặc cấp quan sát | Dùng định nghĩa metric đã duyệt. Phép tính chưa đăng ký trả `metric_rule_pending`. Kỳ có đối chiếu tháng/lũy kế dùng các cửa sổ tháng, cùng tháng, từ đầu năm và lũy kế cùng kỳ được registry cho phép |
| Quan sát thiếu hoặc trùng | Đối chiếu số quan sát hữu hạn với lịch kỳ vọng. Trạng thái `complete`, `partial`, `missing`, `ambiguous`, `unsupported_grain`, `invalid`. Dòng tổng trùng chưa có quy tắc thì `ambiguous`, `value=null`. Kỳ thiếu chỉ trả số tạm tính nếu định nghĩa cho phép |
| So sánh | Cùng đơn vị, công thức và hai kỳ đủ dữ liệu. `delta = hiện tại − kỳ gốc`. `percent = delta / kỳ gốc × 100`. Kỳ gốc bằng 0 vẫn có `delta` và để `percent=null`. Làm tròn ở lớp hiển thị theo đơn vị |
| Bằng chứng | Ghi chú lọc theo cùng phạm vi và kỳ. Chỉ nêu khoảng thực sự thiếu hoặc đề xuất kỳ khác đã xác minh. Thiếu căn cứ cho nguyên nhân vẫn trả số nếu có, với `insufficient_evidence` |

## Hợp đồng ngày đã kiểm tra

| Lớp | Dạng lưu hoặc truyền | Kết quả đối soát |
|---|---|---|
| API | `YYYY-MM-DD`, ngày nghiệp vụ `Asia/Ho_Chi_Minh` | `2026-06-01` hợp lệ. Dạng `2026-6-1`, `20260601`, `01/06/2026` bị từ chối |
| Fact | `ID_NGAY` kiểu text, dạng `NG_YYYYMMDD` | 167.845 khóa đúng mẫu và có đích nối. 0 NULL, 0 khóa mồ côi |
| `dim_ngay` | `NGAY_GIO` kiểu `timestamp without time zone`, dump xuất `YYYY-MM-DD 00:00:00` | 754 mốc lúc 00:00, khớp với `ID_NGAY`, `NAM`, `THANG`, `QUY`. 2023–2024 có 12 mốc/năm, 2025–2026 có 365 mốc/năm |
| `reports` và `report_*` | `report_date` kiểu `date` | Mọi ngày trong 4 bảng báo cáo hợp lệ. Độ phủ khác nhau theo bảng |
| `qtks_monthly_plan` | `month` kiểu `date` | 48 kỳ từ 2023-01-01 đến 2026-12-01. Tất cả dùng ngày đầu tháng |
| `bao_cao_san_luong_ton_kho` | `ngay` kiểu text `DD/MM/YYYY` | 5.764/5.764 dòng hợp lệ. Phạm vi 2025-01-01 đến 2026-06-08 |

Lọc fact qua `f."ID_NGAY" = d."ID_NGAY"` và `NGAY_GIO >= from AND NGAY_GIO < to + 1 ngày`, với tham số kiểu `date`. Như vậy `to` bao gồm cả ngày cuối. Cột kết quả dẫn xuất `NGAY` xuất `YYYY-MM-DD`. `ID_NGAY` vẫn là mã khi được yêu cầu. Lọc nguồn cũ sau khi chuyển text sang `date`. Ngày có dòng chưa đảm bảo đã có giá trị đo.

## Nguồn chuyển tiếp

| Nguồn | Cách dùng | Đích hợp nhất |
|---|---|---|
| `reports`, `report_products`, `report_capacity` | Nối `report_code`. Bảng con map `factory` về `ID_DON_VI`. `reports` chỉ đọc khi chứng minh toàn bộ đơn vị thuộc phạm vi cho `report_code`. Chọn một nguồn theo chỉ tiêu và kỳ | Map mã và đơn vị rồi đưa vào fact nghiệp vụ |
| `report_notes` | Lọc `report_date` và `factory` đã map. Giữ `report_code`, `code_id` khi dẫn nguồn | Fact ghi chú hoặc sự kiện, giữ nguồn gốc báo cáo |
| `bao_cao_san_luong_ton_kho` | Lọc `ngay` đã chuyển kiểu và `nha_may` đã map. `don_vi` là nhãn đơn vị tính. Đối chiếu `chi_tieu` và `san_pham` trước khi gộp | `fact_san_luong` theo cấp quan sát và loại sản lượng |
| `qtks_monthly_plan`, `qtks_plan_indicator` | Kế hoạch tháng nối `indicator_id → id`, áp scope qua `unit_code` đã map. Projection của kế hoạch chỉ mở `month`, `indicator_id`, `value`, `version` | Nguồn chuẩn theo kỳ tháng và kịch bản kế hoạch |
| `qtks_plan_calendar`, `qtks_plan_fact` | View tương thích cho QTKS, ngoài catalog runtime V1. View lịch xuất `id_ngay`, `DATE_TIME`. View fact xuất `GIA_TRI` dạng text và có khóa tháng `KP_…` | Chuyển khi đã đối soát số kế hoạch và các ứng dụng sử dụng view |
| `qtks_monthly_plan_history`, `data_entry_auth` | Quản trị và xác thực nhập liệu, nằm ngoài danh mục LLM | Theo vòng đời hệ thống nguồn |

Bảng đối chiếu nhãn của nguồn chuyển tiếp cần giữ `source_key`, cột nguồn, nhãn gốc, mã chuẩn, hiệu lực và trạng thái duyệt. Nếu nhãn trùng giữa nguồn hoặc map được nhiều mã, dùng thêm trường phân biệt đã được chứng minh hoặc giữ binding tắt. Đối soát nguồn cũ và nguồn đích theo kỳ, đơn vị, chỉ tiêu, kịch bản và đơn vị tính. Chọn một nguồn ưu tiên cho mỗi chỉ tiêu trong giai đoạn chuyển tiếp để tránh đếm kép.
