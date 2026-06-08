from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gspgemma.paths import reports_root


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def write_report(name: str, payload: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / name
    target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target
