from __future__ import annotations

import tarfile
import zipfile
from pathlib import Path

import pytest

from gspgemma.distribution import DistributionAuditError, audit_distribution

CURRENT_SDIST_DOCUMENTS = {
    "README.md",
    "STATUS.md",
    "docs/00_GSP_NON_DEGRADATION_CONTRACT.md",
    "docs/10_OPERATIONAL_PRECEDENCE.md",
    "docs/CURRENT_RESULTS.md",
    "docs/GOVERNANCE_AND_AUTHORITY.md",
    "docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md",
    "docs/METRICS_REFERENCE.md",
    "docs/README.md",
    "docs/RELEASE_NOTES_V0_2.md",
    "docs/RELEASE_NOTES_V0_3.md",
    "docs/RELEASE_NOTES_V0_3_1.md",
    "docs/REPRODUCIBILITY.md",
    "docs/USER_GUIDE_ES.md",
}


def write_valid_wheel(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("gspgemma/__init__.py", "")
        archive.writestr("gspgemma/api.py", "")
        archive.writestr("gspgemma/resources/obligations/default.yaml", "version: 1")
        archive.writestr("gspgemma/resources/demo/corpus/release_decision.md", "# Release")
        archive.writestr("gspgemma/resources/demo/qa_gold.json", "[]")
        archive.writestr("gspgemma/resources/upstream.lock.json", "{}")
        archive.writestr("gsp_gemma_compiler-0.2.0.dist-info/METADATA", "License: MIT")


def write_sdist(path: Path, root: Path, names: set[str]) -> None:
    with tarfile.open(path, "w:gz") as archive:
        for name in sorted(names):
            source = root / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text("release", encoding="utf-8")
            archive.add(source, arcname=f"gsp_gemma_compiler-0.2.0/{name}")


def test_distribution_audit_accepts_required_wheel_and_clean_sdist(tmp_path: Path) -> None:
    wheel = tmp_path / "gsp_gemma_compiler-0.2.0-py3-none-any.whl"
    write_valid_wheel(wheel)

    sdist = tmp_path / "gsp_gemma_compiler-0.2.0.tar.gz"
    write_sdist(sdist, tmp_path / "sdist", CURRENT_SDIST_DOCUMENTS)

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


def test_distribution_audit_rejects_historical_documentation(tmp_path: Path) -> None:
    wheel = tmp_path / "package.whl"
    write_valid_wheel(wheel)

    sdist = tmp_path / "package.tar.gz"
    write_sdist(
        sdist,
        tmp_path / "sdist",
        CURRENT_SDIST_DOCUMENTS | {"docs/archive/OLD_PLAN.md"},
    )

    with pytest.raises(DistributionAuditError):
        audit_distribution(wheel, sdist)


def test_distribution_audit_rejects_missing_current_documentation(tmp_path: Path) -> None:
    wheel = tmp_path / "package.whl"
    write_valid_wheel(wheel)

    sdist = tmp_path / "package.tar.gz"
    write_sdist(sdist, tmp_path / "sdist", {"README.md"})

    with pytest.raises(DistributionAuditError):
        audit_distribution(wheel, sdist)
