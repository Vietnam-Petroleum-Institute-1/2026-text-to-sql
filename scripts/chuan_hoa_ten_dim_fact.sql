-- CNKLHD | MIGRATION CHUẨN HÓA TÊN DIM/FACT | CHƯA THỰC THI
-- Nguồn đối chiếu: dbtest / after_link_tables_202612072242.sql.
-- Quy ước: bảng dim_/fact_ viết thường, cột tiếng Việt không dấu UPPER_SNAKE_CASE.
-- Lĩnh vực thay cho domain. Mã nghiệp vụ lưu trong dữ liệu giữ nguyên.
-- Chỉ bôi đen và chạy câu SELECT đầu tiên nếu cần xem trước trên DB đích.
-- Chạy cả tệp sẽ áp dụng DDL và COMMIT. Cần cập nhật SQL ứng dụng dùng tên cũ.
-- Nếu dùng psql, chạy với -X -v ON_ERROR_STOP=1 -f chuan_hoa_ten_dim_fact.sql.
-- Cột đầu ra của view qtks_plan_calendar vẫn giữ tên theo hợp đồng hiện tại.

-- 1. Báo cáo chỉ đọc. Cột vắng hoặc xung đột được hiển thị ngay trong kết quả.
WITH doi_ten(bang_cu, cot_cu, cot_moi) AS (
    VALUES
        ('dim_domain', 'DOMAIN_NAME', 'TEN_LINH_VUC'),
        ('dim_domain', 'id_domain', 'ID_LINH_VUC'),
        ('dim_don_vi_tinh', 'id_đơn_vị_tính', 'ID_DON_VI_TINH'),
        ('dim_kich_ban', 'id_kịch_bản', 'ID_KICH_BAN'),
        ('dim_loai_san_luong', 'id_loại_sản_lượng', 'ID_LOAI_SAN_LUONG'),
        ('dim_muc_dich', 'id', 'KHOA_MUC_DICH'),
        ('dim_ngay', 'DATE_TIME', 'NGAY_GIO'),
        ('dim_ngay', 'id_ngay', 'ID_NGAY'),
        ('dim_san_pham', 'id', 'KHOA_SAN_PHAM'),
        ('fact_an_toan_moi_truong', 'ID_DOMAIN', 'ID_LINH_VUC'),
        ('fact_an_toan_moi_truong', 'ID_FACT', 'ID_BAN_GHI'),
        ('fact_bao_duong_sua_chua', 'ID_DOMAIN', 'ID_LINH_VUC'),
        ('fact_bao_duong_sua_chua', 'ID_FACT', 'ID_BAN_GHI'),
        ('fact_chat_luong_san_pham', 'ID_DOMAIN', 'ID_LINH_VUC'),
        ('fact_chat_luong_san_pham', 'ID_FACT', 'ID_BAN_GHI'),
        ('fact_dien', 'ID_DOMAIN', 'ID_LINH_VUC'),
        ('fact_dien', 'ID_FACT', 'ID_BAN_GHI'),
        ('fact_san_luong', 'ID_FACT', 'ID_BAN_GHI'),
        ('fact_tieu_hao', 'ID_DOMAIN', 'ID_LINH_VUC'),
        ('fact_tieu_hao', 'ID_FACT', 'ID_BAN_GHI'),
        ('fact_van_hanh_san_xuat', 'ID_DOMAIN', 'ID_LINH_VUC'),
        ('fact_van_hanh_san_xuat', 'ID_FACT', 'ID_BAN_GHI')
)
SELECT m.bang_cu, m.cot_cu,
       CASE m.bang_cu WHEN 'dim_domain' THEN 'dim_linh_vuc' ELSE m.bang_cu END AS bang_moi,
       m.cot_moi,
       CASE
           WHEN cu.column_name IS NULL THEN 'Thiếu tên cũ hoặc đã đổi'
           WHEN moi.column_name IS NOT NULL THEN 'Trùng tên cột đích'
           ELSE 'Có thể đổi tên'
       END AS trang_thai
