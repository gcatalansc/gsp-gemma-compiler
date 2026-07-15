from __future__ import annotations

import html
import json
import sqlite3
from pathlib import Path
from typing import Any

from gspgemma.compiler.pipeline import compile_evidence
from gspgemma.contracts.loader import load_schema_catalog
from gspgemma.contracts.validator import build_schema_registry, validate_instance
from gspgemma.evaluation.benchmark import (
    METRIC_FIELDS,
    MODES,
    answer_with_provider,
    benchmark_row,
    build_prompt,
    evidence_context,
    graph_projection_context,
    mode_input_token_count,
    projection_context,
)
from gspgemma.graph.pipeline import (
    build_graph_payload,
    build_graph_task_projection,
    graph_retrieve,
    write_graph_to_sqlite,
)
from gspgemma.ingest.pipeline import build_corpus_index, default_corpus_index_path
from gspgemma.models.ollama import DEFAULT_OLLAMA_BASE_URL, DEFAULT_OLLAMA_MODEL
from gspgemma.paths import reports_root
from gspgemma.projection.pipeline import build_task_projection
from gspgemma.reports import utc_now, write_report
from gspgemma.retrieval.pipeline import retrieve_evidence
from gspgemma.retrieval.sqlite_store import build_sqlite_store, retrieve_evidence_sqlite


def load_or_build_index(corpus_dir: Path | str | None) -> dict[str, Any]:
    if corpus_dir is not None:
        return build_corpus_index(corpus_dir)
    return json.loads(default_corpus_index_path().read_text(encoding="utf-8"))


def inspect_sqlite_store(db_path: Path) -> dict[str, Any]:
    with sqlite3.connect(db_path) as connection:
        connection.row_factory = sqlite3.Row
        documents = [
            dict(row)
            for row in connection.execute(
                """
                SELECT doc_id, source_uri, relative_path, title, sha256, chunk_count
                FROM documents
                ORDER BY relative_path
                """
            ).fetchall()
        ]
        chunks = [
            {
                **dict(row),
                "section_path": json.loads(row["section_path_json"]),
            }
            for row in connection.execute(
                """
                SELECT
                  chunk_id, doc_id, source_uri, title, section_path_json,
                  modality, span_start, span_end, text
                FROM chunks
                ORDER BY doc_id, span_start
                """
            ).fetchall()
        ]
    return {
        "store": "sqlite",
        "db_path": str(db_path),
        "document_count": len(documents),
        "chunk_count": len(chunks),
        "documents": documents,
        "chunks": chunks,
    }


def inspect_corpus(
    *,
    corpus_dir: Path | str | None = None,
    store: str = "json",
    db_path: Path | None = None,
) -> dict[str, Any]:
    index = load_or_build_index(corpus_dir)
    if store == "sqlite":
        sqlite_path = db_path or reports_root() / "corpus.sqlite"
        if corpus_dir is not None:
            build_sqlite_store(index, sqlite_path)
        store_payload = inspect_sqlite_store(sqlite_path)
    else:
        store_payload = {
            "store": "json",
            "document_count": len(index.get("documents", [])),
            "chunk_count": len(index.get("chunks", [])),
            "documents": index.get("documents", []),
            "chunks": index.get("chunks", []),
        }

    return {
        "status": "pass",
        "generated_at": utc_now(),
        "corpus_dir": index.get("corpus_dir"),
        **store_payload,
    }


def validate_trace_bundles(
    evidence_bundle: dict[str, Any],
    compiled: dict[str, dict[str, Any]],
    projection_bundle: dict[str, Any],
) -> None:
    catalog = load_schema_catalog()
    registry = build_schema_registry(catalog)
    for payload, schema_name in [
        (evidence_bundle, "evidence.bundle"),
        (compiled["candidate_bundle"], "candidate.bundle"),
        (compiled["compilation_bundle"], "compilation.bundle"),
        (compiled["validation_report"], "validation.report"),
        (compiled["uncertainty_map"], "uncertainty.map"),
        (projection_bundle, "task.projection.bundle"),
    ]:
        validate_instance(payload, catalog.schema(schema_name), registry)


