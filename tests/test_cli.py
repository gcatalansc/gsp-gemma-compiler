from __future__ import annotations

from typer.testing import CliRunner

from gspgemma.cli import app

runner = CliRunner()


def test_cli_help_responds() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "GSP-Gemma compiler slice CLI" in result.output


def test_global_reports_dir_option_writes_reports_to_target(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(tmp_path / "env-reports"))
    reports_dir = tmp_path / "cli-reports"

    result = runner.invoke(
        app,
        [
            "--reports-dir",
            str(reports_dir),
            "validate-contracts",
        ],
    )

    assert result.exit_code == 0
    assert (reports_dir / "contracts_validation.json").exists()
    assert not (tmp_path / "env-reports" / "contracts_validation.json").exists()
