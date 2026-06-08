from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from gspgemma.contracts.guards import NonDegradationError, run_compilation_non_degradation_guards
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import (
    ContractValidationError,
    build_schema_registry,
    validate_instance,
)
from gspgemma.paths import FIXTURE_ROOT, SCHEMA_ROOT, resolve_project_path
from gspgemma.reports import utc_now, write_report


def load_fixture(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("fixture root must be an object")
    return loaded


def fixture_expected_valid(path: Path) -> bool:
    name = path.stem
    if "__valid_" in name:
        return True
    if "__invalid_" in name:
        return False
    raise ValueError("fixture filename must contain __valid_ or __invalid_")


def replay_fixtures(
    fixtures: Path | str = FIXTURE_ROOT,
    schema_root: Path | str = SCHEMA_ROOT,
    *,
    write: bool = True,
) -> dict[str, Any]:
    fixtures_root = resolve_project_path(fixtures)
    catalog = load_schema_catalog(schema_root)
    registry = build_schema_registry(catalog)

    failures: list[dict[str, Any]] = []
    checked_count = 0

    for fixture_path in sorted(fixtures_root.glob("*.yaml")):
        checked_count += 1
        expected_valid = fixture_expected_valid(fixture_path)
        try:
            fixture = load_fixture(fixture_path)
            contracts = fixture.get("meta", {}).get("expected_contracts", [])
            if len(contracts) != 1:
                raise ValueError("fixture must declare exactly one expected contract")
            schema_name = contracts[0]
            schema = catalog.schema(schema_name)
            payload = fixture["payload"]
            validate_instance(payload, schema, registry)
            if schema_name == "compilation.bundle":
                run_compilation_non_degradation_guards(payload)
            accepted = True
            error = None
            json_path = "$"
        except (ContractValidationError, NonDegradationError) as exc:
            accepted = False
            error = str(exc)
            json_path = getattr(exc, "path", "$")
        except Exception as exc:  # noqa: BLE001 - replay report must preserve unexpected failures
            accepted = False
            error = str(exc)
            json_path = "$"

        if expected_valid != accepted:
            fallback_error = (
                "invalid fixture was accepted" if accepted else "valid fixture was rejected"
            )
            failures.append(
                {
                    "file": str(fixture_path),
                    "fixture": fixture_path.name,
                    "error": error if error else fallback_error,
                    "expected_valid": expected_valid,
                    "accepted": accepted,
                    "json_path": json_path,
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
        write_report("fixture_replay.json", report)
    return report