def context_for_mode(
    *,
    mode: str,
    evidence_bundle: dict[str, Any],
    projection_bundle: dict[str, Any],
) -> dict[str, Any]:
    if mode == "graph-compiled":
        return {
            "kind": "graph_task_packet",
            "content": json.loads(graph_projection_context(projection_bundle)),
        }
    if mode == "compiled":
        return {
            "kind": "task_projection_bundle",
            "content": json.loads(projection_context(projection_bundle)),
        }
    return {
        "kind": "retrieved_context_with_ids" if mode == "rag" else "raw_retrieved_text",
        "content": evidence_context(evidence_bundle, include_ids=mode == "rag"),
    }


def run_trace(
    *,
    query: str,
    provider: str = "mock",
    model: str = DEFAULT_OLLAMA_MODEL,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    temperature: float = 0.0,
    timeout: float = 120.0,
    think: str = "off",
    corpus_dir: Path | str | None = None,
    top_k: int = 5,
    store: str = "json",
) -> dict[str, Any]:
    index = load_or_build_index(corpus_dir)
    sqlite_path = reports_root() / "corpus.sqlite"
    if store == "sqlite":
        build_sqlite_store(index, sqlite_path)
        evidence_bundle = retrieve_evidence_sqlite(query, db_path=sqlite_path, top_k=top_k)
    else:
        evidence_bundle = retrieve_evidence(query, index=index, top_k=top_k)

    compiled = compile_evidence(evidence_bundle)
    projection_bundle = build_task_projection(compiled["compilation_bundle"], query=query)
    graph_payload = build_graph_payload(index)
    write_graph_to_sqlite(graph_payload, sqlite_path)
    graph_report = graph_retrieve(query, db_path=sqlite_path)
    graph_projection_bundle = build_graph_task_projection(
        query=query,
        graph_retrieval=graph_report,
        base_projection=projection_bundle,
        evidence_bundle=evidence_bundle,
    )
    validate_trace_bundles(evidence_bundle, compiled, projection_bundle)
    validate_trace_bundles(evidence_bundle, compiled, graph_projection_bundle)

    raw_token_count = mode_input_token_count(
        mode="raw",
        evidence_bundle=evidence_bundle,
        projection_bundle=projection_bundle,
    )
    contradiction_cluster_count = len(
        compiled["compilation_bundle"].get("validation", {}).get("contradiction_clusters", [])
    )

    mode_traces = []
    for mode in MODES:
        projection_for_mode = (
            graph_projection_bundle if mode == "graph-compiled" else projection_bundle
        )
        prompt = build_prompt(
            mode=mode,
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_for_mode,
        )
        answer = answer_with_provider(
            provider=provider,
            mode=mode,
            query=query,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_for_mode,
            model=model,
            base_url=base_url,
            temperature=temperature,
            timeout=timeout,
            think=think,
        )
        row = benchmark_row(
            question={"id": "trace", "query": query},
            mode=mode,
            evidence_bundle=evidence_bundle,
            projection_bundle=projection_for_mode,
            answer=answer,
            raw_token_count=raw_token_count,
            contradiction_cluster_count=contradiction_cluster_count,
            compiled=compiled,
        )
        mode_traces.append(
            {
                "mode": mode,
                "input_context": context_for_mode(
                    mode=mode,
                    evidence_bundle=evidence_bundle,
                    projection_bundle=projection_for_mode,
                ),
                "prompt": answer.get("prompt", prompt),
                "answer": {
                    "provider": answer.get("provider"),
                    "model": answer.get("model"),
                    "parse_status": answer.get("parse_status"),
                    "latency_ms": answer.get("latency_ms"),
                    "thinking_enabled": answer.get("thinking_enabled", False),
                    "thinking": answer.get("thinking", ""),
                    "thinking_tokens_estimate": answer.get("thinking_tokens_estimate", 0),
                    "thinking_latency_ms": answer.get("thinking_latency_ms", 0.0),
                    "text": answer.get("answer"),
                    "citations": answer.get("citations", []),
                    "unsupported_claims": answer.get("unsupported_claims", []),
                    "raw_provider_response": answer.get("raw_provider_response"),
                },
                "metrics": {key: row[key] for key in METRIC_FIELDS},
            }
        )

    return {
        "status": "pass",
        "generated_at": utc_now(),
        "query": query,
        "provider": provider,
        "model": model if provider == "ollama" else "mock",
        "think": think if provider == "ollama" else "off",
        "store": store,
        "corpus": {
            "document_count": len(index.get("documents", [])),
            "chunk_count": len(index.get("chunks", [])),
            "documents": index.get("documents", []),
        },
        "retrieval": {
            "query": query,
            "top_k": top_k,
            "route_taken": evidence_bundle.get("route_taken", []),
            "evidence_items": evidence_bundle.get("evidence_items", []),
        },
        "bundles": {
            "evidence_bundle": evidence_bundle,
            "candidate_bundle": compiled["candidate_bundle"],
            "compilation_bundle": compiled["compilation_bundle"],
            "validation_report": compiled["validation_report"],
            "uncertainty_map": compiled["uncertainty_map"],
            "task_projection_bundle": projection_bundle,
            "graph_retrieval": graph_report,
            "graph_task_projection_bundle": graph_projection_bundle,
        },
        "mode_traces": mode_traces,
    }


