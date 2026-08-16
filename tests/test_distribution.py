from __future__ import annotations

import tarfile
import zipfile
from pathlib import Path

import pytest

from gspgemma.distribution import DistributionAuditError, audit_distribution


def test_distribution_audit_accepts_required_wheel_and_clean_sdist(tmp_path: Path) -> None:
    wheel = tmp_path / "gsp_gemma_compiler-0.2.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("gspgemma/__init__.py", "")
        archive.writestr("gspgemma/api.py", "")
        archive.writestr("gspgemma/resources/obligations/default.yaml", "version: 1")
        archive.writestr("gspgemma/resources/demo/corpus/release_decision.md", "# Release")
        archive.writestr("gspgemma/resources/demo/qa_gold.json", "[]")
        archive.writestr("gspgemma/resources/upstream.lock.json", "{}")
        archive.writestr("gsp_gemma_compiler-0.2.0.dist-info/METADATA", "License: MIT")

    sdist = tmp_path / "gsp_gemma_compiler-0.2.0.tar.gz"
    source = tmp_path / "README.md"
    source.write_text("release", encoding="utf-8")
    with tarfile.open(sdist, "w:gz") as archive:
        archive.add(source, arcname="gsp_gemma_compiler-0.2.0/README.md")

    report = audit_distribution(wheel, sdist)

    assert report["status"] == "pass"


def test_distribution_audit_rejects_private_or_temporary_files(tmp_path: Path) -> None:
    wheel = tmp_path / "package.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("gspgemma/__init__.py", "")

    sdist = tmp_path / "package.tar.gz"
    private = tmp_path / "human_eval_answer_key.json"
    private.write_text("{}", encoding="utf-8")
    with tarfile.open(sdist, "w:gz") as archive:
        archive.add(private, arcname="package/.pytest-tmp/private/human_eval_answer_key.json")

    with pytest.raises(DistributionAuditError):
        audit_distribution(wheel, sdist)
