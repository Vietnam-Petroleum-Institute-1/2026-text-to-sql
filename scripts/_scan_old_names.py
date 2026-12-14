import json
from pathlib import Path

p = Path(r"d:\VPI_Projects\CNKLHD\cnklhd-kms-portal\cnklhd-kms-portal\backend\src\modules\dashboard\native-dashboard.catalog.json")
data = json.loads(p.read_text(encoding="utf-8"))
needles = [
    "id_ngay", "ID_FACT", "ID_DOMAIN", "dim_domain", "id_domain", "DOMAIN_NAME",
    "id_đơn_vị_tính", "id_kịch_bản", "id_loại_sản_lượng", "DATE_TIME",
    "ID_BAN_GHI", "ID_LINH_VUC", "NGAY_GIO", "KHOA_MUC_DICH", "KHOA_SAN_PHAM",
]
print("=== DATASETS ===")
for ds in data["datasets"]:
    sql = ds.get("sql") or ""
    hits = {n: sql.count(n) for n in needles if n in sql}
    cols = [c.get("name") for c in ds.get("columns", [])]
    colhits = [c for c in cols if any(n in str(c) for n in needles)]
    if hits or colhits:
        print(f"ds id={ds.get('id')} dialect={ds.get('dialect')} sql_hits={hits} colhits={colhits}")

print("=== CHARTS ===")
text = json.dumps(data["charts"], ensure_ascii=False)
for n in needles:
    c = text.count(n)
    if c:
        print(n, c)

print("=== FILTERS / LAYOUT ===")
for section in ("filters", "layout", "labelColors"):
    blob = json.dumps(data[section], ensure_ascii=False)
    hits = {n: blob.count(n) for n in needles if n in blob}
    if hits:
        print(section, hits)
