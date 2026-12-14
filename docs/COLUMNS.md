# Từ điển cột CNKLHD

Nguồn schema `dbtest-ai-query-20261210084048.dump`. Kiểu và tên cột theo PostgreSQL.
Cột `NGAY` dẫn xuất thuộc hợp đồng truy vấn và được mô tả trong `SCHEMA.md`.

## `bao_cao_san_luong_ton_kho`

Báo cáo cũ theo ngày, nhà máy, chỉ tiêu và sản phẩm. Khóa ngày và nhãn là text.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ngay` | `text` | Có | — | Ngày nguồn cũ lưu dạng text DD/MM/YYYY. Chuyển đổi trước khi lọc theo kỳ. |
| `nha_may` | `text` | Có | — | Nhãn nhà máy ở báo cáo cũ. |
| `chi_tieu` | `text` | Có | — | Nhãn chỉ tiêu ở báo cáo cũ. |
| `san_pham` | `text` | Có | — | Nhãn sản phẩm ở báo cáo cũ. |
| `gia_tri` | `double precision` | Có | — | Giá trị số ở báo cáo cũ. |
| `don_vi` | `text` | Có | — | Nhãn đơn vị đo ở báo cáo cũ. |

## `data_entry_auth`

Cấu hình xác thực nhập liệu. Không thuộc phạm vi đọc của ứng dụng AI.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `id` | `smallint` | Không | PK | Khóa định danh của bản ghi. |
| `password_hash` | `text` | Không | — | Giá trị băm phục vụ xác thực. Nằm ngoài danh mục của LLM. |
| `updated_at` | `timestamp with time zone` | Không | — | Thời điểm cập nhật cấu hình xác thực có múi giờ. |

## `dim_chi_tieu`

Một dòng cho mỗi mã chỉ tiêu vận hành, chất lượng, môi trường hoặc bảo dưỡng.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_CHI_TIEU` | `text` | Không | PK | Mã định danh chỉ tiêu. Chọn theo mã khi tên chỉ tiêu bị lặp. |
| `LOAI_CHI_TIEU` | `text` | Có | — | Nhóm phân loại nghiệp vụ của chỉ tiêu. |
| `TEN_CHI_TIEU` | `text` | Có | — | Nhãn hiển thị của chỉ tiêu. |
| `KIEU_GIA_TRI` | `text` | Có | — | Phân loại cách ghi giá trị của chỉ tiêu, ví dụ số hoặc văn bản. |
| `KIEU` | `text` | Có | — | Thuộc tính phân loại bổ sung từ nguồn chỉ tiêu. Chưa xác nhận quy tắc tổng hợp từ trường này. |
| `ID_DON_VI_TINH` | `text` | Có | `dim_don_vi_tinh.ID_DON_VI_TINH` | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |

## `dim_don_vi`

Danh mục đơn vị hoặc nhà máy theo mã nghiệp vụ của khối.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_DON_VI` | `text` | Không | PK | Mã đơn vị hoặc nhà máy. |
| `TEN_DON_VI` | `text` | Có | — | Tên hoặc viết tắt hiển thị của đơn vị. |

## `dim_don_vi_tinh`

Danh mục đơn vị đo. Dùng khi chọn chỉ tiêu hoặc so sánh các số đo.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_DON_VI_TINH` | `text` | Không | PK | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `TEN_DON_VI_TINH` | `text` | Có | — | Nhãn đơn vị đo, ví dụ Tấn, MWh và phần trăm. |

## `dim_hang_muc`

Danh mục hạng mục, phân xưởng hoặc thiết bị được theo dõi.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_HANG_MUC` | `text` | Không | PK | Khóa nối hạng mục. |
| `MA_HANG_MUC` | `text` | Có | — | Mã nghiệp vụ hạng mục. |
| `TEN_HANG_MUC` | `text` | Có | — | Nhãn hạng mục. |

## `dim_kich_ban`

Danh mục kịch bản, gồm thực tế và kế hoạch.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_KICH_BAN` | `text` | Không | PK | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |
| `TEN_KICH_BAN` | `text` | Có | — | Nhãn kịch bản. |

