from __future__ import annotations

import os
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parents[1]
UPSTREAM_ROOT = PROJECT_ROOT / "upstream_gsp_exact"
GSP_ROOT = UPSTREAM_ROOT / "core" / "gsp"
SCHEMA_ROOT = GSP_ROOT / "schemas"
FIXTURE_ROOT = GSP_ROOT / "fixtures" / "contracts"
REPORTS_ROOT = PROJECT_ROOT / "reports"
REPORTS_ENV_VAR = "GSPGEMMA_REPORTS_DIR"
HASH_MANIFEST = UPSTREAM_ROOT / "HASH_MANIFEST.csv"
_REPORTS_ROOT_OVERRIDE: Path | None = None


def resolve_project_path(path: Path | str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return PROJECT_ROOT / candidate


def reports_root() -> Path:
    if _REPORTS_ROOT_OVERRIDE is not None:
        return _REPORTS_ROOT_OVERRIDE
    override = os.environ.get(REPORTS_ENV_VAR)
    if override:
        return resolve_project_path(override)
    return REPORTS_ROOT


def set_reports_root_override(path: Path | str | None) -> None:
    global _REPORTS_ROOT_OVERRIDE
    _REPORTS_ROOT_OVERRIDE = resolve_project_path(path) if path is not None else None
