"""Đọc logs/runs.jsonl và ghi bản JSON thụt dòng để xem.

runs.jsonl giữ nguyên mỗi lượt một dòng, vì run_log.ipynb đọc theo dòng.
Bản đẹp mặc định là logs/runs.json.
"""

import argparse
import json
from pathlib import Path


def notebook_dir() -> Path:
    return Path(__file__).resolve().parent


def load_runs(path: Path) -> list[dict]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{number}: {exc}") from exc
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="In đẹp nhật ký runs.jsonl")
    parser.add_argument(
        "source",
        nargs="?",
        type=Path,
        help="File jsonl. Mặc định: logs/runs.jsonl cạnh script.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="File JSON thụt dòng. Mặc định: cùng thư mục, đuôi .json.",
    )
    args = parser.parse_args()
    source = args.source or (notebook_dir() / "logs" / "runs.jsonl")
    if not source.is_file():
        raise SystemExit(f"Không thấy {source}")
    output = args.output or source.with_suffix(".json")
    rows = load_runs(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"{len(rows)} lượt: {source} -> {output}")


if __name__ == "__main__":
    main()
