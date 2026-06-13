from __future__ import annotations

from copy import deepcopy

import pytest
import yaml

from gspgemma.contracts.guards import (
    NonDegradationError,
    assert_compilation_frames_have_provenance,
    assert_conflicts_are_surfaced,
    assert_no_local_schema_shadows,
)
from gspgemma.contracts.hashes import verify_upstream_hashes
from gspgemma.paths import FIXTURE_ROOT, PROJECT_ROOT, UPSTREAM_ROOT


def compilation_bundle_valid_min() -> dict[str, object]:
    fixture = yaml.safe_load(
        (FIXTURE_ROOT / "compilation_bundle__valid_min.yaml").read_text(encoding="utf-8")
    )
    return fixture["payload"]


def test_no_local_public_schema_shadows_upstream() -> None:
    assert_no_local_schema_shadows()


def test_upstream_is_external_to_implementation_repo() -> None:
    assert not (PROJECT_ROOT / "upstream_gsp_exact").exists()
    assert UPSTREAM_ROOT != PROJECT_ROOT / "upstream_gsp_exact"
    assert (UPSTREAM_ROOT / "HASH_MANIFEST.csv").exists()


def test_upstream_hash_manifest_matches_files() -> None:
    report = verify_upstream_hashes(write=False)

    assert report["status"] == "pass"
    assert report["failed_count"] == 0


def test_compilation_guard_fails_for_frame_without_provenance() -> None:
    bundle = deepcopy(compilation_bundle_valid_min())
    bundle["frames"][0]["provenance"]["support"] = []

    with pytest.raises(NonDegradationError, match="provenance.support"):
        assert_compilation_frames_have_provenance(bundle)


def test_compilation_guard_fails_when_conflict_is_not_surfaced() -> None:
    bundle = deepcopy(compilation_bundle_valid_min())
    bundle["frames"][0]["epistemic"]["status"] = "conflicted"
    bundle["frames"][0]["validation_state"]["contradiction_status"] = "local_conflict"
    bundle["validation"]["contradiction_clusters"] = []

    with pytest.raises(NonDegradationError, match="contradiction_clusters"):
        assert_conflicts_are_surfaced(bundle)
