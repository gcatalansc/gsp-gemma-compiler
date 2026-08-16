from __future__ import annotations

from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml

from gspgemma.paths import PROJECT_ROOT

PACKAGE_RESOURCES = files("gspgemma").joinpath("resources")


def resource_path(*parts: str, source_fallback: Path | None = None) -> Path:
    candidate = PACKAGE_RESOURCES.joinpath(*parts)
    if candidate.is_file() or candidate.is_dir():
        return Path(str(candidate))
    if source_fallback is not None and source_fallback.exists():
        return source_fallback
    raise FileNotFoundError(f"Packaged resource not found: {'/'.join(parts)}")


def obligation_profile_root() -> Path:
    return resource_path(
        "obligations",
        source_fallback=PROJECT_ROOT / "config" / "obligations",
    )


def demo_resource_root() -> Path:
    return resource_path(
        "demo",
        source_fallback=PROJECT_ROOT / "examples" / "demo",
    )


def upstream_lock_payload() -> dict[str, Any]:
    path = resource_path(
        "upstream.lock.json",
        source_fallback=PROJECT_ROOT / "upstream.lock.json",
    )
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("upstream.lock.json must contain an object")
    return payload