def html_page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 0; color: #1f2937; background: #f8fafc; }}
    header {{ background: #111827; color: white; padding: 24px 32px; }}
    main {{ max-width: 1180px; margin: 0 auto; padding: 24px; }}
    section {{
      background: white;
      border: 1px solid #d1d5db;
      border-radius: 8px;
      padding: 18px;
      margin: 0 0 18px;
    }}
    h1, h2, h3 {{ margin-top: 0; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
    th, td {{
      border-bottom: 1px solid #e5e7eb;
      padding: 8px;
      text-align: left;
      vertical-align: top;
    }}
    code, pre {{ font-family: Consolas, monospace; }}
    pre {{
      white-space: pre-wrap;
      background: #0f172a;
      color: #e5e7eb;
      padding: 12px;
      border-radius: 6px;
      overflow: auto;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 16px;
    }}
    .metric {{ font-size: 24px; font-weight: 700; }}
    .muted {{ color: #6b7280; }}
  </style>
</head>
<body>
  <header><h1>{html.escape(title)}</h1></header>
  <main>{body}</main>
</body>
</html>
"""


def clean_html(document: str) -> str:
    return "\n".join(line.rstrip() for line in document.splitlines()) + "\n"


def json_block(payload: Any) -> str:
    return f"<pre>{html.escape(json.dumps(payload, indent=2, sort_keys=True))}</pre>"


def metric_cards(metrics: dict[str, Any]) -> str:
    quality = metrics.get("quality_score")
    certainty = metrics.get("certainty_score")
    citation_validity = metrics.get("citation_validity")
    unsupported_claim_rate = metrics.get("unsupported_claim_rate")
    input_token_count = metrics.get("input_token_count")
    context_compression_ratio = metrics.get("context_compression_ratio")
    prompt_workload = metrics.get("prompt_workload_score")
    efficiency = metrics.get("small_model_efficiency_score")
    return f"""
  <div class="grid">
    <div><h3>Quality</h3><div class="metric">{quality}</div></div>
    <div><h3>Certainty</h3><div class="metric">{certainty}</div></div>
    <div><h3>Citation validity</h3><div class="metric">{citation_validity}</div></div>
    <div>
      <h3>Unsupported claim rate</h3>
      <div class="metric">{unsupported_claim_rate}</div>
    </div>
    <div><h3>Input tokens</h3><div class="metric">{input_token_count}</div></div>
    <div>
      <h3>Compression</h3>
      <div class="metric">{context_compression_ratio}</div>
    </div>
    <div>
      <h3>Workload</h3>
      <div class="metric">{prompt_workload}</div>
    </div>
    <div>
      <h3>Small model efficiency</h3>
      <div class="metric">{efficiency}</div>
    </div>
  </div>
"""


def render_corpus_inspection_html(report: dict[str, Any]) -> str:
    doc_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(doc['doc_id'])}</td>"
        f"<td>{html.escape(doc.get('relative_path', ''))}</td>"
        f"<td>{html.escape(str(doc.get('chunk_count', '')))}</td>"
        "</tr>"
        for doc in report.get("documents", [])
    )
    chunk_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(chunk['chunk_id'])}</td>"
        f"<td>{html.escape(chunk['doc_id'])}</td>"
        f"<td>{html.escape(' > '.join(chunk.get('section_path', [])))}</td>"
        f"<td>{html.escape(chunk.get('text', '')[:320])}</td>"
        "</tr>"
        for chunk in report.get("chunks", [])
    )
    body = f"""
<section class="grid">
  <div><h2>Documents</h2><div class="metric">{report['document_count']}</div></div>
  <div><h2>Chunks</h2><div class="metric">{report['chunk_count']}</div></div>
  <div><h2>Store</h2><div class="metric">{html.escape(report['store'])}</div></div>
</section>
<section>
  <h2>Stored Documents</h2>
  <table><thead><tr><th>doc_id</th><th>path</th><th>chunks</th></tr></thead><tbody>{doc_rows}</tbody></table>
</section>
<section>
  <h2>Stored Chunks</h2>
  <table>
    <thead><tr><th>chunk_id</th><th>doc_id</th><th>section</th><th>text preview</th></tr></thead>
    <tbody>{chunk_rows}</tbody>
  </table>
</section>
"""
    return html_page("GSP-Gemma Corpus Inspection", body)


def render_trace_html(trace: dict[str, Any]) -> str:
    evidence_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(item['evidence_id'])}</td>"
        f"<td>{html.escape(item['chunk_id'])}</td>"
        f"<td>{html.escape(str(item.get('scores', {}).get('sparse', '')))}</td>"
        f"<td>{html.escape(item.get('text', '')[:360])}</td>"
        "</tr>"
        for item in trace["retrieval"]["evidence_items"]
    )
    mode_sections = []
    for mode_trace in trace["mode_traces"]:
        metrics = mode_trace["metrics"]
        mode_sections.append(
            f"""
<section>
  <h2>Mode: {html.escape(mode_trace['mode'])}</h2>
  {metric_cards(metrics)}
  <h3>Input Context</h3>
  {json_block(mode_trace['input_context'])}
  <h3>Final Prompt Sent To Provider</h3>
  <pre>{html.escape(mode_trace['prompt'])}</pre>
  <h3>Provider Answer</h3>
  {json_block(mode_trace['answer'])}
</section>
"""
        )
    body = f"""
<section>
  <h2>Query</h2>
  <pre>{html.escape(trace['query'])}</pre>
  <p class="muted">
    Provider: {html.escape(trace['provider'])}
    | Model: {html.escape(trace['model'])}
    | Store: {html.escape(trace['store'])}
  </p>
</section>
<section>
  <h2>Retrieved Evidence</h2>
  <table>
    <thead>
      <tr><th>evidence_id</th><th>chunk_id</th><th>score</th><th>text preview</th></tr>
    </thead>
    <tbody>{evidence_rows}</tbody>
  </table>
</section>
<section>
  <h2>Canonical Bundles</h2>
  <div class="grid">
    <div><h3>EvidenceBundle</h3>{json_block(trace['bundles']['evidence_bundle'])}</div>
    <div><h3>CompilationBundle</h3>{json_block(trace['bundles']['compilation_bundle'])}</div>
    <div><h3>TaskProjectionBundle</h3>{json_block(trace['bundles']['task_projection_bundle'])}</div>
  </div>
</section>
{''.join(mode_sections)}
"""
    return html_page("GSP-Gemma Query Trace", body)


def write_corpus_inspection_reports(report: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    write_report("corpus_inspection.json", report, target_root)
    (target_root / "corpus_inspection.html").write_text(
        clean_html(render_corpus_inspection_html(report)),
        encoding="utf-8",
    )


def write_trace_reports(trace: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    write_report("trace.json", trace, target_root)
    (target_root / "trace.html").write_text(
        clean_html(render_trace_html(trace)),
        encoding="utf-8",
    )


def write_benchmark_trace_reports(result: dict[str, Any], root: Path | None = None) -> None:
    target_root = root or reports_root()
    traces_root = target_root / "benchmark_traces"
    traces_root.mkdir(parents=True, exist_ok=True)
    for stale_report in traces_root.glob("*"):
        if stale_report.is_file() and stale_report.suffix in {".html", ".json"}:
            stale_report.unlink()
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in result.get("rows", []):
        grouped.setdefault(str(row["question_id"]), []).append(row)

    cards = []
    for question_id, rows in sorted(grouped.items()):
        trace_payload = {
            "status": "pass",
            "generated_at": result["generated_at"],
            "question_id": question_id,
            "query": rows[0]["query"],
            "provider": result["provider"],
            "model": result["model"],
            "rows": rows,
        }
        json_path = traces_root / f"{question_id}.json"
        html_path = traces_root / f"{question_id}.html"
        json_path.write_text(
            json.dumps(trace_payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        html_path.write_text(
            clean_html(render_benchmark_trace_html(trace_payload)),
            encoding="utf-8",
        )
        cards.append(
            f"<li><a href=\"benchmark_traces/{html.escape(question_id)}.html\">"
            f"{html.escape(question_id)}: {html.escape(rows[0]['query'])}</a></li>"
        )

    index_body = f"""
<section>
  <h2>Benchmark Summary</h2>
  {json_block(result.get('metrics', {}))}
</section>
<section>
  <h2>Question Traces</h2>
  <ul>{''.join(cards)}</ul>
</section>
<section>
  <h2>Report Files</h2>
  <ul>
    <li><a href="ui/index.html">Interactive Trace Explorer UI</a></li>
    <li><a href="benchmark.md">benchmark.md</a></li>
    <li><a href="comparison.csv">comparison.csv</a></li>
    <li><a href="metrics.json">metrics.json</a></li>
    <li><a href="model_runs.jsonl">model_runs.jsonl</a></li>
    <li><a href="corpus_inspection.html">corpus_inspection.html</a></li>
    <li><a href="trace.html">trace.html</a></li>
  </ul>
</section>
"""
    (target_root / "index.html").write_text(
        clean_html(html_page("GSP-Gemma Reports Index", index_body)),
        encoding="utf-8",
    )


def render_benchmark_trace_html(trace_payload: dict[str, Any]) -> str:
    sections = []
    for row in trace_payload["rows"]:
        answer_payload = {
            "answer": row.get("answer"),
            "citations": row.get("citations", []),
            "unsupported_claims": row.get("unsupported_claims", []),
            "coverage_summary": row.get("coverage_summary", {}),
            "claim_cards": row.get("claim_cards", []),
            "graph_task_packet": row.get("graph_task_packet", {}),
            "parse_status": row.get("parse_status"),
        }
        sections.append(
            f"""
<section>
  <h2>Mode: {html.escape(row['mode'])}</h2>
  {metric_cards(row)}
  <h3>Input Context Sent To Prompt Builder</h3>
  {json_block(row.get('input_context', {}))}
  <h3>Retrieved Evidence Items</h3>
  {json_block(row.get('evidence_items', []))}
  <h3>Bundle Snapshot</h3>
  {json_block(row.get('bundle_snapshot', {}))}
  <h3>Prompt</h3>
  <pre>{html.escape(row.get('prompt', ''))}</pre>
  <h3>Answer</h3>
  {json_block(answer_payload)}
</section>
"""
        )
    body = f"""
<section>
  <h2>Question</h2>
  <pre>{html.escape(trace_payload['query'])}</pre>
  <p class="muted">
    Provider: {html.escape(trace_payload['provider'])}
    | Model: {html.escape(trace_payload['model'])}
  </p>
</section>
{''.join(sections)}
"""
    return html_page(f"GSP-Gemma Benchmark Trace {trace_payload['question_id']}", body)