FROM doi_ten m
LEFT JOIN information_schema.columns cu
    ON cu.table_schema = 'public' AND cu.table_name = m.bang_cu AND cu.column_name = m.cot_cu
LEFT JOIN information_schema.columns moi
    ON moi.table_schema = 'public' AND moi.table_name = m.bang_cu AND moi.column_name = m.cot_moi
UNION ALL
SELECT c.table_name, c.column_name, NULL, NULL, 'Cần rà soát thêm'
FROM information_schema.columns c
JOIN information_schema.tables t USING (table_catalog, table_schema, table_name)
WHERE c.table_schema = 'public' AND t.table_type = 'BASE TABLE'
  AND left(c.table_name, 4) IN ('dim_', 'fact_')
  AND (c.table_name COLLATE "C" !~ '^[a-z][a-z0-9_]*$'
       OR c.column_name COLLATE "C" !~ '^[A-Z][A-Z0-9_]*$'
       OR c.table_name LIKE '%domain%'
       OR c.column_name IN ('ID_DOMAIN', 'DOMAIN_NAME', 'ID_FACT', 'DATE_TIME'))
  AND NOT EXISTS (
      SELECT 1 FROM doi_ten m WHERE m.bang_cu = c.table_name AND m.cot_cu = c.column_name
  )
ORDER BY bang_cu, cot_cu;

BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL search_path = pg_catalog;

-- Khóa các bảng liên quan theo cùng thứ tự. Nếu bảng đang bận thì dừng.
LOCK TABLE
    public.dim_chi_tieu,
    public.dim_domain,
    public.dim_don_vi_tinh,
    public.dim_kich_ban,
    public.dim_loai_san_luong,
    public.dim_muc_dich,
    public.dim_ngay,
    public.dim_san_pham,
    public.fact_an_toan_moi_truong,
    public.fact_bao_duong_sua_chua,
    public.fact_chat_luong_san_pham,
    public.fact_dien,
    public.fact_san_luong,
    public.fact_tieu_hao,
    public.fact_van_hanh_san_xuat
IN ACCESS EXCLUSIVE MODE;

-- 2. Dừng trước khi gỡ khóa nếu định nghĩa trên DB đích lệch bản dump.
DO $kiem_tra$
DECLARE
    khoa_lech text[];
