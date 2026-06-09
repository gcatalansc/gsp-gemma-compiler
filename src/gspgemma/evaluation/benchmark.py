from __future__ import annotations

import csv
import json
import os
import time
from pathlib import Path
from typing import Any

from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.ingest.pipeline import build_corpus_index
from gspgemma.models.mock import answer_with_mock
from gspgemma.models.ollama import DEFAULT_OLLAMA_BASE_URL, DEFAULT_OLLAMA_MODEL, OllamaProvider
from gspgemma.paths import PROJECT_ROOT, reports_root, resolve_project_path
from gspgemma.projection.pipeline import build_task_projection
from gspgemma.reports import utc_now, write_report
from gspgemma.retrieval.pipeline import retrieve_evidence
from gspgemma.retrieval.sqlite_store import build_sqlite_store, retrieve_evidence_sqlite

MODES = ["raw", "rag", "compiled"]
METRIC_FIELDS = [
    "input_token_count",
    "citation_id_validity",
    "citation_validity",
    "claim_support_rate",
    "unsupported_claim_rate",
    "answer_relevance",
    "context_compression_ratio",
    "contradiction_cluster_count",
    "latency_ms",
    "valid_json_rate",
    "abstention_rate",
    "supported_claims_per_100_input_tokens",
    "answer_quality_per_input_token",
    "noise_filtering_gain",
    "prompt_workload_score",
    "direct_answer_rate",
    "small_model_efficiency_score",
    "semantic_support_similarity",
]
STOPWORDS = {
    "a",
    "al",
    "and",
    "antes",
    "by",
    "con",
    "de",
    "del",
    "el",
    "en",
    "for",
    "is",
    "la",
    "las",
    "lo",
    "los",
    "of",
    "or",
    "para",
    "por",
    "que",
    "the",
    "to",
    "un",
    "una",
    "y",
}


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


def citation_id_validity(answer: dict[str, Any], evidence_bundle: dict[str, Any]) -> float:
    valid_ids = {item["evidence_id"] for item in evidence_bundle.get("evidence_items", [])}
    citations = answer.get("citations", [])
    if not citations:
        return 0.0
    return 1.0 if all(citation in valid_ids for citation in citations) else 0.0


def citation_validity(answer: dict[str, Any], evidence_bundle: dict[str, Any]) -> float:
    return citation_id_validity(answer, evidence_bundle)


def lexical_relevance(query: str, answer_text: str) -> float:
    query_tokens = {token.casefold().strip(".,:;!?") for token in query.split()}
    answer_tokens = {token.casefold().strip(".,:;!?") for token in answer_text.split()}
    query_tokens.discard("")
    if not query_tokens:
        return 0.0
    return round(len(query_tokens & answer_tokens) / len(query_tokens), 6)


def claim_tokens(text: str) -> set[str]:
    tokens = {
        token
        for token in re_split_words(text)
        if len(token) > 2 and token not in STOPWORDS
    }
    return tokens


def re_split_words(text: str) -> list[str]:
    import re

    return re.findall(r"[^\W_]+", text.casefold())


def answer_claims(answer_text: str) -> list[str]:
    import re

    claims = []
    for part in re.split(r"(?<=[.!?])\s+", answer_text):
        normalized = part.strip()
        if not normalized:
            continue
        if normalized.casefold().startswith("citations:"):
            continue
        claims.append(normalized)
    return claims or ([answer_text.strip()] if answer_text.strip() else [])


