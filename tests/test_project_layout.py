from __future__ import annotations

import os
from pathlib import Path

from gspgemma.paths import PROJECT_ROOT, UPSTREAM_ENV_VAR, UPSTREAM_ROOT


def test_implementation_repo_has_operational_copies_but_not_upstream_package() -> None:
    required_operational_copies = {
        "docs",
        "harnesses",
        "mcp",
        "prompts",
        "skills",
        "AGENTS.md",
        "CODEX_HANDOFF.md",
        "README.md",
        "STATUS.md",
    }
    present = {path.name for path in PROJECT_ROOT.iterdir()}

    assert required_operational_copies <= present
    assert "upstream_gsp_exact" not in present


def test_external_upstream_package_is_available() -> None:
    assert UPSTREAM_ROOT.parent != PROJECT_ROOT
    assert (UPSTREAM_ROOT / "HASH_MANIFEST.csv").exists()
    assert (UPSTREAM_ROOT / "core" / "gsp" / "schemas").exists()
    public_spec = PROJECT_ROOT.parent / "gsp-spec"
    override = os.environ.get(UPSTREAM_ENV_VAR)
    if override:
        assert UPSTREAM_ROOT == Path(override).expanduser().resolve()
    elif public_spec.exists():
        assert UPSTREAM_ROOT == public_spec.resolve()


def test_readme_documents_implementation_layout() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "GSP-Gemma Compiler" in readme
    assert "gsp-spec" in readme
    assert "GSPGEMMA_UPSTREAM_ROOT" in readme
    assert "upstream_gsp_exact/core/gsp/schemas" in readme
    assert "uv run pytest -q" in readme
    assert "uv run ruff check ." in readme


def test_readme_keeps_layout_validation_commands() -> None:
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    assert "uv run python -m gspgemma verify-upstream-hashes" in readme
    assert "uv run python -m gspgemma validate-contracts" in readme
    assert "uv run python -m gspgemma fixture-replay" in readme