## `dim_linh_vuc`

Danh mục lĩnh vực nghiệp vụ như lọc dầu, hoá dầu và khí.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_LINH_VUC` | `text` | Không | PK | Mã lĩnh vực nghiệp vụ. |
| `TEN_LINH_VUC` | `text` | Có | — | Nhãn lĩnh vực nghiệp vụ. |

## `dim_loai_san_luong`

Danh mục loại sản lượng như sản xuất, tiêu thụ, tồn kho và đầu vào.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_LOAI_SAN_LUONG` | `text` | Không | PK | Mã phân biệt sản xuất, tiêu thụ, tồn kho hoặc đầu vào. |
| `LOAI_SAN_LUONG` | `text` | Có | — | Nhãn loại sản lượng. |

## `dim_muc_dich`

Danh mục mục đích sử dụng, áp dụng cho điện và tiêu hao.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `KHOA_MUC_DICH` | `bigint` | Không | PK | Khóa số kỹ thuật của dim_muc_dich. |
| `ID_MUC_DICH` | `text` | Có | — | Mã mục đích nghiệp vụ mà fact dùng để nối. |
| `TEN_MUC_DICH` | `text` | Có | — | Nhãn mục đích sử dụng. |

## `dim_ngay`

Một dòng cho mỗi mốc lịch. Năm 2023–2024 dùng mốc tháng, từ 2025 có lịch ngày trong dump.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_NGAY` | `text` | Không | PK | Mã mốc lịch dạng NG_YYYYMMDD. Fact nối sang dim_ngay qua mã này. |
| `NGAY_GIO` | `timestamp without time zone` | Có | — | Thời điểm lịch địa phương kiểu timestamp without time zone. Dùng để lọc và chiếu ngày. |
| `NAM` | `bigint` | Có | — | Năm dương lịch của mốc. |
| `THANG` | `bigint` | Có | — | Tháng dương lịch 1–12 của mốc. |
| `QUY` | `bigint` | Có | — | Quý dương lịch 1–4 của mốc. |

## `dim_nguon_san_luong`

Danh mục nguồn, luồng, nhà máy hoặc cấu phần nghiệp vụ của sản lượng.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_NGUON_SAN_PHAM` | `text` | Không | PK | Mã nguồn hoặc cấu phần của sản lượng. Ý nghĩa NULL phụ thuộc chỉ tiêu. |
| `TEN_NGUON_SAN_PHAM` | `text` | Có | — | Nhãn nguồn hoặc cấu phần sản lượng. |

## `dim_nguon_tieu_hao`

Danh mục nguồn hoặc đối tượng tiêu hao.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_NGUON_TIEU_HAO` | `text` | Không | PK | Mã nguồn hoặc đối tượng tiêu hao. |
| `TEN_NGUON_TIEU_HAO` | `text` | Có | — | Nhãn nguồn tiêu hao. |

## `dim_nhom`

Danh mục nhóm quan sát và loại nhóm được theo dõi.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_NHOM` | `text` | Không | PK | Mã nhóm quan sát. |
| `LOAI_NHOM` | `text` | Có | — | Phân loại nhóm nghiệp vụ. |
| `TEN_NHOM` | `text` | Có | — | Tên nhóm quan sát. |

## `dim_san_pham`

Danh mục sản phẩm, nguyên liệu và nhóm thương phẩm.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `KHOA_SAN_PHAM` | `bigint` | Không | PK | Khóa số kỹ thuật của dim_san_pham. |
| `ID_SAN_PHAM` | `text` | Có | — | Mã sản phẩm nghiệp vụ mà fact dùng để nối. |
| `TEN_SAN_PHAM` | `text` | Có | — | Nhãn sản phẩm hoặc nguyên liệu. |
| `NHOM` | `text` | Có | — | Nhãn nhóm sản phẩm từ nguồn, có thể NULL hoặc có khoảng trắng cuối. |

