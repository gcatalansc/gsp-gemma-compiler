from __future__ import annotations

import shlex

from typer.testing import CliRunner

from gspgemma.cli import app
from gspgemma.paths import PROJECT_ROOT, UPSTREAM_ROOT

runner = CliRunner()


def test_implementation_repo_does_not_contain_spec_package() -> None:
    forbidden_names = {
        "docs",
        "harnesses",
        "mcp",
        "prompts",
        "skills",
        "upstream_gsp_exact",
        "AGENTS.md",
        "CODEX_HANDOFF.md",
        "FILELIST.txt",
        "MANIFEST.md",
    }

    present = {path.name for path in PROJECT_ROOT.iterdir()}
    assert forbidden_names.isdisjoint(present)


def test_external_upstream_package_is_available() -> None:
    assert UPSTREAM_ROOT.name == "upstream_gsp_exact"
    assert UPSTREAM_ROOT.parent != PROJECT_ROOT
    assert (UPSTREAM_ROOT / "HASH_MANIFEST.csv").exists()
    assert (UPSTREAM_ROOT / "core" / "gsp" / "schemas").exists()


def test_readme_documents_implementation_layout() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "Executable implementation repo" in readme
    assert "GSPGEMMA_UPSTREAM_ROOT" in readme
    assert "upstream_gsp_exact/core/gsp/schemas" in readme
    assert "uv run pytest -q" in readme
    assert "uv run ruff check ." in readme


def test_readme_cli_commands_execute_with_temp_reports(tmp_path, monkeypatch) -> None:
    reports_dir = tmp_path / "reports"
    monkeypatch.setenv("GSPGEMMA_REPORTS_DIR", str(reports_dir))
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    prefix = "uv run python -m gspgemma "
    commands = [
        shlex.split(line.removeprefix(prefix))
        for line in readme.splitlines()
        if line.startswith(prefix)
    ]

    assert commands
    for command in commands:
        if command and command[0] == "ui":
            command = ["ui", "--reports", str(reports_dir), "--build-only"]
        result = runner.invoke(app, command)
        assert result.exit_code == 0, f"{command}: {result.output}"

    assert (reports_dir / "metrics.json").exists()
    assert (reports_dir / "benchmark.md").exists()
    assert (reports_dir / "ui" / "index.html").exists()

