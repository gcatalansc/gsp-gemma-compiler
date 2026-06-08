from __future__ import annotations

from typer.testing import CliRunner

from gspgemma.cli import app

runner = CliRunner()


def test_cli_help_responds() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "GSP-Gemma compiler slice CLI" in result.output


def test_phase_stubs_return_exit_code_2() -> None:
    commands = [
        ["ingest", "examples/corpus"],
        ["retrieve", "--query", "What requirements are mandatory?"],
        ["compile", "--query", "What requirements are mandatory?"],
        ["project", "--query", "What requirements are mandatory?"],
        ["answer", "--mode", "compiled", "--query", "What requirements are mandatory?"],
        ["benchmark", "--dataset", "examples/qa_gold.json"],
    ]
    for command in commands:
        result = runner.invoke(app, command)
        assert result.exit_code == 2
        assert "Phase 0/1" in result.output or "blocked" in result.output
