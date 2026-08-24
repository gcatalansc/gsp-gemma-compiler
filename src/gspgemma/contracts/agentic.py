from __future__ import annotations

import copy
import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from gspgemma.paths import UPSTREAM_ROOT
from gspgemma.resources import upstream_lock_payload

PUBLIC_AGENTIC_SCHEMAS = {
    "agentic.action.program": "agentic-action-program-v2",
    "deterministic.agentic.route": "deterministic-agentic-route-v2",
    "agentic.action.proposal": "agentic-action-proposal.v2",
}
COMMON_SCHEMA_NAME = "agentic.decision.common"


class LockedUpstreamError(RuntimeError):
    """Raised when the selected canonical package diverges from its lock."""


class AgenticContractValidationError(ValueError):
    """Raised when a compiled agentic boundary violates the canonical schema."""


@dataclass(frozen=True)
class AgenticContracts:
    schemas: dict[str, dict[str, Any]]
    shared_schema: dict[str, Any]
    registry: Registry
    tag: str
    manifest_sha256: str

    def validator(self, contract_name: str) -> Draft202012Validator:
        try:
            schema = self.schemas[contract_name]
        except KeyError as exc:
            raise KeyError(f"Unknown agentic contract: {contract_name}") from exc
        return Draft202012Validator(schema, registry=self.registry)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _manifest_rows(path: Path) -> dict[str, dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return {str(row.get("path", "")): row for row in csv.DictReader(handle)}


def _verify_locked_file(
    root: Path,
    relative: str,
    rows: dict[str, dict[str, str]],
) -> Path:
    row = rows.get(relative)
    if row is None:
        raise LockedUpstreamError(f"locked manifest does not declare {relative}")
    if row.get("exact_match") != "YES":
        raise LockedUpstreamError(f"locked manifest does not mark {relative} exact")
    path = root / Path(relative)
    if not path.is_file():
        raise LockedUpstreamError(f"locked upstream file is missing: {relative}")
    actual = _sha256(path)
    expected = str(row.get("sha256_in_slice", ""))
    if actual != expected:
        raise LockedUpstreamError(
            f"locked upstream sha256 mismatch for {relative}: "
            f"expected={expected} actual={actual}"
        )
    return path


def load_agentic_contracts(
    upstream_root: Path | str = UPSTREAM_ROOT,
) -> AgenticContracts:
    root = Path(upstream_root).expanduser().resolve()
    lock = upstream_lock_payload()
    manifest = root / "HASH_MANIFEST.csv"
    if not manifest.is_file():
        raise LockedUpstreamError(f"locked upstream manifest is missing: {manifest}")
    actual_manifest = _sha256(manifest)
    expected_manifest = str(lock.get("hash_manifest_sha256", ""))
    if actual_manifest != expected_manifest:
        raise LockedUpstreamError(
            "locked upstream manifest sha256 mismatch: "
            f"expected={expected_manifest} actual={actual_manifest}"
        )
    rows = _manifest_rows(manifest)

    release_path = _verify_locked_file(root, "RELEASE.json", rows)
    version_path = _verify_locked_file(root, "VERSION", rows)
    release = json.loads(release_path.read_text(encoding="utf-8"))
    if release.get("tag") != lock.get("tag") or version_path.read_text(
        encoding="utf-8"
    ).strip() != "0.3.0":
        raise LockedUpstreamError("locked upstream release metadata does not match v0.3.0")

    registry_relative = "core/gsp/schemas/schema-registry.json"
    registry_path = _verify_locked_file(root, registry_relative, rows)
    registry_payload = json.loads(registry_path.read_text(encoding="utf-8"))
    registry_entries = {
        str(item.get("schema_name", "")): item
        for item in registry_payload.get("schemas", [])
    }

    requested_names = [COMMON_SCHEMA_NAME, *PUBLIC_AGENTIC_SCHEMAS]
    loaded: dict[str, dict[str, Any]] = {}
    schema_registry = Registry()
    for contract_name in requested_names:
        entry = registry_entries.get(contract_name)
        if entry is None:
            raise LockedUpstreamError(
                f"locked registry does not declare {contract_name}"
            )
        relative = f"core/gsp/{entry['path']}"
        schema_path = _verify_locked_file(root, relative, rows)
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        if schema.get("$id") != entry.get("schema_id"):
            raise LockedUpstreamError(
                f"locked registry schema_id diverges for {contract_name}"
            )
        Draft202012Validator.check_schema(schema)
        resource = Resource.from_contents(schema)
        schema_registry = schema_registry.with_resource(str(schema["$id"]), resource)
        schema_registry = schema_registry.with_resource(schema_path.name, resource)
        loaded[contract_name] = schema

    for contract_name, version in PUBLIC_AGENTIC_SCHEMAS.items():
        schema = loaded[contract_name]
        version_field = {
            "agentic.action.program": "program_version",
            "deterministic.agentic.route": "route_version",
            "agentic.action.proposal": "schema_version",
        }[contract_name]
        if schema.get("properties", {}).get(version_field, {}).get("const") != version:
            raise LockedUpstreamError(
                f"locked schema version diverges for {contract_name}"
            )

    return AgenticContracts(
        schemas={name: loaded[name] for name in PUBLIC_AGENTIC_SCHEMAS},
        shared_schema=loaded[COMMON_SCHEMA_NAME],
        registry=schema_registry,
        tag=str(lock["tag"]),
        manifest_sha256=actual_manifest,
    )


def agentic_schema(contract_name: str) -> dict[str, Any]:
    return copy.deepcopy(load_agentic_contracts().schemas[contract_name])


def agentic_validator(contract_name: str) -> Draft202012Validator:
    return load_agentic_contracts().validator(contract_name)


def assert_agentic_contract(contract_name: str, payload: dict[str, Any]) -> None:
    errors = sorted(
        agentic_validator(contract_name).iter_errors(payload),
        key=lambda error: list(error.absolute_path),
    )
    if errors:
        rendered = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: "
            f"{error.message}"
            for error in errors
        )
        raise AgenticContractValidationError(
            f"{contract_name} violates locked canonical schema: {rendered}"
        )


def model_output_proposal_schema() -> dict[str, Any]:
    """Bundle canonical shared refs for model APIs that cannot resolve registry URIs."""
    contracts = load_agentic_contracts()
    proposal = copy.deepcopy(contracts.schemas["agentic.action.proposal"])
    proposal["$defs"] = copy.deepcopy(contracts.shared_schema["$defs"])

    def rewrite(value: Any) -> None:
        if isinstance(value, dict):
            ref = value.get("$ref")
            prefix = "schema://contracts/agentic-decision-common#/$defs/"
            if isinstance(ref, str) and ref.startswith(prefix):
                value["$ref"] = f"#/$defs/{ref.removeprefix(prefix)}"
            for child in value.values():
                rewrite(child)
        elif isinstance(value, list):
            for child in value:
                rewrite(child)

    rewrite(proposal)
    Draft202012Validator.check_schema(proposal)
    return proposal