BEGIN
    IF to_regclass('public.dim_linh_vuc') IS NOT NULL THEN
        RAISE EXCEPTION 'Tên đích public.dim_linh_vuc đã tồn tại.';
    END IF;

    WITH du_kien(bang, ten_khoa, dinh_nghia) AS (
        VALUES
            ('dim_chi_tieu', 'legacy_fk_dim_chi_tieu_id_don_vi_tinh', 'FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("id_đơn_vị_tính")'),
            ('dim_domain', 'dim_domain_pkey', 'PRIMARY KEY (id_domain)'),
            ('dim_don_vi_tinh', 'dim_don_vi_tinh_pkey', 'PRIMARY KEY ("id_đơn_vị_tính")'),
            ('dim_kich_ban', 'dim_kich_ban_pkey', 'PRIMARY KEY ("id_kịch_bản")'),
            ('dim_loai_san_luong', 'dim_loai_san_luong_pkey', 'PRIMARY KEY ("id_loại_sản_lượng")'),
            ('dim_muc_dich', 'dim_muc_dich_pkey', 'PRIMARY KEY (id)'),
            ('dim_ngay', 'dim_ngay_pkey', 'PRIMARY KEY (id_ngay)'),
            ('dim_san_pham', 'dim_san_pham_pkey', 'PRIMARY KEY (id)'),
            ('fact_an_toan_moi_truong', 'fact_an_toan_moi_truong_pkey', 'PRIMARY KEY ("ID_FACT")'),
            ('fact_an_toan_moi_truong', 'legacy_fk_fact_an_toan_moi_truong_id_domain', 'FOREIGN KEY ("ID_DOMAIN") REFERENCES public.dim_domain(id_domain)'),
            ('fact_an_toan_moi_truong', 'legacy_fk_fact_an_toan_moi_truong_id_don_vi_tinh', 'FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("id_đơn_vị_tính")'),
            ('fact_an_toan_moi_truong', 'legacy_fk_fact_an_toan_moi_truong_id_kich_ban', 'FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("id_kịch_bản")'),
            ('fact_an_toan_moi_truong', 'legacy_fk_fact_an_toan_moi_truong_id_ngay', 'FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay(id_ngay)'),
            ('fact_bao_duong_sua_chua', 'fact_bao_duong_sua_chua_pkey', 'PRIMARY KEY ("ID_FACT")'),
            ('fact_bao_duong_sua_chua', 'legacy_fk_fact_bao_duong_sua_chua_id_domain', 'FOREIGN KEY ("ID_DOMAIN") REFERENCES public.dim_domain(id_domain)'),
            ('fact_bao_duong_sua_chua', 'legacy_fk_fact_bao_duong_sua_chua_id_don_vi_tinh', 'FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("id_đơn_vị_tính")'),
            ('fact_bao_duong_sua_chua', 'legacy_fk_fact_bao_duong_sua_chua_id_kich_ban', 'FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("id_kịch_bản")'),
            ('fact_bao_duong_sua_chua', 'legacy_fk_fact_bao_duong_sua_chua_id_ngay', 'FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay(id_ngay)'),
            ('fact_chat_luong_san_pham', 'fact_chat_luong_san_pham_pkey', 'PRIMARY KEY ("ID_FACT")'),
            ('fact_chat_luong_san_pham', 'legacy_fk_fact_chat_luong_san_pham_id_domain', 'FOREIGN KEY ("ID_DOMAIN") REFERENCES public.dim_domain(id_domain)'),
            ('fact_chat_luong_san_pham', 'legacy_fk_fact_chat_luong_san_pham_id_don_vi_tinh', 'FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("id_đơn_vị_tính")'),
            ('fact_chat_luong_san_pham', 'legacy_fk_fact_chat_luong_san_pham_id_kich_ban', 'FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("id_kịch_bản")'),
            ('fact_chat_luong_san_pham', 'legacy_fk_fact_chat_luong_san_pham_id_ngay', 'FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay(id_ngay)'),
            ('fact_dien', 'fact_dien_pkey', 'PRIMARY KEY ("ID_FACT")'),
            ('fact_dien', 'legacy_fk_fact_dien_id_domain', 'FOREIGN KEY ("ID_DOMAIN") REFERENCES public.dim_domain(id_domain)'),
            ('fact_dien', 'legacy_fk_fact_dien_id_don_vi_tinh', 'FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("id_đơn_vị_tính")'),
            ('fact_dien', 'legacy_fk_fact_dien_id_kich_ban', 'FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("id_kịch_bản")'),
            ('fact_dien', 'legacy_fk_fact_dien_id_ngay', 'FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay(id_ngay)'),
            ('fact_san_luong', 'fact_san_luong_pkey', 'PRIMARY KEY ("ID_FACT")'),
            ('fact_san_luong', 'legacy_fk_fact_san_luong_id_don_vi_tinh', 'FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("id_đơn_vị_tính")'),
            ('fact_san_luong', 'legacy_fk_fact_san_luong_id_kich_ban', 'FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("id_kịch_bản")'),
            ('fact_san_luong', 'legacy_fk_fact_san_luong_id_loai_san_luong', 'FOREIGN KEY ("ID_LOAI_SAN_LUONG") REFERENCES public.dim_loai_san_luong("id_loại_sản_lượng")'),
            ('fact_san_luong', 'legacy_fk_fact_san_luong_id_ngay', 'FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay(id_ngay)'),
            ('fact_tieu_hao', 'fact_tieu_hao_pkey', 'PRIMARY KEY ("ID_FACT")'),
            ('fact_tieu_hao', 'legacy_fk_fact_tieu_hao_id_domain', 'FOREIGN KEY ("ID_DOMAIN") REFERENCES public.dim_domain(id_domain)'),
            ('fact_tieu_hao', 'legacy_fk_fact_tieu_hao_id_don_vi_tinh', 'FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("id_đơn_vị_tính")'),
            ('fact_tieu_hao', 'legacy_fk_fact_tieu_hao_id_kich_ban', 'FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("id_kịch_bản")'),
            ('fact_tieu_hao', 'legacy_fk_fact_tieu_hao_id_ngay', 'FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay(id_ngay)'),
            ('fact_van_hanh_san_xuat', 'fact_van_hanh_san_xuat_pkey', 'PRIMARY KEY ("ID_FACT")'),
            ('fact_van_hanh_san_xuat', 'legacy_fk_fact_van_hanh_san_xuat_id_domain', 'FOREIGN KEY ("ID_DOMAIN") REFERENCES public.dim_domain(id_domain)'),
            ('fact_van_hanh_san_xuat', 'legacy_fk_fact_van_hanh_san_xuat_id_don_vi_tinh', 'FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("id_đơn_vị_tính")'),
            ('fact_van_hanh_san_xuat', 'legacy_fk_fact_van_hanh_san_xuat_id_kich_ban', 'FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("id_kịch_bản")'),
            ('fact_van_hanh_san_xuat', 'legacy_fk_fact_van_hanh_san_xuat_id_ngay', 'FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay(id_ngay)')

    )
    SELECT array_agg(e.bang || '.' || e.ten_khoa ORDER BY e.bang, e.ten_khoa)
    INTO khoa_lech
    FROM du_kien e
    LEFT JOIN pg_constraint c
        ON c.conrelid = to_regclass(format('public.%I', e.bang)) AND c.conname = e.ten_khoa
    LEFT JOIN pg_index i ON c.contype = 'p' AND i.indexrelid = c.conindid
    LEFT JOIN pg_class idx ON idx.oid = i.indexrelid
    WHERE pg_get_constraintdef(c.oid, false) IS DISTINCT FROM e.dinh_nghia
       OR obj_description(c.oid, 'pg_constraint') IS NOT NULL
       OR obj_description(idx.oid, 'pg_class') IS NOT NULL
       OR i.indisclustered OR i.indisreplident
       OR idx.reltablespace <> 0 OR idx.reloptions IS NOT NULL
       OR (c.contype = 'f' AND NOT c.convalidated);

    IF khoa_lech IS NOT NULL THEN
        RAISE EXCEPTION 'Khóa khác bản dump hoặc có cấu hình riêng: %', array_to_string(khoa_lech, ', ');
    END IF;