## `fact_an_toan_moi_truong`

Quan sát an toàn hoặc môi trường theo mốc lịch, đơn vị, lĩnh vực, nhóm, chỉ tiêu và kịch bản.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_BAN_GHI` | `text` | Không | PK | Khóa chính kỹ thuật của quan sát fact. |
| `ID_NGAY` | `text` | Có | `dim_ngay.ID_NGAY` | Mã mốc lịch dạng NG_YYYYMMDD. Fact nối sang dim_ngay qua mã này. |
| `ID_DON_VI` | `text` | Có | `dim_don_vi.ID_DON_VI` | Mã đơn vị hoặc nhà máy. |
| `ID_LINH_VUC` | `text` | Có | `dim_linh_vuc.ID_LINH_VUC` | Mã lĩnh vực nghiệp vụ. |
| `ID_NHOM` | `text` | Có | `dim_nhom.ID_NHOM` | Mã nhóm quan sát. |
| `ID_CHI_TIEU` | `text` | Có | `dim_chi_tieu.ID_CHI_TIEU` | Mã định danh chỉ tiêu. Chọn theo mã khi tên chỉ tiêu bị lặp. |
| `GIA_TRI` | `double precision` | Có | — | Giá trị đo theo đơn vị tính của dòng. NULL là thiếu dữ liệu. |
| `ID_DON_VI_TINH` | `text` | Có | `dim_don_vi_tinh.ID_DON_VI_TINH` | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `ID_KICH_BAN` | `text` | Có | `dim_kich_ban.ID_KICH_BAN` | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |

## `fact_bao_duong_sua_chua`

Quan sát bảo dưỡng hoặc sửa chữa theo mốc lịch, đơn vị, lĩnh vực, nhóm, chỉ tiêu và kịch bản.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_BAN_GHI` | `text` | Không | PK | Khóa chính kỹ thuật của quan sát fact. |
| `ID_NGAY` | `text` | Có | `dim_ngay.ID_NGAY` | Mã mốc lịch dạng NG_YYYYMMDD. Fact nối sang dim_ngay qua mã này. |
| `ID_DON_VI` | `text` | Có | `dim_don_vi.ID_DON_VI` | Mã đơn vị hoặc nhà máy. |
| `ID_LINH_VUC` | `text` | Có | `dim_linh_vuc.ID_LINH_VUC` | Mã lĩnh vực nghiệp vụ. |
| `ID_NHOM` | `text` | Có | `dim_nhom.ID_NHOM` | Mã nhóm quan sát. |
| `ID_CHI_TIEU` | `text` | Có | `dim_chi_tieu.ID_CHI_TIEU` | Mã định danh chỉ tiêu. Chọn theo mã khi tên chỉ tiêu bị lặp. |
| `GIA_TRI` | `double precision` | Có | — | Giá trị đo theo đơn vị tính của dòng. NULL là thiếu dữ liệu. |
| `ID_DON_VI_TINH` | `text` | Có | `dim_don_vi_tinh.ID_DON_VI_TINH` | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `ID_KICH_BAN` | `text` | Có | `dim_kich_ban.ID_KICH_BAN` | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |

## `fact_chat_luong_san_pham`

