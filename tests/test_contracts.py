from __future__ import annotations

import json

import pytest
import yaml

from gspgemma.contracts.fixture_replay import replay_fixtures
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import (
    ContractValidationError,
    build_schema_registry,
    validate_contracts,
    validate_instance,
    validate_schema_registry,
)
from gspgemma.paths import FIXTURE_ROOT


def fixture_payload(name: str) -> dict[str, object]:
    fixture = yaml.safe_load((FIXTURE_ROOT / name).read_text(encoding="utf-8"))
    return fixture["payload"]


def test_schema_registry_validates() -> None:
    validate_schema_registry()


def test_valid_evidence_bundle_fixture_passes() -> None:
    catalog = load_schema_catalog()
    registry = build_schema_registry(catalog)
    payload = fixture_payload("evidence_bundle__valid_min.yaml")

    validate_instance(payload, catalog.schema("evidence.bundle"), registry)


def test_invalid_evidence_bundle_fixture_fails() -> None:
    catalog = load_schema_catalog()
    registry = build_schema_registry(catalog)
    payload = fixture_payload("evidence_bundle__invalid_missing_required.yaml")

    with pytest.raises(ContractValidationError):
        validate_instance(payload, catalog.schema("evidence.bundle"), registry)


def test_fixture_replay_respects_valid_and_invalid_fixtures() -> None:
    report = replay_fixtures(write=False)

    assert report["status"] == "pass"
    assert report["checked_count"] > 0
    assert report["failed_count"] == 0


def test_contract_commands_write_reports(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(tmp_path))
    contracts_report = tmp_path / "contracts_validation.json"
    fixture_report = tmp_path / "fixture_replay.json"

    validate_contracts(write=True)
    replay_fixtures(write=True)

    assert json.loads(contracts_report.read_text(encoding="utf-8"))["status"] == "pass"
    assert json.loads(fixture_report.read_text(encoding="utf-8"))["status"] == "pass"
