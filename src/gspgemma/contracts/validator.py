from __future__ import annotations

from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError
from referencing import Registry, Resource

from gspgemma.contracts.loader import (
    SchemaCatalog,
    load_json,
    load_schema_catalog,
    schema_registry_schema_path,
)
from gspgemma.paths import SCHEMA_ROOT, resolve_project_path
from gspgemma.reports import utc_now, write_report


class ContractValidationError(ValueError):
    def __init__(self, message: str, *, path: str = "$") -> None:
        super().__init__(message)
        self.path = path


def json_path(error: ValidationError) -> str:
    if not error.absolute_path:
        return "$"
    return "$." + ".".join(str(part) for part in error.absolute_path)


def build_schema_registry(catalog: SchemaCatalog) -> Registry:
    registry = Registry()
    all_schemas = {
        **catalog.schemas_by_name,
        "schema-registry.schema": load_json(schema_registry_schema_path(catalog.schema_root)),
    }
    all_paths = {
        **catalog.paths_by_name,
        "schema-registry.schema": schema_registry_schema_path(catalog.schema_root),
    }
    for schema_path in catalog.schema_root.glob("*.schema.json"):
        all_schemas.setdefault(schema_path.stem, load_json(schema_path))
        all_paths.setdefault(schema_path.stem, schema_path)

    for name, schema in all_schemas.items():
        path = all_paths[name]
        resource = Resource.from_contents(schema)
        aliases = {path.resolve().as_uri(), f"schema://contracts/{path.name}", path.name}
        if schema_id := schema.get("$id"):
            aliases.add(schema_id)
        for alias in aliases:
            registry = registry.with_resource(alias, resource)
    return registry


def validate_instance(
    instance: dict[str, Any],
    schema: dict[str, Any],
    registry: Registry,
) -> None:
    validator = Draft202012Validator(
        schema,
        registry=registry,
        format_checker=FormatChecker(),
    )
    errors = sorted(validator.iter_errors(instance), key=lambda err: list(err.absolute_path))
    if errors:
        error = errors[0]
        raise ContractValidationError(error.message, path=json_path(error))


def validate_schema_registry(schema_root: Path | str = SCHEMA_ROOT) -> None:
    root = resolve_project_path(schema_root)
    catalog = load_schema_catalog(root)
    registry = build_schema_registry(catalog)
    schema = load_json(root / "schema-registry.schema.json")
    validate_instance(catalog.registry, schema, registry)


def validate_contracts(
    schema_root: Path | str = SCHEMA_ROOT, *, write: bool = True
) -> dict[str, Any]:
    root = resolve_project_path(schema_root)
    failures: list[dict[str, Any]] = []
    checked_count = 0

    try:
        catalog = load_schema_catalog(root)
        registry = build_schema_registry(catalog)
        registry_schema = load_json(root / "schema-registry.schema.json")
        validate_instance(catalog.registry, registry_schema, registry)
        checked_count += 1

        for schema_path in root.glob("*.schema.json"):
            schema = load_json(schema_path)
            Draft202012Validator.check_schema(schema)
            checked_count += 1
    except Exception as exc:  # noqa: BLE001 - report must capture any contract loading failure
        failures.append({"file": str(root), "error": str(exc), "json_path": "$"})

    report: dict[str, Any] = {
        "status": "pass" if not failures else "fail",
        "generated_at": utc_now(),
        "checked_count": checked_count,
        "failed_count": len(failures),
        "failures": failures,
    }
    if write:
        write_report("contracts_validation.json", report)
    return report
