from __future__ import annotations

import os
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
SOURCE_PROJECT_ROOT = PACKAGE_ROOT.parents[1]
PROJECT_ROOT = (
    SOURCE_PROJECT_ROOT
    if (SOURCE_PROJECT_ROOT / "pyproject.toml").is_file()
    else Path.cwd().resolve()
)
UPSTREAM_ENV_VAR = "GSPGEMMA_UPSTREAM_ROOT"
PUBLIC_SPEC_ROOT = PROJECT_ROOT.parent / "gsp-spec"


def discover_upstream_root() -> Path:
    override = os.environ.get(UPSTREAM_ENV_VAR)
    if override:
        return Path(override).expanduser().resolve()
    return PUBLIC_SPEC_ROOT.resolve()


UPSTREAM_ROOT = discover_upstream_root()
GSP_ROOT = UPSTREAM_ROOT / "core" / "gsp"
SCHEMA_ROOT = GSP_ROOT / "schemas"
FIXTURE_ROOT = GSP_ROOT / "fixtures" / "contracts"
REPORTS_ROOT = PROJECT_ROOT / "reports"
REPORTS_ENV_VAR = "GSPGEMMA_REPORTS_DIR"
HASH_MANIFEST = UPSTREAM_ROOT / "HASH_MANIFEST.csv"
_REPORTS_ROOT_OVERRIDE: Path | None = None
_REPORTS_ROOT_OVERRIDE_ENV: str | None = None


def resolve_project_path(path: Path | str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    if candidate.parts and candidate.parts[0] == "upstream_gsp_exact":
        return UPSTREAM_ROOT.parent / candidate
    return PROJECT_ROOT / candidate


def reports_root() -> Path:
    global _REPORTS_ROOT_OVERRIDE
    global _REPORTS_ROOT_OVERRIDE_ENV
    if _REPORTS_ROOT_OVERRIDE is not None:
        if os.environ.get(REPORTS_ENV_VAR) != _REPORTS_ROOT_OVERRIDE_ENV:
            _REPORTS_ROOT_OVERRIDE = None
            _REPORTS_ROOT_OVERRIDE_ENV = None
        else:
            return _REPORTS_ROOT_OVERRIDE
    override = os.environ.get(REPORTS_ENV_VAR)
    if override:
        return resolve_project_path(override)
    return REPORTS_ROOT


def set_reports_root_override(path: Path | str | None) -> None:
    global _REPORTS_ROOT_OVERRIDE
    global _REPORTS_ROOT_OVERRIDE_ENV
    _REPORTS_ROOT_OVERRIDE = resolve_project_path(path) if path is not None else None
    _REPORTS_ROOT_OVERRIDE_ENV = os.environ.get(REPORTS_ENV_VAR) if path is not None else None
