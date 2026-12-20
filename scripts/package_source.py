#!/usr/bin/env python3
"""Write submission/미리_MIRI_소스.zip — the source snapshot of the rev4 submission."""
from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submission" / "미리_MIRI_소스.zip"

INCLUDE_FILES = [
    "README.md", "requirements.txt",
    "submission/deck.html", "submission/검증_기록.md", "submission/제출_체크리스트.md",
    "submission/assets/미리_MIRI_데모영상.srt",
]
INCLUDE_GLOBS = [
    "data/**/*", "miri/**/*", "runs/**/*", "scripts/*.py", "tests/*.py",
]
EXCLUDE_PARTS = {"__pycache__", ".pytest_cache"}
EXCLUDE_SUFFIX = {".pyc", ".bak"}


def main() -> int:
    files: set[str] = set()
    for rel in INCLUDE_FILES:
        if (ROOT / rel).exists():
            files.add(rel)
    for pattern in INCLUDE_GLOBS:
        for p in ROOT.glob(pattern):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if any(part in EXCLUDE_PARTS for part in p.parts) or p.suffix in EXCLUDE_SUFFIX:
                continue
            if rel == "submission/미리_MIRI_소스.zip":
                continue
            files.add(rel)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in sorted(files):
            info = zipfile.ZipInfo(rel, date_time=(2026, 12, 20, 14, 50, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, (ROOT / rel).read_bytes())
    print(f"{OUT.relative_to(ROOT)}: {len(files)} files, {OUT.stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
