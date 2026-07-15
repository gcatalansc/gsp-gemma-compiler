from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any

from gspgemma.projection.pipeline import route_auto_decision

METRICS = [
    "quality_score",
    "quality_content",
    "expected_claim_support_rate",
    "claim_support_rate",
    "unsupported_claim_rate",
    "prompt_token_count",
    "output_token_count",
    "total_model_token_count",
    "pipeline_latency_ms",
    "quality_per_1k_total_model_tokens",
]


def aggregate(rows: list[dict[str, Any]]) -> dict[str, float]:
    return {
        key: round(mean(float(row.get(key) or 0.0) for row in rows), 6)
        for key in METRICS
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the public RAG/compiled router.")
    parser.add_argument("--reports", required=True, type=Path)
    args = parser.parse_args()
    root = args.reports.resolve()
    payload = json.loads((root / "metrics.json").read_text(encoding="utf-8"))
    pairs: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in payload["rows"]:
        if row.get("mode") in {"rag", "compiled"}:
            pairs[str(row["question_id"])][str(row["mode"])] = row

    routed_rows = []
    decisions = []
    for question_id, pair in sorted(pairs.items()):
        if set(pair) != {"rag", "compiled"}:
            continue
        compiled = pair["compiled"]
        snapshot = compiled.get("bundle_snapshot", {})
        route = route_auto_decision(
            query=str(compiled["query"]),
            category=str(compiled.get("category", "")),
            evidence_bundle=snapshot.get("evidence_bundle", {}),
            contradiction_cluster_count=int(compiled.get("contradiction_cluster_count") or 0),
            projection_bundle=snapshot.get("task_projection_bundle", {}),
        )
        selected_mode = str(route["selected_mode"])
        selected = pair[selected_mode]
        routed_rows.append(selected)
        decisions.append(
            {
                "question_id": question_id,
                "selected_mode": selected_mode,
                "reason": route["route_reason"],
                "rag_quality": pair["rag"]["quality_score"],
                "compiled_quality": pair["compiled"]["quality_score"],
                "selected_quality": selected["quality_score"],
            }
        )

    result = {
        "status": "pass",
        "source": str(root / "metrics.json"),
        "question_count": len(routed_rows),
        "route_counts": {
            mode: sum(item["selected_mode"] == mode for item in decisions)
            for mode in ["rag", "compiled"]
        },
        "metrics": {
            "rag": aggregate([pair["rag"] for pair in pairs.values()]),
            "compiled": aggregate([pair["compiled"] for pair in pairs.values()]),
            "router_auto": aggregate(routed_rows),
        },
        "decisions": decisions,
    }
    (root / "router_release_evaluation.json").write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Router Auto Release Evaluation",
        "",
        (
            "The router uses only the query, retrieved evidence, compiled projection, "
            "and deterministic sufficiency gate. It does not use expected claims or "
            "benchmark scores."
        ),
        "",
        "| mode | quality | content | claim support | unsupported | total tokens | pipeline ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in ["rag", "compiled", "router_auto"]:
        item = result["metrics"][mode]
        lines.append(
            f"| {mode} | {item['quality_score']:.3f} | {item['quality_content']:.3f} | "
            f"{item['claim_support_rate']:.3f} | {item['unsupported_claim_rate']:.3f} | "
            f"{item['total_model_token_count']:.1f} | {item['pipeline_latency_ms']:.1f} |"
        )
    lines.extend(
        [
            "",
            f"- RAG routes: `{result['route_counts']['rag']}`",
            f"- compiled routes: `{result['route_counts']['compiled']}`",
            "",
            "## Decisions",
            "",
            "| question | selected | reason | RAG quality | compiled quality |",
            "| --- | --- | --- | ---: | ---: |",
        ]
    )
    for item in decisions:
        lines.append(
            f"| {item['question_id']} | {item['selected_mode']} | "
            f"{item['reason']['reason']} | {item['rag_quality']:.3f} | "
            f"{item['compiled_quality']:.3f} |"
        )
    (root / "REPORT_ROUTER_RELEASE_EVALUATION.md").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result["metrics"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
