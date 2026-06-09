from __future__ import annotations

import yaml

from gspgemma.paths import PROJECT_ROOT


def test_github_actions_ci_runs_contracts_mock_benchmark_and_quality_gates() -> None:
    workflow_path = PROJECT_ROOT / ".github" / "workflows" / "ci.yml"
    workflow_text = workflow_path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)

    assert workflow["name"] == "CI"
    triggers = workflow.get("on", workflow.get(True))
    assert "pull_request" in triggers
    assert "push" in triggers
    assert "ollama" not in workflow_text.lower()
    assert "OPENAI_API_KEY" not in workflow_text

    required_commands = [
        "uv run python -m gspgemma verify-upstream-hashes",
        "uv run python -m gspgemma validate-contracts",
        "uv run python -m gspgemma fixture-replay",
        "uv run python -m gspgemma ingest examples/portfolio_corpus --store sqlite",
        (
            "uv run python -m gspgemma benchmark --dataset "
            "examples/portfolio_qa_gold.json --corpus-dir examples/portfolio_corpus "
            "--store sqlite --provider mock"
        ),
        "uv run pytest -q",
        "uv run ruff check .",
    ]
    for command in required_commands:
        assert command in workflow_text
