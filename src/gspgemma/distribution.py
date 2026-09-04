from __future__ import annotations

import json
import tarfile
import zipfile
from pathlib import Path
from typing import Any

from gspgemma.reports import utc_now

FORBIDDEN_PARTS = {
    ".git",
    ".playwright-cli",
    ".pytest_cache",
    "__pycache__",
    "output",
    "private",
    "test-results",
}
FORBIDDEN_FRAGMENTS = {
    ".pytest-tmp",
    "answer_key",
    "human_eval_answer_key",
    "human_review_results",
}
FORBIDDEN_PATH_FRAGMENTS = {
    "/docs/archive/",
    "/docs/internal/",
    "/reports-release/",
}
REQUIRED_WHEEL_SUFFIXES = {
    "gspgemma/__init__.py",
    "gspgemma/api.py",
    "gspgemma/resources/obligations/default.yaml",
    "gspgemma/resources/demo/corpus/release_decision.md",
    "gspgemma/resources/demo/qa_gold.json",
    "gspgemma/resources/upstream.lock.json",
}
REQUIRED_SDIST_PATHS = {
    "README.md",
    "STATUS.md",
    "docs/00_GSP_NON_DEGRADATION_CONTRACT.md",
    "docs/10_OPERATIONAL_PRECEDENCE.md",
    "docs/CURRENT_RESULTS.md",
    "docs/GOVERNANCE_AND_AUTHORITY.md",
    "docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md",
    "docs/METRICS_REFERENCE.md",
    "docs/README.md",
    "docs/RELEASE_NOTES_V0_2.md",
    "docs/RELEASE_NOTES_V0_3.md",
    "docs/RELEASE_NOTES_V0_3_1.md",
    "docs/REPRODUCIBILITY.md",
    "docs/USER_GUIDE_ES.md",
}


class DistributionAuditError(RuntimeError):
    pass


def normalized_archive_name(name: str) -> str:
    return name.replace("\\", "/").strip("/")


def forbidden_reason(name: str) -> str | None:
    normalized = normalized_archive_name(name).casefold()
    parts = set(normalized.split("/"))
    if parts & {value.casefold() for value in FORBIDDEN_PARTS}:
        return f"forbidden path component: {sorted(parts & FORBIDDEN_PARTS)[0]}"
    for fragment in FORBIDDEN_FRAGMENTS:
        if fragment.casefold() in normalized:
            return f"forbidden path fragment: {fragment}"
    framed = f"/{normalized}/"
    for fragment in FORBIDDEN_PATH_FRAGMENTS:
        if fragment.casefold() in framed:
            return f"forbidden path fragment: {fragment.strip('/')}"
    return None


def sdist_payload_names(entries: list[str]) -> set[str]:
    payload: set[str] = set()
    for entry in entries:
        _, separator, relative = entry.partition("/")
        if separator and relative:
            payload.add(relative.rstrip("/"))
    return payload


def wheel_names(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        return [normalized_archive_name(name) for name in archive.namelist()]


def sdist_names(path: Path) -> list[str]:
    with tarfile.open(path, "r:gz") as archive:
        return [normalized_archive_name(member.name) for member in archive.getmembers()]


def audit_distribution(wheel: Path | str, sdist: Path | str) -> dict[str, Any]:
    wheel_path = Path(wheel).expanduser().resolve()
    sdist_path = Path(sdist).expanduser().resolve()
    failures: list[dict[str, str]] = []
    if not wheel_path.is_file():
        failures.append({"artifact": str(wheel_path), "error": "wheel not found"})
        wheel_entries: list[str] = []
    else:
        wheel_entries = wheel_names(wheel_path)
    if not sdist_path.is_file():
        failures.append({"artifact": str(sdist_path), "error": "sdist not found"})
        sdist_entries: list[str] = []
    else:
        sdist_entries = sdist_names(sdist_path)

    for artifact, entries in (("wheel", wheel_entries), ("sdist", sdist_entries)):
        for entry in entries:
            if reason := forbidden_reason(entry):
                failures.append({"artifact": artifact, "file": entry, "error": reason})

    for required in sorted(REQUIRED_WHEEL_SUFFIXES):
        if not any(entry.endswith(required) for entry in wheel_entries):
            failures.append(
                {"artifact": "wheel", "file": required, "error": "required resource missing"}
            )

    sdist_payload = sdist_payload_names(sdist_entries)
    for required in sorted(REQUIRED_SDIST_PATHS):
        if required not in sdist_payload:
            failures.append(
                {
                    "artifact": "sdist",
                    "file": required,
                    "error": "required current documentation missing",
                }
            )

    metadata_names = [name for name in wheel_entries if name.endswith(".dist-info/METADATA")]
    if metadata_names and wheel_path.is_file():
        with zipfile.ZipFile(wheel_path) as archive:
            metadata = archive.read(metadata_names[0]).decode("utf-8", errors="replace")
        if "License-Expression: MIT" not in metadata and "License: MIT" not in metadata:
            failures.append(
                {"artifact": "wheel", "file": metadata_names[0], "error": "MIT metadata missing"}
            )

    report: dict[str, Any] = {
        "status": "pass" if not failures else "fail",
        "generated_at": utc_now(),
        "wheel": str(wheel_path),
        "sdist": str(sdist_path),
        "wheel_entry_count": len(wheel_entries),
        "sdist_entry_count": len(sdist_entries),
        "failed_count": len(failures),
        "failures": failures,
    }
    if failures:
        raise DistributionAuditError(json.dumps(report, indent=2, sort_keys=True))
    return report
