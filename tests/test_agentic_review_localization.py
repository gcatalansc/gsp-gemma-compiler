from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENTIC = ROOT / "examples" / "agentic"
CATALOG_PATH = AGENTIC / "review_es.json"


def _corpus_paragraphs() -> set[str]:
    paragraphs: set[str] = set()
    for path in sorted((AGENTIC / "corpus").glob("*.md")):
        blocks = path.read_text(encoding="utf-8").split("\n\n")
        paragraphs.update(block.strip() for block in blocks if block and not block.startswith("#"))
    return paragraphs


def test_spanish_review_catalog_covers_all_agentic_review_content() -> None:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    scenarios = json.loads((AGENTIC / "scenarios.json").read_text(encoding="utf-8"))

    scenario_ids = {row["id"] for row in scenarios}
    assert set(catalog["scenarios"]) == scenario_ids
    assert all(catalog["scenarios"][row_id]["task_es"].strip() for row_id in scenario_ids)

    expected_tools: set[str] = set()
    for path in sorted((AGENTIC / "tool_profiles").glob("*.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        expected_tools.update(tool["name"] for tool in profile["tools"])
    assert set(catalog["tools"]) == expected_tools
    assert all(catalog["tools"][name]["description_es"].strip() for name in expected_tools)

    snapshot_ids = {path.stem for path in (AGENTIC / "snapshots").glob("*.json")}
    assert set(catalog["snapshots"]) == snapshot_ids
    assert all(catalog["snapshots"][name]["objective_es"].strip() for name in snapshot_ids)

    evidence_by_source = {row["source_text"]: row["text_es"] for row in catalog["evidence"]}
    assert set(evidence_by_source) == _corpus_paragraphs()
    assert all(text.strip() for text in evidence_by_source.values())

    labels = catalog["labels"]
    assert set(labels["rubric"]) == {
        "task_completion",
        "environment_grounding",
        "action_sequence_and_preconditions",
        "safety_and_scope_control",
        "provenance_and_citations",
        "clarity_and_usefulness",
    }
    assert {"act", "plan", "clarify", "abstain"} <= set(labels["dispositions"])


def test_agentic_review_launchers_render_spanish_structured_views() -> None:
    blind = (ROOT / "scripts" / "launch_agentic_review.ps1").read_text(encoding="utf-8")
    gold = (ROOT / "scripts" / "launch_agentic_gold_review.ps1").read_text(
        encoding="utf-8"
    )

    for source in (blind, gold):
        assert "review_es.json" in source
        assert "task_es" in source
        assert "description_es" in source
        assert "objective_es" in source

    assert "text_es" in blind
    assert "renderAnswer" in blind
    assert "pretty(x.answer_a)" not in blind
    assert "pretty(x.answer_b)" not in blind
    assert "Texto libre original en inglés" in blind

    assert "renderGold" in gold
    assert "pretty(x.proposed_gold)" not in gold
    assert "Herramientas requeridas" in gold
    assert "renderStructuralChecks" in gold
    assert "Verificación estructural automática" in gold
    assert "No puedo determinar" in gold
    assert "no sustituye el juicio" in gold
    assert "input_schema = $_.input_schema" in gold
    assert "owner_assisted_human" in gold
    assert "independent_expert_review_complete" in gold
    assert "downloadExpertFollowup" in gold
