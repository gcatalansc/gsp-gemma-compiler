from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gspgemma.paths import SCHEMA_ROOT, resolve_project_path


@dataclass(frozen=True)
class SchemaEntry:
    schema_name: str
    schema_id: str
    path: Path


@dataclass(frozen=True)
class SchemaCatalog:
    schema_root: Path
    registry: dict[str, Any]
    schemas_by_name: dict[str, dict[str, Any]]
    paths_by_name: dict[str, Path]

    def schema(self, name: str) -> dict[str, Any]:
        return self.schemas_by_name[name]


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def schema_registry_path(schema_root: Path | str = SCHEMA_ROOT) -> Path:
    root = resolve_project_path(schema_root)
    return root / "schema-registry.json"


def schema_registry_schema_path(schema_root: Path | str = SCHEMA_ROOT) -> Path:
    root = resolve_project_path(schema_root)
    return root / "schema-registry.schema.json"


def load_schema_catalog(schema_root: Path | str = SCHEMA_ROOT) -> SchemaCatalog:
    root = resolve_project_path(schema_root)
    registry = load_json(root / "schema-registry.json")
    schemas_by_name: dict[str, dict[str, Any]] = {}
    paths_by_name: dict[str, Path] = {}

    for entry in registry["schemas"]:
        schema_path = root.parent / entry["path"]
        schemas_by_name[entry["schema_name"]] = load_json(schema_path)
        paths_by_name[entry["schema_name"]] = schema_path

    return SchemaCatalog(
        schema_root=root,
        registry=registry,
        schemas_by_name=schemas_by_name,
        paths_by_name=paths_by_name,
    )
