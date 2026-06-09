from __future__ import annotations

import json

from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.paths import PROJECT_ROOT


def test_eval_corpus_v2_is_not_a_toy_fixture() -> None:
    corpus_dir = PROJECT_ROOT / "examples" / "eval_corpus_v2"
    dataset_path = PROJECT_ROOT / "examples" / "qa_gold_v2.json"

    index = build_corpus_index(corpus_dir)
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    assert len(index["documents"]) >= 16
    assert len(index["chunks"]) >= 80
    assert len(dataset) >= 24

    categories = {item["category"] for item in dataset}
    assert {
        "direct",
        "multi_hop",
        "contradiction",
        "insufficient_evidence",
        "negative_constraint",
        "version_conflict",
    } <= categories

    assert all(item.get("difficulty") in {"easy", "medium", "hard"} for item in dataset)
    assert any(len(item.get("relevant_sources", [])) >= 2 for item in dataset)
    assert any(item["category"] == "insufficient_evidence" for item in dataset)


def test_eval_corpus_v2_questions_are_not_only_exact_requirement_lookup() -> None:
    dataset = json.loads(
        (PROJECT_ROOT / "examples" / "qa_gold_v2.json").read_text(encoding="utf-8")
    )

    paraphrased = [
        item
        for item in dataset
        if item["category"] in {"multi_hop", "version_conflict", "insufficient_evidence"}
    ]
    assert len(paraphrased) >= 10
    assert any("current" in item["query"].casefold() for item in paraphrased)
    assert any("cannot" in item["query"].casefold() for item in dataset)


def test_eval_corpus_v2_spanish_variant_is_complete() -> None:
    corpus_dir = PROJECT_ROOT / "examples" / "eval_corpus_v2_es"
    dataset_path = PROJECT_ROOT / "examples" / "qa_gold_v2_es.json"

    index = build_corpus_index(corpus_dir)
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    assert len(index["documents"]) >= 16
    assert len(index["chunks"]) >= 80
    assert len(dataset) >= 24
    assert any("¿" in item["query"] for item in dataset)
    assert any("no puede" in item["query"].casefold() for item in dataset)

    categories = {item["category"] for item in dataset}
    assert {
        "direct",
        "multi_hop",
        "contradiction",
        "insufficient_evidence",
        "negative_constraint",
        "version_conflict",
        "security",
        "observability",
    } <= categories

    source_names = {path.name for path in corpus_dir.glob("*.md")}
    assert all(
        source in source_names
        for item in dataset
        for source in item.get("relevant_sources", [])
    )