Quan sát chất lượng theo mốc lịch, đơn vị, lĩnh vực, sản phẩm, chỉ tiêu và kịch bản.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_BAN_GHI` | `text` | Không | PK | Khóa chính kỹ thuật của quan sát fact. |
| `ID_NGAY` | `text` | Có | `dim_ngay.ID_NGAY` | Mã mốc lịch dạng NG_YYYYMMDD. Fact nối sang dim_ngay qua mã này. |
| `ID_DON_VI` | `text` | Có | `dim_don_vi.ID_DON_VI` | Mã đơn vị hoặc nhà máy. |
| `ID_LINH_VUC` | `text` | Có | `dim_linh_vuc.ID_LINH_VUC` | Mã lĩnh vực nghiệp vụ. |
| `ID_SAN_PHAM` | `text` | Có | `dim_san_pham.ID_SAN_PHAM` | Mã sản phẩm nghiệp vụ mà fact dùng để nối. |
| `ID_CHI_TIEU` | `text` | Có | `dim_chi_tieu.ID_CHI_TIEU` | Mã định danh chỉ tiêu. Chọn theo mã khi tên chỉ tiêu bị lặp. |
| `GIA_TRI` | `double precision` | Có | — | Giá trị đo theo đơn vị tính của dòng. NULL là thiếu dữ liệu. |
| `ID_DON_VI_TINH` | `text` | Có | `dim_don_vi_tinh.ID_DON_VI_TINH` | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `ID_KICH_BAN` | `text` | Có | `dim_kich_ban.ID_KICH_BAN` | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |

## `fact_dien`

Quan sát điện theo mốc lịch, đơn vị, lĩnh vực, mục đích và kịch bản.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_BAN_GHI` | `text` | Không | PK | Khóa chính kỹ thuật của quan sát fact. |
| `ID_NGAY` | `text` | Có | `dim_ngay.ID_NGAY` | Mã mốc lịch dạng NG_YYYYMMDD. Fact nối sang dim_ngay qua mã này. |
| `ID_DON_VI` | `text` | Có | `dim_don_vi.ID_DON_VI` | Mã đơn vị hoặc nhà máy. |
| `ID_LINH_VUC` | `text` | Có | `dim_linh_vuc.ID_LINH_VUC` | Mã lĩnh vực nghiệp vụ. |
| `ID_MUC_DICH` | `text` | Có | `dim_muc_dich.ID_MUC_DICH` | Mã mục đích nghiệp vụ mà fact dùng để nối. |
| `GIA_TRI` | `double precision` | Có | — | Giá trị đo theo đơn vị tính của dòng. NULL là thiếu dữ liệu. |
| `ID_DON_VI_TINH` | `text` | Có | `dim_don_vi_tinh.ID_DON_VI_TINH` | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `ID_KICH_BAN` | `text` | Có | `dim_kich_ban.ID_KICH_BAN` | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |

## `fact_san_luong`

Quan sát sản lượng theo mốc lịch, đơn vị, loại, sản phẩm, nguồn, đơn vị tính và kịch bản. Dòng tổng có thể cùng tồn tại với dòng thành phần.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_BAN_GHI` | `text` | Không | PK | Khóa chính kỹ thuật của quan sát fact. |
| `ID_NGAY` | `text` | Có | `dim_ngay.ID_NGAY` | Mã mốc lịch dạng NG_YYYYMMDD. Fact nối sang dim_ngay qua mã này. |
| `ID_DON_VI` | `text` | Có | `dim_don_vi.ID_DON_VI` | Mã đơn vị hoặc nhà máy. |
| `ID_LOAI_SAN_LUONG` | `text` | Có | `dim_loai_san_luong.ID_LOAI_SAN_LUONG` | Mã phân biệt sản xuất, tiêu thụ, tồn kho hoặc đầu vào. |
| `ID_SAN_PHAM` | `text` | Có | `dim_san_pham.ID_SAN_PHAM` | Mã sản phẩm nghiệp vụ mà fact dùng để nối. |
| `ID_NGUON_SAN_PHAM` | `text` | Có | `dim_nguon_san_luong.ID_NGUON_SAN_PHAM` | Mã nguồn hoặc cấu phần của sản lượng. Ý nghĩa NULL phụ thuộc chỉ tiêu. |
| `GIA_TRI` | `double precision` | Có | — | Giá trị đo theo đơn vị tính của dòng. NULL là thiếu dữ liệu. |
| `ID_DON_VI_TINH` | `text` | Có | `dim_don_vi_tinh.ID_DON_VI_TINH` | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `ID_KICH_BAN` | `text` | Có | `dim_kich_ban.ID_KICH_BAN` | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |

## `fact_tieu_hao`

Quan sát tiêu hao theo mốc lịch, đơn vị, lĩnh vực, nguồn tiêu hao, mục đích và kịch bản.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_BAN_GHI` | `text` | Không | PK | Khóa chính kỹ thuật của quan sát fact. |
| `ID_NGAY` | `text` | Có | `dim_ngay.ID_NGAY` | Mã mốc lịch dạng NG_YYYYMMDD. Fact nối sang dim_ngay qua mã này. |
| `ID_DON_VI` | `text` | Có | `dim_don_vi.ID_DON_VI` | Mã đơn vị hoặc nhà máy. |
| `ID_LINH_VUC` | `text` | Có | `dim_linh_vuc.ID_LINH_VUC` | Mã lĩnh vực nghiệp vụ. |
| `ID_NGUON_TIEU_HAO` | `text` | Có | `dim_nguon_tieu_hao.ID_NGUON_TIEU_HAO` | Mã nguồn hoặc đối tượng tiêu hao. |
| `ID_MUC_DICH` | `text` | Có | `dim_muc_dich.ID_MUC_DICH` | Mã mục đích nghiệp vụ mà fact dùng để nối. |
| `GIA_TRI` | `double precision` | Có | — | Giá trị đo theo đơn vị tính của dòng. NULL là thiếu dữ liệu. |
| `ID_DON_VI_TINH` | `text` | Có | `dim_don_vi_tinh.ID_DON_VI_TINH` | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `ID_KICH_BAN` | `text` | Có | `dim_kich_ban.ID_KICH_BAN` | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |

