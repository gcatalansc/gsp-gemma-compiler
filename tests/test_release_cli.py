from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.paths import PROJECT_ROOT, UPSTREAM_ROOT
from gspgemma.upstream import bootstrap_upstream

runner = CliRunner()


def test_release_commands_are_exposed() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    for command in ("doctor", "init", "demo", "upstream-bootstrap"):
        assert command in result.stdout


def test_upstream_bootstrap_refuses_to_vendor_canonical_package() -> None:
    with pytest.raises(ValueError, match="must remain external"):
        bootstrap_upstream("missing.zip", PROJECT_ROOT / "external" / "upstream_gsp_exact")


def test_init_creates_a_self_contained_demo_workspace(tmp_path: Path) -> None:
    target = tmp_path / "demo"

    result = runner.invoke(app, ["init", str(target)])

    assert result.exit_code == 0, result.stdout
    assert (target / "gspgemma.yaml").is_file()
    assert (target / "corpus" / "release_decision.md").is_file()
    assert not (target / "corpus" / "sample.md").exists()
    assert (target / "qa_gold.json").is_file()
    assert (target / "README.md").is_file()
    config = yaml.safe_load((target / "gspgemma.yaml").read_text(encoding="utf-8"))
    assert "current policy" in config["demo_query"].casefold()
    assert "rollback" in config["demo_query"].casefold()
    assert "exactly three bullets" in config["demo_query"].casefold()
    dataset = json.loads((target / "qa_gold.json").read_text(encoding="utf-8"))
    assert dataset[0]["relevant_sources"] == ["release_decision.md"]

    repeated = runner.invoke(app, ["init", str(target)])
    assert repeated.exit_code == 2
    assert "already exists" in repeated.stdout


def test_doctor_writes_machine_readable_report(tmp_path: Path) -> None:
    reports = tmp_path / "reports"

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports),
            "doctor",
            "--upstream-root",
            str(UPSTREAM_ROOT),
            "--provider",
            "mock",
        ],
    )

    assert result.exit_code == 0, result.stdout
    report = json.loads((reports / "doctor_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "pass"
    assert report["checks"]["python"]["status"] == "pass"
    assert report["checks"]["sqlite_fts5"]["status"] == "pass"
    assert report["checks"]["upstream"]["status"] == "pass"
    assert report["checks"]["ollama"]["status"] == "not_required"


def test_demo_runs_contract_gates_and_compiled_mock_pipeline(tmp_path: Path) -> None:
    workspace = tmp_path / "demo"
    reports = tmp_path / "reports"
    init_result = runner.invoke(app, ["init", str(workspace)])
    assert init_result.exit_code == 0, init_result.stdout

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports),
            "demo",
            "--workspace",
            str(workspace),
            "--provider",
            "mock",
            "--upstream-root",
            str(UPSTREAM_ROOT),
        ],
    )

    assert result.exit_code == 0, result.stdout
    report = json.loads((reports / "demo_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "pass"
    assert report["gates"]["contracts_validation"]["status"] == "pass"
    assert report["gates"]["fixture_replay"]["status"] == "pass"
    assert report["run"]["artifacts"]["compilation_bundle"]["frames"]
    assert report["run"]["answer"]["answer"]
    prompt = report["run"]["prompt"].casefold()
    assert "explicit publication approval" in prompt
    assert "last validated build must be restored" in prompt
    assert "supersedes that legacy note" in prompt
