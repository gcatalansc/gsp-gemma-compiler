from __future__ import annotations

from gspgemma.paths import PROJECT_ROOT


def test_readme_demo_commands_match_current_cli() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "--model gemma" not in readme
    required_commands = [
        "uv run python -m gspgemma verify-upstream-hashes",
        "uv run python -m gspgemma validate-contracts --schema-root",
        "uv run python -m gspgemma fixture-replay --fixtures",
        "uv run python -m gspgemma ingest examples/corpus",
        'uv run python -m gspgemma retrieve --query "What must pass before benchmark execution?"',
        'uv run python -m gspgemma compile --query "What must pass before benchmark execution?"',
        'uv run python -m gspgemma project --query "What must pass before benchmark execution?"',
        "uv run python -m gspgemma answer --mode compiled --provider mock",
        "uv run python -m gspgemma benchmark --dataset examples/qa_gold.json --provider mock",
        "uv run pytest -q",
        "uv run ruff check .",
    ]
    for command in required_commands:
        assert command in readme


def test_readme_preserves_scope_boundaries() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "upstream_gsp_exact/core/gsp/" in readme
    assert "The slice does not copy or reduce public schemas." in readme
    assert "MCP server implementation" in readme