END;
$kiem_tra$;

-- 3. Gỡ FK trước PK. RESTRICT dừng nếu có đối tượng phụ thuộc ngoài dự kiến.
ALTER TABLE public.dim_chi_tieu
    DROP CONSTRAINT legacy_fk_dim_chi_tieu_id_don_vi_tinh RESTRICT;
ALTER TABLE public.fact_an_toan_moi_truong
    DROP CONSTRAINT legacy_fk_fact_an_toan_moi_truong_id_domain RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_an_toan_moi_truong_id_don_vi_tinh RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_an_toan_moi_truong_id_kich_ban RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_an_toan_moi_truong_id_ngay RESTRICT;
ALTER TABLE public.fact_bao_duong_sua_chua
    DROP CONSTRAINT legacy_fk_fact_bao_duong_sua_chua_id_domain RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_bao_duong_sua_chua_id_don_vi_tinh RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_bao_duong_sua_chua_id_kich_ban RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_bao_duong_sua_chua_id_ngay RESTRICT;
ALTER TABLE public.fact_chat_luong_san_pham
    DROP CONSTRAINT legacy_fk_fact_chat_luong_san_pham_id_domain RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_chat_luong_san_pham_id_don_vi_tinh RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_chat_luong_san_pham_id_kich_ban RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_chat_luong_san_pham_id_ngay RESTRICT;
