from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_text_lf(path: Path, text: str) -> None:
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def portable_text(text: str) -> str:
    replacements = {
        PROJECT_ROOT.as_uri(): "project://",
        str(PROJECT_ROOT).replace("\\", "/"): "project:/",
        str(PROJECT_ROOT): "project:",
    }
    for local_root, portable_root in replacements.items():
        text = text.replace(local_root, portable_root)
    return text


def portable_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: portable_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [portable_value(item) for item in value]
    if isinstance(value, str):
        return portable_text(value)
    return value


def copy_portable_artifact(source: Path, target: Path) -> None:
    text = source.read_text(encoding="utf-8")
    if source.suffix == ".json":
        payload = portable_value(json.loads(text))
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    else:
        text = portable_text(text)
    write_text_lf(target, text)


def git_output(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def tracked_inputs(dataset: Path, corpus_dir: Path) -> list[Path]:
    pathspecs = [
        "src",
        "config",
        project_relative(dataset),
        project_relative(corpus_dir),
        "pyproject.toml",
        "uv.lock",
    ]
    tracked = git_output("ls-files", "--", *pathspecs).splitlines()
    return [PROJECT_ROOT / path for path in sorted(set(tracked))]


def project_relative(path: Path) -> str:
    return str(path.resolve().relative_to(PROJECT_ROOT)).replace("\\", "/")


def release_row(row: dict[str, Any]) -> dict[str, Any]:
    fields = [
        "row_id",
        "question_id",
        "category",
        "development_type",
        "difficulty",
        "mode",
        "query",
        "answer",
        "citations",
        "prompt",
        "provider",
        "model",
        "compiled_prompt_style",
        "input_token_count",
        "prompt_token_count",
        "output_token_count",
        "total_model_token_count",
        "latency_ms",
        "pipeline_timings_ms",
        "quality_score",
        "quality_content",
        "claim_support_rate",
        "expected_claim_support_rate",
        "unsupported_claim_rate",
        "quality_per_1k_total_model_tokens",
        "compiled_sufficiency_gate",
        "selection_decision_log",
        "claim_cards",
        "evidence_items",
        "version_conflict_summary",
    ]
    return portable_value({field: row.get(field) for field in fields})


def main() -> int:
    parser = argparse.ArgumentParser(description="Freeze one auditable portfolio benchmark.")
    parser.add_argument("--source-report", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--corpus-dir", required=True, type=Path)
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--command", required=True)
    args = parser.parse_args()

    source = args.source_report.resolve()
    dataset = args.dataset.resolve()
    corpus_dir = args.corpus_dir.resolve()
    target = args.target.resolve()
    metrics = json.loads((source / "metrics.json").read_text(encoding="utf-8"))
    target.mkdir(parents=True, exist_ok=True)

    rows = [release_row(row) for row in metrics.get("rows", [])]
    write_text_lf(
        target / "release_rows.jsonl",
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
    )
    summary = {
        key: metrics.get(key)
        for key in [
            "status",
            "generated_at",
            "provider",
            "model",
            "think",
            "protocol",
            "uses_gold",
            "modes",
            "checked_count",
            "metrics",
            "metrics_by_category",
            "metrics_by_difficulty",
        ]
    }
    write_text_lf(
        target / "release_metrics.json",
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
    )
    for name in [
        "benchmark.md",
        "comparison.csv",
        "preflight_report.json",
        "metric_policies_report.json",
        "gate_inventory_report.json",
        "prompt_lineage_report.json",
        "REPORT_COMPILED_FAILURE_BREAKDOWN.md",
        "REPORT_QUALITY_CONTENT_DIAGNOSTIC.md",
        "REPORT_ROUTER_RELEASE_EVALUATION.md",
        "router_release_evaluation.json",
    ]:
        path = source / name
        if path.is_file():
            copy_portable_artifact(path, target / name)

    input_hashes = {
        str(path.relative_to(PROJECT_ROOT)).replace("\\", "/"): sha256(path)
        for path in tracked_inputs(dataset, corpus_dir)
    }
    manifest = {
        "release_schema": "gspgemma-portfolio-release-v1",
        "frozen_at": datetime.now(UTC).isoformat(),
        "git_commit": git_output("rev-parse", "HEAD"),
        "git_dirty_excluding_release": bool(
            git_output(
                "status",
                "--short",
                "--",
                ".",
                ":(exclude)reports-release/**",
            )
        ),
        "benchmark_command": args.command,
        "dataset": project_relative(dataset),
        "corpus_dir": project_relative(corpus_dir),
        "source_report": project_relative(source),
        "provider": metrics.get("provider"),
        "model": metrics.get("model"),
        "compiled_prompt_style": metrics.get("compiled_prompt_style"),
        "protocol": metrics.get("protocol"),
        "input_hashes": input_hashes,
        "release_file_hashes": {},
    }
    manifest_path = target / "release_manifest.json"
    write_text_lf(manifest_path, json.dumps(manifest, indent=2) + "\n")
    manifest["release_file_hashes"] = {
        path.name: sha256(path)
        for path in target.iterdir()
        if path.is_file() and path != manifest_path
    }
    write_text_lf(manifest_path, json.dumps(manifest, indent=2) + "\n")
    print(manifest_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
