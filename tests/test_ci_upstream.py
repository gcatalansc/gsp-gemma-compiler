from __future__ import annotations

import hashlib
import json

from gspgemma.paths import PROJECT_ROOT, UPSTREAM_ROOT


def test_ci_bootstrap_lock_matches_canonical_manifest() -> None:
    lock = json.loads((PROJECT_ROOT / "upstream.lock.json").read_text(encoding="utf-8"))
    assert lock["lock_version"] == 2
    assert lock["repository_url"] == "https://github.com/gcatalansc/gsp-spec"
    assert lock["tag"] == "gsp-exact-2026.04.12"
    assert len(lock["commit_sha"]) == 40
    assert len(lock["archive_sha256"]) == 64
    assert lock["archive_url"].startswith(
        "https://github.com/gcatalansc/gsp-spec/releases/download/"
    )
    manifest = UPSTREAM_ROOT / "HASH_MANIFEST.csv"
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == lock[
        "hash_manifest_sha256"
    ]


def test_ci_provisions_external_upstream_before_contract_gates() -> None:
    lock = json.loads((PROJECT_ROOT / "upstream.lock.json").read_text(encoding="utf-8"))
    workflow = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8"
    )
    bootstrap_index = workflow.index("Provision immutable canonical upstream package")
    hash_index = workflow.index("Verify canonical upstream hashes")
    assert bootstrap_index < hash_index
    assert lock["archive_url"] in workflow
    assert "Configure repository variable" not in workflow
    assert "scripts/bootstrap_upstream.py" in workflow