ALTER TABLE public.fact_dien
    DROP CONSTRAINT legacy_fk_fact_dien_id_domain RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_dien_id_don_vi_tinh RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_dien_id_kich_ban RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_dien_id_ngay RESTRICT;
ALTER TABLE public.fact_san_luong
    DROP CONSTRAINT legacy_fk_fact_san_luong_id_don_vi_tinh RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_san_luong_id_kich_ban RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_san_luong_id_loai_san_luong RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_san_luong_id_ngay RESTRICT;
ALTER TABLE public.fact_tieu_hao
    DROP CONSTRAINT legacy_fk_fact_tieu_hao_id_domain RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_tieu_hao_id_don_vi_tinh RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_tieu_hao_id_kich_ban RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_tieu_hao_id_ngay RESTRICT;
ALTER TABLE public.fact_van_hanh_san_xuat
    DROP CONSTRAINT legacy_fk_fact_van_hanh_san_xuat_id_domain RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_van_hanh_san_xuat_id_don_vi_tinh RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_van_hanh_san_xuat_id_kich_ban RESTRICT,
    DROP CONSTRAINT legacy_fk_fact_van_hanh_san_xuat_id_ngay RESTRICT;

ALTER TABLE public.dim_domain
    DROP CONSTRAINT dim_domain_pkey RESTRICT;
ALTER TABLE public.dim_don_vi_tinh
    DROP CONSTRAINT dim_don_vi_tinh_pkey RESTRICT;
ALTER TABLE public.dim_kich_ban
    DROP CONSTRAINT dim_kich_ban_pkey RESTRICT;
ALTER TABLE public.dim_loai_san_luong
    DROP CONSTRAINT dim_loai_san_luong_pkey RESTRICT;
ALTER TABLE public.dim_muc_dich
    DROP CONSTRAINT dim_muc_dich_pkey RESTRICT;
ALTER TABLE public.dim_ngay
    DROP CONSTRAINT dim_ngay_pkey RESTRICT;
ALTER TABLE public.dim_san_pham
    DROP CONSTRAINT dim_san_pham_pkey RESTRICT;
ALTER TABLE public.fact_an_toan_moi_truong
    DROP CONSTRAINT fact_an_toan_moi_truong_pkey RESTRICT;
ALTER TABLE public.fact_bao_duong_sua_chua
    DROP CONSTRAINT fact_bao_duong_sua_chua_pkey RESTRICT;
ALTER TABLE public.fact_chat_luong_san_pham
    DROP CONSTRAINT fact_chat_luong_san_pham_pkey RESTRICT;
ALTER TABLE public.fact_dien
    DROP CONSTRAINT fact_dien_pkey RESTRICT;
ALTER TABLE public.fact_san_luong
    DROP CONSTRAINT fact_san_luong_pkey RESTRICT;
ALTER TABLE public.fact_tieu_hao
    DROP CONSTRAINT fact_tieu_hao_pkey RESTRICT;
ALTER TABLE public.fact_van_hanh_san_xuat
    DROP CONSTRAINT fact_van_hanh_san_xuat_pkey RESTRICT;

