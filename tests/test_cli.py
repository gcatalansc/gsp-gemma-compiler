from __future__ import annotations

from typer.testing import CliRunner

from gspgemma.cli import app

runner = CliRunner()


def test_cli_help_responds() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "GSP-Gemma compiler slice CLI" in result.output
