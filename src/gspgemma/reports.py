from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from gspgemma.paths import REPORTS_ROOT


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def write_report(name: str, payload: dict[str, Any], reports_root: Path = REPORTS_ROOT) -> Path:
    reports_root.mkdir(parents=True, exist_ok=True)
    target = reports_root / name
    target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target