-- 4. Đổi tên cột. Các cột chữ hoa phải được đặt trong dấu ngoặc kép khi truy vấn.
ALTER TABLE public.dim_domain RENAME COLUMN "DOMAIN_NAME" TO "TEN_LINH_VUC";
ALTER TABLE public.dim_domain RENAME COLUMN id_domain TO "ID_LINH_VUC";
ALTER TABLE public.dim_don_vi_tinh RENAME COLUMN "id_đơn_vị_tính" TO "ID_DON_VI_TINH";
ALTER TABLE public.dim_kich_ban RENAME COLUMN "id_kịch_bản" TO "ID_KICH_BAN";
ALTER TABLE public.dim_loai_san_luong RENAME COLUMN "id_loại_sản_lượng" TO "ID_LOAI_SAN_LUONG";
ALTER TABLE public.dim_muc_dich RENAME COLUMN id TO "KHOA_MUC_DICH";
ALTER TABLE public.dim_ngay RENAME COLUMN "DATE_TIME" TO "NGAY_GIO";
ALTER TABLE public.dim_ngay RENAME COLUMN id_ngay TO "ID_NGAY";
ALTER TABLE public.dim_san_pham RENAME COLUMN id TO "KHOA_SAN_PHAM";
ALTER TABLE public.fact_an_toan_moi_truong RENAME COLUMN "ID_DOMAIN" TO "ID_LINH_VUC";
ALTER TABLE public.fact_an_toan_moi_truong RENAME COLUMN "ID_FACT" TO "ID_BAN_GHI";
ALTER TABLE public.fact_bao_duong_sua_chua RENAME COLUMN "ID_DOMAIN" TO "ID_LINH_VUC";
ALTER TABLE public.fact_bao_duong_sua_chua RENAME COLUMN "ID_FACT" TO "ID_BAN_GHI";
ALTER TABLE public.fact_chat_luong_san_pham RENAME COLUMN "ID_DOMAIN" TO "ID_LINH_VUC";
ALTER TABLE public.fact_chat_luong_san_pham RENAME COLUMN "ID_FACT" TO "ID_BAN_GHI";
ALTER TABLE public.fact_dien RENAME COLUMN "ID_DOMAIN" TO "ID_LINH_VUC";
ALTER TABLE public.fact_dien RENAME COLUMN "ID_FACT" TO "ID_BAN_GHI";
ALTER TABLE public.fact_san_luong RENAME COLUMN "ID_FACT" TO "ID_BAN_GHI";
ALTER TABLE public.fact_tieu_hao RENAME COLUMN "ID_DOMAIN" TO "ID_LINH_VUC";
ALTER TABLE public.fact_tieu_hao RENAME COLUMN "ID_FACT" TO "ID_BAN_GHI";
ALTER TABLE public.fact_van_hanh_san_xuat RENAME COLUMN "ID_DOMAIN" TO "ID_LINH_VUC";
ALTER TABLE public.fact_van_hanh_san_xuat RENAME COLUMN "ID_FACT" TO "ID_BAN_GHI";
ALTER TABLE public.dim_domain RENAME TO dim_linh_vuc;

-- 5. Tạo lại 14 PK và 29 FK, theo thứ tự PK trước FK.
ALTER TABLE public.dim_don_vi_tinh
    ADD CONSTRAINT dim_don_vi_tinh_pkey PRIMARY KEY ("ID_DON_VI_TINH");
ALTER TABLE public.dim_kich_ban
    ADD CONSTRAINT dim_kich_ban_pkey PRIMARY KEY ("ID_KICH_BAN");
ALTER TABLE public.dim_linh_vuc
    ADD CONSTRAINT dim_linh_vuc_pkey PRIMARY KEY ("ID_LINH_VUC");
ALTER TABLE public.dim_loai_san_luong
    ADD CONSTRAINT dim_loai_san_luong_pkey PRIMARY KEY ("ID_LOAI_SAN_LUONG");
ALTER TABLE public.dim_muc_dich
    ADD CONSTRAINT dim_muc_dich_pkey PRIMARY KEY ("KHOA_MUC_DICH");
ALTER TABLE public.dim_ngay
    ADD CONSTRAINT dim_ngay_pkey PRIMARY KEY ("ID_NGAY");
ALTER TABLE public.dim_san_pham
    ADD CONSTRAINT dim_san_pham_pkey PRIMARY KEY ("KHOA_SAN_PHAM");
