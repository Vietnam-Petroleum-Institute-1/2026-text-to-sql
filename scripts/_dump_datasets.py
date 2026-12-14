import json
from pathlib import Path

p = Path(r"d:\VPI_Projects\CNKLHD\cnklhd-kms-portal\cnklhd-kms-portal\backend\src\modules\dashboard\native-dashboard.catalog.json")
data = json.loads(p.read_text(encoding="utf-8"))

for ds in data["datasets"]:
    if ds["id"] not in (5, 8, 16):
        continue
    print("=" * 20, "DATASET", ds["id"])
    print("--- columns ---")
    for c in ds.get("columns", []):
        print(c.get("name"), "|", (c.get("expression") or "")[:120])
    print("--- metrics ---")
    for m in ds.get("metrics", []):
        print(m.get("name"), "|", (m.get("expression") or m.get("sqlExpression") or "")[:160])
    print("--- sql ---")
    print(ds["sql"])
    print()
