from __future__ import annotations

import importlib
import json
import shutil
from pathlib import Path

import pytest

import gspgemma
from gspgemma import paths
from gspgemma.paths import PROJECT_ROOT, UPSTREAM_ROOT

EXPECTED_LOCK = {
    "tag": "gsp-exact-2026.08.23",
    "commit_sha": "3578fe7217e9670e7e6f6bd4d992e2b0450bdab5",
    "archive_url": (
        "https://github.com/gcatalansc/gsp-spec/releases/download/"
        "gsp-exact-2026.08.23/gsp-exact-2026.08.23.zip"
    ),
    "archive_sha256": (
        "4ecb3f38863aa7652a185c54320b0d36593b5341d0f2e24744d7d4f2e995f448"
    ),
    "hash_manifest_sha256": (
        "10827ff0004bca4a0fa0fcab09a8d83df0538069662d697b932df1a0dc347bff"
    ),
}


def _agentic_contracts_module():
    return importlib.import_module("gspgemma.contracts.agentic")


def test_v031_is_the_alignment_patch_version() -> None:
    pyproject = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = "0.3.1"' in pyproject
    assert gspgemma.__version__ == "0.3.1"


def test_upstream_lock_pins_the_published_v030_spec_exactly() -> None:
    lock = json.loads((PROJECT_ROOT / "upstream.lock.json").read_text(encoding="utf-8"))
    for field, expected in EXPECTED_LOCK.items():
        assert lock[field] == expected


def test_default_discovery_has_no_legacy_or_implementation_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    sibling = tmp_path / "gsp-spec"
    legacy = tmp_path / "gsp_gemma_portfolio_slice_fix_04" / "upstream_gsp_exact"
    legacy.mkdir(parents=True)
    (legacy / "HASH_MANIFEST.csv").write_text("legacy", encoding="utf-8")

    monkeypatch.delenv(paths.UPSTREAM_ENV_VAR, raising=False)
    monkeypatch.setattr(paths, "PUBLIC_SPEC_ROOT", sibling)
    if hasattr(paths, "LEGACY_SPEC_ROOT"):
        monkeypatch.setattr(paths, "LEGACY_SPEC_ROOT", legacy)

    assert paths.discover_upstream_root() == sibling.resolve()
    assert not hasattr(paths, "LEGACY_SPEC_ROOT")


def test_agentic_contracts_are_loaded_from_the_locked_registry() -> None:
    contracts_module = _agentic_contracts_module()
    contracts = contracts_module.load_agentic_contracts(UPSTREAM_ROOT)

    assert set(contracts.schemas) == {
        "agentic.action.program",
        "deterministic.agentic.route",
        "agentic.action.proposal",
    }
    assert contracts.manifest_sha256 == EXPECTED_LOCK["hash_manifest_sha256"]
    assert contracts.tag == EXPECTED_LOCK["tag"]

    pipeline = importlib.import_module("gspgemma.agentic.pipeline")
    assert "ACTION_PROPOSAL_SCHEMA" not in vars(pipeline)
    assert pipeline.action_proposal_schema() == contracts.schemas[
        "agentic.action.proposal"
    ]


def test_agentic_contract_loading_rejects_schema_drift(tmp_path: Path) -> None:
    contracts_module = _agentic_contracts_module()
    divergent = tmp_path / "upstream_gsp_exact"
    shutil.copytree(UPSTREAM_ROOT, divergent)
    proposal = (
        divergent
        / "core"
        / "gsp"
        / "schemas"
        / "agentic.action.proposal.schema.json"
    )
    payload = json.loads(proposal.read_text(encoding="utf-8"))
    payload["title"] = "DivergentProposal"
    proposal.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(contracts_module.LockedUpstreamError, match="sha256"):
        contracts_module.load_agentic_contracts(divergent)


def test_agentic_contract_loading_fails_closed_without_locked_upstream(
    tmp_path: Path,
) -> None:
    contracts_module = _agentic_contracts_module()

    with pytest.raises(contracts_module.LockedUpstreamError, match="manifest"):
        contracts_module.load_agentic_contracts(tmp_path / "missing")