ALTER TABLE public.fact_an_toan_moi_truong
    ADD CONSTRAINT fact_an_toan_moi_truong_pkey PRIMARY KEY ("ID_BAN_GHI");
ALTER TABLE public.fact_bao_duong_sua_chua
    ADD CONSTRAINT fact_bao_duong_sua_chua_pkey PRIMARY KEY ("ID_BAN_GHI");
ALTER TABLE public.fact_chat_luong_san_pham
    ADD CONSTRAINT fact_chat_luong_san_pham_pkey PRIMARY KEY ("ID_BAN_GHI");
ALTER TABLE public.fact_dien
    ADD CONSTRAINT fact_dien_pkey PRIMARY KEY ("ID_BAN_GHI");
ALTER TABLE public.fact_san_luong
    ADD CONSTRAINT fact_san_luong_pkey PRIMARY KEY ("ID_BAN_GHI");
ALTER TABLE public.fact_tieu_hao
    ADD CONSTRAINT fact_tieu_hao_pkey PRIMARY KEY ("ID_BAN_GHI");
ALTER TABLE public.fact_van_hanh_san_xuat
    ADD CONSTRAINT fact_van_hanh_san_xuat_pkey PRIMARY KEY ("ID_BAN_GHI");

ALTER TABLE public.dim_chi_tieu
    ADD CONSTRAINT legacy_fk_dim_chi_tieu_id_don_vi_tinh FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("ID_DON_VI_TINH");
ALTER TABLE public.fact_an_toan_moi_truong
    ADD CONSTRAINT legacy_fk_fact_an_toan_moi_truong_id_linh_vuc FOREIGN KEY ("ID_LINH_VUC") REFERENCES public.dim_linh_vuc("ID_LINH_VUC"),
    ADD CONSTRAINT legacy_fk_fact_an_toan_moi_truong_id_don_vi_tinh FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("ID_DON_VI_TINH"),
    ADD CONSTRAINT legacy_fk_fact_an_toan_moi_truong_id_kich_ban FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("ID_KICH_BAN"),
    ADD CONSTRAINT legacy_fk_fact_an_toan_moi_truong_id_ngay FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay("ID_NGAY");
ALTER TABLE public.fact_bao_duong_sua_chua
    ADD CONSTRAINT legacy_fk_fact_bao_duong_sua_chua_id_linh_vuc FOREIGN KEY ("ID_LINH_VUC") REFERENCES public.dim_linh_vuc("ID_LINH_VUC"),
    ADD CONSTRAINT legacy_fk_fact_bao_duong_sua_chua_id_don_vi_tinh FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("ID_DON_VI_TINH"),
    ADD CONSTRAINT legacy_fk_fact_bao_duong_sua_chua_id_kich_ban FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("ID_KICH_BAN"),
    ADD CONSTRAINT legacy_fk_fact_bao_duong_sua_chua_id_ngay FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay("ID_NGAY");
ALTER TABLE public.fact_chat_luong_san_pham
    ADD CONSTRAINT legacy_fk_fact_chat_luong_san_pham_id_linh_vuc FOREIGN KEY ("ID_LINH_VUC") REFERENCES public.dim_linh_vuc("ID_LINH_VUC"),
    ADD CONSTRAINT legacy_fk_fact_chat_luong_san_pham_id_don_vi_tinh FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("ID_DON_VI_TINH"),
    ADD CONSTRAINT legacy_fk_fact_chat_luong_san_pham_id_kich_ban FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("ID_KICH_BAN"),
    ADD CONSTRAINT legacy_fk_fact_chat_luong_san_pham_id_ngay FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay("ID_NGAY");
ALTER TABLE public.fact_dien
    ADD CONSTRAINT legacy_fk_fact_dien_id_linh_vuc FOREIGN KEY ("ID_LINH_VUC") REFERENCES public.dim_linh_vuc("ID_LINH_VUC"),
    ADD CONSTRAINT legacy_fk_fact_dien_id_don_vi_tinh FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("ID_DON_VI_TINH"),
    ADD CONSTRAINT legacy_fk_fact_dien_id_kich_ban FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("ID_KICH_BAN"),
    ADD CONSTRAINT legacy_fk_fact_dien_id_ngay FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay("ID_NGAY");
