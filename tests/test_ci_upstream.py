from __future__ import annotations

import hashlib
import json

from gspgemma.paths import PROJECT_ROOT, UPSTREAM_ROOT


def test_ci_bootstrap_lock_matches_canonical_manifest() -> None:
    lock = json.loads((PROJECT_ROOT / "upstream.lock.json").read_text(encoding="utf-8"))
    manifest = UPSTREAM_ROOT / "HASH_MANIFEST.csv"
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == lock[
        "hash_manifest_sha256"
    ]


def test_ci_provisions_external_upstream_before_contract_gates() -> None:
    workflow = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8"
    )
    bootstrap_index = workflow.index("Provision immutable canonical upstream package")
    hash_index = workflow.index("Verify canonical upstream hashes")
    assert bootstrap_index < hash_index
    assert "GSPGEMMA_UPSTREAM_ARCHIVE_URL" in workflow
    assert "scripts/bootstrap_upstream.py" in workflow
