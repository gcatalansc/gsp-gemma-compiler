from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.models.mock import answer_with_mock
from gspgemma.paths import PROJECT_ROOT, reports_root, resolve_project_path
from gspgemma.projection.pipeline import build_task_projection
from gspgemma.reports import utc_now, write_report
from gspgemma.retrieval.pipeline import retrieve_evidence

MODES = ["raw", "rag", "compiled"]
METRIC_FIELDS = [
    "input_token_count",
    "citation_validity",
    "unsupported_claim_rate",
    "answer_relevance",
    "context_compression_ratio",
    "contradiction_cluster_count",
]


def token_count(text: str) -> int:
    return max(1, len(text.split()))


def load_dataset(dataset_path: Path | str) -> list[dict[str, Any]]:
    path = resolve_project_path(dataset_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("Benchmark dataset must be a JSON list.")
    return data


def validate_intermediate_bundles(
    evidence_bundle: dict[str, Any],
    compiled: dict[str, dict[str, Any]],
    projection_bundle: dict[str, Any],
) -> None:
    catalog = load_schema_catalog()
    registry = build_schema_registry(catalog)
    schemas = {
        "evidence_bundle": (evidence_bundle, "evidence.bundle"),
        "candidate_bundle": (compiled["candidate_bundle"], "candidate.bundle"),
        "compilation_bundle": (compiled["compilation_bundle"], "compilation.bundle"),
        "validation_report": (compiled["validation_report"], "validation.report"),
        "uncertainty_map": (compiled["uncertainty_map"], "uncertainty.map"),
        "task_projection_bundle": (projection_bundle, "task.projection.bundle"),
    }
    for payload, schema_name in schemas.values():
        validate_instance(payload, catalog.schema(schema_name), registry)


def mode_input_token_count(
    *,
    mode: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> int:
    if mode == "compiled":
        return max(
            1,
            sum(block.get("tokens", 0) for block in projection_bundle.get("injected_blocks", [])),
        )
    evidence_text = "\n".join(item["text"] for item in evidence_bundle.get("evidence_items", []))
    return token_count(evidence_text)


def citation_validity(answer: dict[str, Any], evidence_bundle: dict[str, Any]) -> float:
    valid_ids = {item["evidence_id"] for item in evidence_bundle.get("evidence_items", [])}
    citations = answer.get("citations", [])
    if not citations:
        return 0.0
    return 1.0 if all(citation in valid_ids for citation in citations) else 0.0


def lexical_relevance(query: str, answer_text: str) -> float:
    query_tokens = {token.casefold().strip(".,:;!?") for token in query.split()}
    answer_tokens = {token.casefold().strip(".,:;!?") for token in answer_text.split()}
    query_tokens.discard("")
    if not query_tokens:
        return 0.0
    return round(len(query_tokens & answer_tokens) / len(query_tokens), 6)


def unsupported_claim_rate(answer: dict[str, Any], evidence_bundle: dict[str, Any]) -> float:
    return 0.0 if citation_validity(answer, evidence_bundle) == 1.0 else 1.0


def benchmark_row(
    *,
    question: dict[str, Any],
    mode: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    answer: dict[str, Any],
    raw_token_count: int,
    contradiction_cluster_count: int,
) -> dict[str, Any]:
    input_tokens = mode_input_token_count(
        mode=mode,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    validity = citation_validity(answer, evidence_bundle)
    return {
        "question_id": question["id"],
        "mode": mode,
        "query": question["query"],
        "input_token_count": input_tokens,
        "citation_validity": validity,
        "unsupported_claim_rate": unsupported_claim_rate(answer, evidence_bundle),
        "answer_relevance": lexical_relevance(question["query"], answer["answer"]),
        "context_compression_ratio": round(raw_token_count / input_tokens, 6),
        "contradiction_cluster_count": contradiction_cluster_count,
        "answer": answer["answer"],
        "citations": answer.get("citations", []),
    }


def aggregate_metrics(rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    metrics: dict[str, dict[str, float]] = {}
    for mode in MODES:
        mode_rows = [row for row in rows if row["mode"] == mode]
        metrics[mode] = {
            field: round(
                sum(float(row[field]) for row in mode_rows) / max(1, len(mode_rows)),
                6,
            )
            for field in METRIC_FIELDS
        }
    return metrics


def run_benchmark(
    dataset_path: Path | str,
    *,
    provider: str = "mock",
    corpus_dir: Path | str = PROJECT_ROOT / "examples" / "corpus",
    top_k: int = 5,
) -> dict[str, Any]:
    if provider != "mock":
        raise ValueError("Only provider=mock is implemented.")

    dataset = load_dataset(dataset_path)
    index = build_corpus_index(corpus_dir)
    rows: list[dict[str, Any]] = []

    for question in dataset:
        query = question["query"]
        evidence_bundle = retrieve_evidence(query, index=index, top_k=top_k)
        compiled = compile_evidence(evidence_bundle)
        projection_bundle = build_task_projection(compiled["compilation_bundle"], query=query)
        validate_intermediate_bundles(evidence_bundle, compiled, projection_bundle)
        contradiction_cluster_count = len(
            compiled["compilation_bundle"].get("validation", {}).get(
                "contradiction_clusters", []
            )
        )

        raw_token_count = mode_input_token_count(
            mode="raw",
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        for mode in MODES:
            answer = answer_with_mock(
                mode=mode,
                query=query,
                evidence_bundle=evidence_bundle,
                projection_bundle=projection_bundle if mode == "compiled" else None,
            )
            rows.append(
                benchmark_row(
                    question=question,
                    mode=mode,
                    evidence_bundle=evidence_bundle,
                    projection_bundle=projection_bundle,
                    answer=answer,
                    raw_token_count=raw_token_count,
                    contradiction_cluster_count=contradiction_cluster_count,
                )
            )

    return {
        "status": "pass",
        "generated_at": utc_now(),
        "dataset": str(resolve_project_path(dataset_path)),
        "provider": provider,
        "modes": MODES,
        "checked_count": len(rows),
        "failed_count": 0,
        "failures": [],
        "metrics": aggregate_metrics(rows),
        "rows": rows,
    }


def write_comparison_csv(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "comparison.csv"
    fields = [
        "question_id",
        "mode",
        "input_token_count",
        "citation_validity",
        "unsupported_claim_rate",
        "answer_relevance",
        "context_compression_ratio",
        "contradiction_cluster_count",
    ]
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in result["rows"]:
            writer.writerow({field: row[field] for field in fields})
    return target


def write_benchmark_markdown(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    lines = [
        "# GSP-Gemma Benchmark",
        "",
        f"- Status: {result['status']}",
        f"- Provider: {result['provider']}",
        f"- Checked rows: {result['checked_count']}",
        "",
        (
            "| mode | input tokens | citation validity | unsupported claim rate | "
            "compression | contradictions |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in MODES:
        metrics = result["metrics"][mode]
        lines.append(
            "| "
            f"{mode} | "
            f"{metrics['input_token_count']} | "
            f"{metrics['citation_validity']} | "
            f"{metrics['unsupported_claim_rate']} | "
            f"{metrics['context_compression_ratio']} | "
            f"{metrics['contradiction_cluster_count']} |"
        )
    target = target_root / "benchmark.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_benchmark_reports(result: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    write_report("metrics.json", result, target_root)
    write_comparison_csv(result, target_root)
    write_benchmark_markdown(result, target_root)