def citation_support_texts(
    *,
    mode: str,
    citations: list[str],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> list[str]:
    if mode == "compiled":
        cards = projection_bundle.get("profile", {}).get("claim_cards", [])
        support_texts = []
        for card in cards:
            if card.get("evidence_id") in citations:
                support_texts.append(f"{card.get('claim_text', '')} {card.get('quote', '')}")
            secondary = card.get("secondary_quote") or {}
            if secondary.get("evidence_id") in citations:
                support_texts.append(str(secondary.get("quote", "")))
        return support_texts
    evidence_by_id = {
        item["evidence_id"]: item["text"] for item in evidence_bundle.get("evidence_items", [])
    }
    return [evidence_by_id[citation] for citation in citations if citation in evidence_by_id]


def claim_supported_by_text(claim: str, support_texts: list[str]) -> bool:
    claim_terms = claim_tokens(claim)
    if not claim_terms:
        return True
    digit_terms = {term for term in claim_terms if any(character.isdigit() for character in term)}
    for support_text in support_texts:
        support_terms = claim_tokens(support_text)
        if digit_terms and not digit_terms <= support_terms:
            continue
        overlap = claim_terms & support_terms
        if len(overlap) >= min(2, len(claim_terms)) and (
            len(overlap) / max(1, len(claim_terms))
        ) >= 0.6:
            return True
    return False


def is_abstention(answer_text: str) -> bool:
    normalized = answer_text.casefold()
    return any(
        marker in normalized
        for marker in [
            "insufficient",
            "evidencia insuficiente",
            "no hay evidencia",
            "no validated evidence",
        ]
    )


def claim_support_rate(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    answer_text = str(answer.get("answer", ""))
    if is_abstention(answer_text):
        return 1.0
    citations = [str(citation) for citation in answer.get("citations", [])]
    if not citations or citation_id_validity(answer, evidence_bundle) == 0.0:
        return 0.0
    supports = citation_support_texts(
        mode=mode,
        citations=citations,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    claims = answer_claims(answer_text)
    if not claims:
        return 0.0
    supported = sum(1 for claim in claims if claim_supported_by_text(claim, supports))
    return round(supported / len(claims), 6)


def supported_claim_count(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    answer_text = str(answer.get("answer", ""))
    if is_abstention(answer_text):
        return 0.0
    claims = answer_claims(answer_text)
    return round(
        claim_support_rate(
            mode=mode,
            answer=answer,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        )
        * len(claims),
        6,
    )


def unsupported_claim_rate(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    return round(
        1.0
        - claim_support_rate(
            mode=mode,
            answer=answer,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        ),
        6,
    )


def direct_answer_rate(answer_text: str) -> float:
    normalized = answer_text.strip().casefold()
    if not normalized:
        return 0.0
    indirect_markers = [
        "here is",
        "sure",
        "i can",
        "i cannot",
        "as an ai",
        "aquí",
        "claro",
    ]
    if any(normalized.startswith(marker) for marker in indirect_markers):
        return 0.0
    return 1.0 if len(answer_claims(answer_text)) <= 3 else 0.0


def prompt_workload_score(
    *,
    mode: str,
    input_tokens: int,
    contradiction_cluster_count: int,
    projection_bundle: dict[str, Any],
) -> float:
    structure_penalty = {"raw": 0.55, "rag": 0.3, "compiled": 0.05}[mode]
    missing_structure_penalty = (
        0.0
        if mode == "compiled" and projection_bundle.get("profile", {}).get("claim_cards")
        else 0.2
    )
    contradiction_penalty = min(0.3, contradiction_cluster_count * 0.1)
    return round(
        (input_tokens / 100.0)
        + structure_penalty
        + missing_structure_penalty
        + contradiction_penalty,
        6,
    )


def small_model_efficiency_score(
    *,
    support_rate: float,
    compression: float,
    valid_json: float,
    direct_answer: float,
    workload: float,
) -> float:
    workload_component = max(0.0, 1.0 - min(workload, 2.0) / 2.0)
    compression_component = min(compression, 5.0) / 5.0
    return round(
        support_rate * 0.45
        + compression_component * 0.25
        + valid_json * 0.15
        + direct_answer * 0.1
        + workload_component * 0.05,
        6,
    )


def semantic_support_similarity(
    *,
    mode: str,
    answer: dict[str, Any],
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> float:
    if os.environ.get("GSPGEMMA_ENABLE_SEMANTIC_METRIC") != "1":
        return 0.0
    citations = [str(citation) for citation in answer.get("citations", [])]
    supports = citation_support_texts(
        mode=mode,
        citations=citations,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    answer_terms = claim_tokens(str(answer.get("answer", "")))
    support_terms = claim_tokens(" ".join(supports))
    if not answer_terms or not support_terms:
        return 0.0
    return round(len(answer_terms & support_terms) / len(answer_terms | support_terms), 6)


def evidence_context(evidence_bundle: dict[str, Any], *, include_ids: bool) -> str:
    lines = []
    for item in evidence_bundle.get("evidence_items", []):
        prefix = f"[{item['evidence_id']}] " if include_ids else ""
        lines.append(f"{prefix}{item['text']}")
    return "\n".join(lines)


def projection_context(projection_bundle: dict[str, Any]) -> str:
    return json.dumps(
        {
            "objective": projection_bundle.get("objective"),
            "claim_cards": projection_bundle.get("profile", {}).get("claim_cards", []),
            "injected_blocks": projection_bundle.get("injected_blocks", []),
            "mandatory_citations": projection_bundle.get("mandatory_citations", []),
            "uncertainty_notes": projection_bundle.get("uncertainty_notes", []),
            "output_contract": projection_bundle.get("output_contract", {}),
        },
        indent=2,
        sort_keys=True,
    )


def build_prompt(
    *,
    mode: str,
    query: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> str:
    if mode == "compiled":
        context = projection_context(projection_bundle)
        instruction = (
            "Use only claim_cards from the compiled task projection. "
            "Every factual sentence must be supported by a cited evidence_id from "
            "mandatory_citations. If no claim_card supports the answer, abstain."
        )
    elif mode == "rag":
        context = evidence_context(evidence_bundle, include_ids=True)
        instruction = "Use only cited evidence IDs from the retrieved context."
    else:
        context = evidence_context(evidence_bundle, include_ids=False)
        instruction = "Use the raw context. Do not invent citations."

    return (
        f"{instruction}\n"
        "Return strict JSON ONLY with exactly these keys: answer, citations, "
        "unsupported_claims.\n"
        "citations must be an array of evidence_id strings and may be empty.\n\n"
        f"Question:\n{query}\n\nContext:\n{context}\n"
    )


def answer_with_provider(
    *,
    provider: str,
    mode: str,
    query: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
    model: str,
    base_url: str,
    temperature: float,
    timeout: float,
) -> dict[str, Any]:
    prompt = build_prompt(
        mode=mode,
        query=query,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    if provider == "ollama":
        answer = OllamaProvider(
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
        ).generate(mode=mode, query=query, prompt=prompt)
    else:
        started = time.perf_counter()
        answer = answer_with_mock(
            mode=mode,
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle if mode == "compiled" else None,
        )
        raw_provider_response = dict(answer)
        answer.update(
            {
                "model": "mock",
                "parse_status": "valid_json",
                "latency_ms": round((time.perf_counter() - started) * 1000, 3),
                "prompt_eval_count": None,
                "eval_count": None,
                "raw_provider_response": raw_provider_response,
            }
        )
    answer["prompt"] = prompt
    return answer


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
    id_validity = citation_id_validity(answer, evidence_bundle)
    support_rate = claim_support_rate(
        mode=mode,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    supported_count = supported_claim_count(
        mode=mode,
        answer=answer,
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    compression = round(raw_token_count / input_tokens, 6)
    valid_json = 1.0 if answer.get("parse_status") == "valid_json" else 0.0
    direct_answer = direct_answer_rate(str(answer.get("answer", "")))
    workload = prompt_workload_score(
        mode=mode,
        input_tokens=input_tokens,
        contradiction_cluster_count=contradiction_cluster_count,
        projection_bundle=projection_bundle,
    )
    return {
        "question_id": question["id"],
        "category": question.get("category", "uncategorized"),
        "difficulty": question.get("difficulty", "unspecified"),
        "mode": mode,
        "query": question["query"],
        "expected_claims": question.get("expected_claims", []),
        "relevant_sources": question.get("relevant_sources", []),
        "input_token_count": input_tokens,
        "citation_id_validity": id_validity,
        "citation_validity": id_validity,
        "claim_support_rate": support_rate,
        "unsupported_claim_rate": unsupported_claim_rate(
            mode=mode,
            answer=answer,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        ),
        "answer_relevance": lexical_relevance(question["query"], answer["answer"]),
        "context_compression_ratio": compression,
        "contradiction_cluster_count": contradiction_cluster_count,
        "latency_ms": float(answer.get("latency_ms") or 0.0),
        "valid_json_rate": valid_json,
        "abstention_rate": 1.0 if is_abstention(str(answer.get("answer", ""))) else 0.0,
        "supported_claims_per_100_input_tokens": round(
            supported_count / max(1, input_tokens) * 100,
            6,
        ),
        "answer_quality_per_input_token": round(
            support_rate / max(1, input_tokens) * 100,
            6,
        ),
        "noise_filtering_gain": round(
            ((raw_token_count - input_tokens) / max(1, raw_token_count)) * support_rate,
            6,
        ),
        "prompt_workload_score": workload,
        "direct_answer_rate": direct_answer,
        "small_model_efficiency_score": small_model_efficiency_score(
            support_rate=support_rate,
            compression=compression,
            valid_json=valid_json,
            direct_answer=direct_answer,
            workload=workload,
        ),
        "semantic_support_similarity": semantic_support_similarity(
            mode=mode,
            answer=answer,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_bundle,
        ),
        "answer": answer["answer"],
        "citations": answer.get("citations", []),
        "unsupported_claims": answer.get("unsupported_claims", []),
        "claim_cards": (
            projection_bundle.get("profile", {}).get("claim_cards", [])
            if mode == "compiled"
            else []
        ),
        "coverage_summary": (
            projection_bundle.get("profile", {}).get("coverage_summary", {})
            if mode == "compiled"
            else {}
        ),
        "parse_status": answer.get("parse_status", "unknown"),
        "provider": answer.get("provider"),
        "model": answer.get("model"),
        "prompt_eval_count": answer.get("prompt_eval_count"),
        "eval_count": answer.get("eval_count"),
        "prompt": answer.get("prompt", ""),
        "raw_provider_response": answer.get("raw_provider_response"),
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


def aggregate_metrics_by_category(
    rows: list[dict[str, Any]],
) -> dict[str, dict[str, dict[str, float]]]:
    categories = sorted({row.get("category", "uncategorized") for row in rows})
    return {
        category: aggregate_metrics(
            [row for row in rows if row.get("category", "uncategorized") == category]
        )
        for category in categories
    }


def run_benchmark(
    dataset_path: Path | str,
    *,
    provider: str = "mock",
    model: str = DEFAULT_OLLAMA_MODEL,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    temperature: float = 0.0,
    timeout: float = 120.0,
    corpus_dir: Path | str = PROJECT_ROOT / "examples" / "corpus",
    top_k: int = 5,
    store: str = "json",
) -> dict[str, Any]:
    if provider not in {"mock", "ollama"}:
        raise ValueError("provider must be mock or ollama.")
    if store not in {"json", "sqlite"}:
        raise ValueError("store must be json or sqlite.")

    dataset = load_dataset(dataset_path)
    index = build_corpus_index(corpus_dir)
    sqlite_path = reports_root() / "corpus.sqlite"
    if store == "sqlite":
        build_sqlite_store(index, sqlite_path)
    rows: list[dict[str, Any]] = []

    for question in dataset:
        query = question["query"]
        if store == "sqlite":
            evidence_bundle = retrieve_evidence_sqlite(query, db_path=sqlite_path, top_k=top_k)
        else:
            evidence_bundle = retrieve_evidence(query, index=index, top_k=top_k)
        compiled = compile_evidence(evidence_bundle)
        projection_bundle = build_task_projection(
            compiled["compilation_bundle"],
            query=query,
            category=question.get("category"),
        )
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
            answer = answer_with_provider(
                provider=provider,
                mode=mode,
                query=query,
                evidence_bundle=evidence_bundle,
                projection_bundle=projection_bundle,
                model=model,
                base_url=base_url,
                temperature=temperature,
                timeout=timeout,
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
        "model": model if provider == "ollama" else "mock",
        "modes": MODES,
        "checked_count": len(rows),
        "failed_count": 0,
        "failures": [],
        "metrics": aggregate_metrics(rows),
        "metrics_by_category": aggregate_metrics_by_category(rows),
        "rows": rows,
    }


def write_comparison_csv(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "comparison.csv"
    fields = [
        "question_id",
        "category",
        "difficulty",
        "mode",
        "input_token_count",
        "citation_id_validity",
        "citation_validity",
        "claim_support_rate",
        "unsupported_claim_rate",
        "answer_relevance",
        "context_compression_ratio",
        "contradiction_cluster_count",
        "latency_ms",
        "valid_json_rate",
        "abstention_rate",
        "supported_claims_per_100_input_tokens",
        "answer_quality_per_input_token",
        "noise_filtering_gain",
        "prompt_workload_score",
        "direct_answer_rate",
        "small_model_efficiency_score",
        "semantic_support_similarity",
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
        "## Aggregate By Mode",
        "",
        (
            "| mode | input tokens | citation IDs | claim support | unsupported | "
            "compression | contradictions |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for mode in MODES:
        metrics = result["metrics"][mode]
        lines.append(
            "| "
            f"{mode} | "
            f"{metrics['input_token_count']} | "
            f"{metrics['citation_id_validity']} | "
            f"{metrics['claim_support_rate']} | "
            f"{metrics['unsupported_claim_rate']} | "
            f"{metrics['context_compression_ratio']} | "
            f"{metrics['contradiction_cluster_count']} |"
        )
    lines.extend(
        [
            "",
            "## Small Model Efficiency",
            "",
            (
                "| mode | supported claims / 100 tokens | quality / input token | "
                "noise filtering gain | prompt workload | direct answer | "
                "efficiency score | semantic support |"
            ),
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for mode in MODES:
        metrics = result["metrics"][mode]
        lines.append(
            "| "
            f"{mode} | "
            f"{metrics['supported_claims_per_100_input_tokens']} | "
            f"{metrics['answer_quality_per_input_token']} | "
            f"{metrics['noise_filtering_gain']} | "
            f"{metrics['prompt_workload_score']} | "
            f"{metrics['direct_answer_rate']} | "
            f"{metrics['small_model_efficiency_score']} | "
            f"{metrics['semantic_support_similarity']} |"
        )
    lines.extend(
        [
            "",
            "## Aggregate By Category",
            "",
        (
            "| category | mode | citation IDs | claim support | unsupported | "
            "compression | contradictions |"
        ),
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for category, category_metrics in result.get("metrics_by_category", {}).items():
        for mode in MODES:
            metrics = category_metrics[mode]
            lines.append(
                "| "
                f"{category} | "
                f"{mode} | "
                f"{metrics['citation_id_validity']} | "
                f"{metrics['claim_support_rate']} | "
                f"{metrics['unsupported_claim_rate']} | "
                f"{metrics['context_compression_ratio']} | "
                f"{metrics['contradiction_cluster_count']} |"
            )
    target = target_root / "benchmark.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_model_runs_jsonl(result: dict[str, Any], root: Path | None = None) -> Path:
    target_root = root or reports_root()
    target_root.mkdir(parents=True, exist_ok=True)
    target = target_root / "model_runs.jsonl"
    fields = [
        "question_id",
        "category",
        "difficulty",
        "mode",
        "provider",
        "model",
        "prompt",
        "answer",
        "citations",
        "unsupported_claims",
        "parse_status",
        "latency_ms",
        "prompt_eval_count",
        "eval_count",
        "raw_provider_response",
    ]
    with target.open("w", encoding="utf-8") as handle:
        for row in result["rows"]:
            handle.write(json.dumps({field: row.get(field) for field in fields}, sort_keys=True))
            handle.write("\n")
    return target


def write_benchmark_reports(result: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    metrics_result = {
        **result,
        "rows": [
            {
                key: value
                for key, value in row.items()
                if key not in {"prompt", "raw_provider_response"}
            }
            for row in result["rows"]
        ],
    }
    write_report("metrics.json", metrics_result, target_root)
    write_comparison_csv(result, target_root)
    write_benchmark_markdown(result, target_root)
    write_model_runs_jsonl(result, target_root)
