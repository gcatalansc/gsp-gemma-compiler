from __future__ import annotations

import csv
import hashlib
from pathlib import Path
from typing import Any

from gspgemma.paths import HASH_MANIFEST, UPSTREAM_ROOT, resolve_project_path
from gspgemma.reports import utc_now, write_report


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_upstream_hashes(
    manifest: Path | str = HASH_MANIFEST,
    upstream_root: Path = UPSTREAM_ROOT,
    *,
    write: bool = True,
) -> dict[str, Any]:
    manifest_path = resolve_project_path(manifest)
    failures: list[dict[str, Any]] = []
    checked_count = 0

    if not manifest_path.exists():
        failures.append({"file": str(manifest_path), "error": "manifest not found"})
    else:
        with manifest_path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                checked_count += 1
                relative = row.get("path", "")
                expected = row.get("sha256_in_slice", "")
                exact_match = row.get("exact_match", "")
                target = upstream_root / relative

                if exact_match != "YES":
                    failures.append(
                        {
                            "file": relative,
                            "error": "manifest exact_match is not YES",
                            "actual": exact_match,
                        }
                    )
                    continue

                if not target.exists():
                    failures.append({"file": relative, "error": "file not found"})
                    continue

                actual = sha256_file(target)
                if actual != expected:
                    failures.append(
                        {
                            "file": relative,
                            "error": "sha256 mismatch",
                            "expected": expected,
                            "actual": actual,
                        }
                    )

    report: dict[str, Any] = {
        "status": "pass" if not failures else "fail",
        "generated_at": utc_now(),
        "checked_count": checked_count,
        "failed_count": len(failures),
        "failures": failures,
    }
    if write:
        write_report("upstream_hashes.json", report)
    return report