## `fact_van_hanh_san_xuat`

Quan sát trạng thái hoặc thông số vận hành theo mốc lịch, đơn vị, lĩnh vực, nhóm, hạng mục, chỉ tiêu và kịch bản.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_BAN_GHI` | `text` | Không | PK | Khóa chính kỹ thuật của quan sát fact. |
| `ID_NGAY` | `text` | Có | `dim_ngay.ID_NGAY` | Mã mốc lịch dạng NG_YYYYMMDD. Fact nối sang dim_ngay qua mã này. |
| `ID_DON_VI` | `text` | Có | `dim_don_vi.ID_DON_VI` | Mã đơn vị hoặc nhà máy. |
| `ID_LINH_VUC` | `text` | Có | `dim_linh_vuc.ID_LINH_VUC` | Mã lĩnh vực nghiệp vụ. |
| `ID_NHOM` | `text` | Có | `dim_nhom.ID_NHOM` | Mã nhóm quan sát. |
| `ID_HANG_MUC` | `text` | Có | `dim_hang_muc.ID_HANG_MUC` | Khóa nối hạng mục. |
| `ID_CHI_TIEU` | `text` | Có | `dim_chi_tieu.ID_CHI_TIEU` | Mã định danh chỉ tiêu. Chọn theo mã khi tên chỉ tiêu bị lặp. |
| `GIA_TRI_SO` | `double precision` | Có | — | Giá trị vận hành dạng số theo đơn vị tính của dòng. |
| `GIA_TRI_VAN_BAN` | `text` | Có | — | Trạng thái hoặc ghi nhận vận hành ở dạng văn bản. |
| `ID_DON_VI_TINH` | `text` | Có | `dim_don_vi_tinh.ID_DON_VI_TINH` | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `ID_KICH_BAN` | `text` | Có | `dim_kich_ban.ID_KICH_BAN` | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |

## `qtks_monthly_plan`

Một giá trị kế hoạch đang hiệu lực cho mỗi tháng và chỉ tiêu QTKS.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `month` | `date` | Không | PK | Ngày đầu tháng, kiểu date. Biểu diễn kỳ tháng chứ không phải quan sát theo ngày. |
| `indicator_id` | `text` | Không | PK | Mã chỉ tiêu kế hoạch. Dùng nối qtks_plan_indicator.id. |
| `value` | `numeric` | Có | — | Giá trị nguồn. Diễn giải theo trường đơn vị và ngữ cảnh bảng. |
| `version` | `integer` | Không | — | Số phiên bản của giá trị kế hoạch. |
| `updated_by` | `text` | Không | — | Định danh người cập nhật kế hoạch. |
| `updated_at` | `timestamp with time zone` | Không | — | Thời điểm cập nhật có múi giờ. |

## `qtks_monthly_plan_history`

Nhật ký phiên bản chỉnh sửa kế hoạch tháng. Chỉ dùng cho quản trị.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `month` | `date` | Không | PK | Ngày đầu tháng, kiểu date. Biểu diễn kỳ tháng chứ không phải quan sát theo ngày. |
| `indicator_id` | `text` | Không | PK | Mã chỉ tiêu kế hoạch. Dùng nối qtks_plan_indicator.id. |
| `version` | `integer` | Không | PK | Số phiên bản của giá trị kế hoạch. |
| `value` | `numeric` | Có | — | Giá trị nguồn. Diễn giải theo trường đơn vị và ngữ cảnh bảng. |
| `changed_by` | `text` | Không | — | Định danh người thay đổi kế hoạch. |
| `changed_at` | `timestamp with time zone` | Không | — | Thời điểm thay đổi có múi giờ. |

## `qtks_plan_indicator`

Danh mục cấu hình chỉ tiêu QTKS theo đơn vị, sản phẩm và hệ nguồn.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `id` | `text` | Không | PK | Mã chỉ tiêu kế hoạch theo cấu hình QTKS. |
| `unit_code` | `text` | Không | — | Mã đơn vị thực hiện kế hoạch, ví dụ DV_BSR. |
| `unit_label` | `text` | Không | — | Tên đơn vị thực hiện kế hoạch. |
| `product_code` | `text` | Có | — | Mã sản phẩm của chỉ tiêu kế hoạch nếu có. |
| `label` | `text` | Không | — | Tên hiển thị của chỉ tiêu kế hoạch. |
| `measure_unit` | `text` | Không | — | Đơn vị đo của chỉ tiêu kế hoạch. |
| `source_system` | `text` | Không | — | Hệ cung cấp chỉ tiêu kế hoạch. |
| `sort_order` | `integer` | Không | — | Thứ tự hiển thị chỉ tiêu kế hoạch. |

## `qtks_plan_calendar`

View nối lịch gốc và các tháng có kế hoạch PostgreSQL. Khóa KP_YYYYMMDD dành cho kỳ tháng.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `id_ngay` | `text` | Theo biểu thức view | — | Mã lịch view. NG_... cho lịch gốc, KP_... cho mốc kế hoạch tháng. |
| `NAM` | `text` | Theo biểu thức view | — | Năm dương lịch của mốc. |
| `THANG` | `integer` | Theo biểu thức view | — | Tháng dương lịch 1–12 của mốc. |
| `DATE_TIME` | `date` | Theo biểu thức view | — | Ngày kiểu date do view xuất, theo alias của hợp đồng cũ. |

## `qtks_plan_fact`

View kết hợp sản lượng fact với kế hoạch QTKS PostgreSQL, thay thế các dòng kế hoạch tương ứng.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `ID_NGAY` | `text` | Theo biểu thức view | — | Mã mốc lịch NG_... hoặc mã kế hoạch tháng KP_.... |
| `ID_DON_VI` | `text` | Theo biểu thức view | — | Mã đơn vị hoặc nhà máy. |
| `ID_SAN_PHAM` | `text` | Theo biểu thức view | — | Mã sản phẩm nghiệp vụ mà fact dùng để nối. |
| `ID_KICH_BAN` | `text` | Theo biểu thức view | — | Mã kịch bản, ví dụ KB_TT thực tế và KB_KH kế hoạch. |
| `ID_DON_VI_TINH` | `text` | Theo biểu thức view | — | Mã đơn vị đo. NULL nghĩa là nguồn chưa ghi đơn vị hoặc cần quy tắc nghiệp vụ riêng. |
| `ID_LOAI_SAN_LUONG` | `text` | Theo biểu thức view | — | Mã phân biệt sản xuất, tiêu thụ, tồn kho hoặc đầu vào. |
| `ID_NGUON_SAN_PHAM` | `text` | Theo biểu thức view | — | Mã nguồn hoặc cấu phần của sản lượng. Ý nghĩa NULL phụ thuộc chỉ tiêu. |
| `GIA_TRI` | `text` | Theo biểu thức view | — | Giá trị được view xuất dưới dạng text. Cần quy tắc ép kiểu riêng trước khi tính số. |

## `report_capacity`

Nguồn chuyển tiếp cho các dòng chỉ tiêu công suất trong báo cáo nhà máy.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `code_id` | `integer` | Không | PK | Khóa kỹ thuật của dòng trong bảng con báo cáo. |
| `report_code` | `character varying(50)` | Không | `reports.report_code` | Mã báo cáo. Khóa nối về reports đối với bảng con. |
| `report_date` | `date` | Có | — | Ngày báo cáo kiểu date. |
| `factory` | `character varying(100)` | Có | — | Nhãn nhà máy theo báo cáo. Khác mã ID_DON_VI của dim. |
| `indicator` | `character varying(100)` | Có | — | Nhãn chỉ tiêu báo cáo. |
| `value` | `numeric(18,4)` | Có | — | Giá trị nguồn. Diễn giải theo trường đơn vị và ngữ cảnh bảng. |
| `unit_code` | `character varying(20)` | Có | — | Mã đơn vị tính theo báo cáo. |

## `report_notes`

Ghi chú nguồn theo báo cáo, ngày và nhà máy. Có thể nhiều ghi chú cùng ngày.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `code_id` | `integer` | Không | PK | Khóa kỹ thuật của dòng trong bảng con báo cáo. |
| `report_code` | `character varying(50)` | Không | `reports.report_code` | Mã báo cáo. Khóa nối về reports đối với bảng con. |
| `report_date` | `date` | Có | — | Ngày báo cáo kiểu date. |
| `factory` | `character varying(100)` | Có | — | Nhãn nhà máy theo báo cáo. Khác mã ID_DON_VI của dim. |
| `note_content` | `text` | Có | — | Nội dung ghi nhận gốc của báo cáo. Cần dẫn ngày, nhà máy, report_code và code_id khi sử dụng. |

## `report_products`

Nguồn chuyển tiếp cho các dòng chỉ tiêu theo sản phẩm trong báo cáo nhà máy.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `code_id` | `integer` | Không | PK | Khóa kỹ thuật của dòng trong bảng con báo cáo. |
| `report_code` | `character varying(50)` | Không | `reports.report_code` | Mã báo cáo. Khóa nối về reports đối với bảng con. |
| `report_date` | `date` | Có | — | Ngày báo cáo kiểu date. |
| `factory` | `character varying(100)` | Có | — | Nhãn nhà máy theo báo cáo. Khác mã ID_DON_VI của dim. |
| `indicator` | `character varying(100)` | Có | — | Nhãn chỉ tiêu báo cáo. |
| `product` | `character varying(100)` | Có | — | Nhãn sản phẩm báo cáo. |
| `value` | `numeric(18,4)` | Có | — | Giá trị nguồn. Diễn giải theo trường đơn vị và ngữ cảnh bảng. |
| `unit_code` | `character varying(20)` | Có | — | Mã đơn vị tính theo báo cáo. |

## `reports`

Một dòng tiêu đề cho mỗi báo cáo. Kết nối các bảng report_* bằng report_code.

| Cột | Kiểu | NULL | Khóa | Ý nghĩa |
|---|---|---|---|---|
| `report_code` | `character varying(50)` | Không | PK | Mã báo cáo. Khóa nối về reports đối với bảng con. |
| `report_date` | `date` | Không | — | Ngày báo cáo kiểu date. |
| `report_title` | `text` | Có | — | Tiêu đề báo cáo nguồn. |