ALTER TABLE public.fact_san_luong
    ADD CONSTRAINT legacy_fk_fact_san_luong_id_don_vi_tinh FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("ID_DON_VI_TINH"),
    ADD CONSTRAINT legacy_fk_fact_san_luong_id_kich_ban FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("ID_KICH_BAN"),
    ADD CONSTRAINT legacy_fk_fact_san_luong_id_loai_san_luong FOREIGN KEY ("ID_LOAI_SAN_LUONG") REFERENCES public.dim_loai_san_luong("ID_LOAI_SAN_LUONG"),
    ADD CONSTRAINT legacy_fk_fact_san_luong_id_ngay FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay("ID_NGAY");
ALTER TABLE public.fact_tieu_hao
    ADD CONSTRAINT legacy_fk_fact_tieu_hao_id_linh_vuc FOREIGN KEY ("ID_LINH_VUC") REFERENCES public.dim_linh_vuc("ID_LINH_VUC"),
    ADD CONSTRAINT legacy_fk_fact_tieu_hao_id_don_vi_tinh FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("ID_DON_VI_TINH"),
    ADD CONSTRAINT legacy_fk_fact_tieu_hao_id_kich_ban FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("ID_KICH_BAN"),
    ADD CONSTRAINT legacy_fk_fact_tieu_hao_id_ngay FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay("ID_NGAY");
ALTER TABLE public.fact_van_hanh_san_xuat
    ADD CONSTRAINT legacy_fk_fact_van_hanh_san_xuat_id_linh_vuc FOREIGN KEY ("ID_LINH_VUC") REFERENCES public.dim_linh_vuc("ID_LINH_VUC"),
    ADD CONSTRAINT legacy_fk_fact_van_hanh_san_xuat_id_don_vi_tinh FOREIGN KEY ("ID_DON_VI_TINH") REFERENCES public.dim_don_vi_tinh("ID_DON_VI_TINH"),
    ADD CONSTRAINT legacy_fk_fact_van_hanh_san_xuat_id_kich_ban FOREIGN KEY ("ID_KICH_BAN") REFERENCES public.dim_kich_ban("ID_KICH_BAN"),
    ADD CONSTRAINT legacy_fk_fact_van_hanh_san_xuat_id_ngay FOREIGN KEY ("ID_NGAY") REFERENCES public.dim_ngay("ID_NGAY");

-- 6. Kiểm tra quy ước tên trên các bảng dim/fact trước khi commit.
DO $xac_nhan$
DECLARE
    ten_lech text[];
BEGIN
    SELECT array_agg(format('%I.%I', r.relname, a.attname) ORDER BY r.relname, a.attname)
    INTO ten_lech
    FROM pg_class r
    JOIN pg_namespace n ON n.oid = r.relnamespace
    JOIN pg_attribute a ON a.attrelid = r.oid AND a.attnum > 0 AND NOT a.attisdropped
    WHERE n.nspname = 'public'
      AND r.relkind IN ('r', 'p')
      AND left(r.relname, 4) IN ('dim_', 'fact_')
      AND (r.relname COLLATE "C" !~ '^[a-z][a-z0-9_]*$'
           OR a.attname COLLATE "C" !~ '^[A-Z][A-Z0-9_]*$'
           OR r.relname LIKE '%domain%'
           OR a.attname IN ('ID_DOMAIN', 'DOMAIN_NAME', 'ID_FACT', 'DATE_TIME'));

    IF ten_lech IS NOT NULL THEN
        RAISE EXCEPTION 'Vẫn còn tên ngoài quy ước: %', array_to_string(ten_lech, ', ');
    END IF;
END;
$xac_nhan$;

COMMIT;
