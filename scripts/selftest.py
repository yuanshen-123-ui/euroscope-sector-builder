#!/usr/bin/env python3
"""Build every template and run the strict validator (smoke test)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "scripts" / "build_sector.py"
VALIDATE = ROOT / "scripts" / "validate_sector.py"
TEMPLATES = [
    ROOT / "templates" / "KSFO_DEMO.json",
    ROOT / "templates" / "KSFO_TWO_SECTOR.json",
    ROOT / "templates" / "KSFO_FEATURES.json",
]


def main() -> int:
    failures = 0
    with tempfile.TemporaryDirectory(prefix="euroscope-selftest-") as tmp:
        tmp_path = Path(tmp)
        for spec in TEMPLATES:
            out = tmp_path / spec.stem
            build = subprocess.run(
                [sys.executable, str(BUILD), str(spec), "--out", str(out)],
                text=True,
                capture_output=True,
            )
            data = json.loads(spec.read_text(encoding="utf-8"))
            base = data.get("base_name") or data["info"]["code"]
            sct = out / f"{base}.sct2"
            ese = out / f"{base}.ese"
            if build.returncode != 0 or not sct.exists() or not ese.exists():
                failures += 1
                print(f"FAIL build {spec.name}")
                print((build.stdout or "") + (build.stderr or ""))
                continue
            check = subprocess.run(
                [sys.executable, str(VALIDATE), str(sct), str(ese), "--strict"],
                text=True,
                capture_output=True,
            )
            if check.returncode != 0:
                failures += 1
                print(f"FAIL validate {spec.name}")
                print((check.stdout or "") + (check.stderr or ""))
            else:
                print(f"PASS {spec.name}")
    if failures:
        print(f"FAILED: {failures} template(s)")
        return 1
    print("OK: all templates build and validate")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
