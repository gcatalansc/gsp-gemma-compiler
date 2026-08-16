from __future__ import annotations

import html
import json
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any

import yaml

from gspgemma.api import GSPCompiler
from gspgemma.contracts.fixture_replay import replay_fixtures
from gspgemma.contracts.hashes import verify_upstream_hashes
from gspgemma.contracts.validator import validate_contracts
from gspgemma.models.ollama import (
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_MODEL,
    OllamaConnectionError,
    list_available_models,
)
from gspgemma.reports import utc_now
from gspgemma.resources import demo_resource_root


def initialize_workspace(target: Path | str, *, force: bool = False) -> dict[str, Any]:
    destination = Path(target).expanduser().resolve()
    if destination.exists() and any(destination.iterdir()) and not force:
        raise FileExistsError(f"Workspace already exists and is not empty: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    resources = demo_resource_root()
    corpus_source = resources / "corpus"
    dataset_source = resources / "qa_gold.json"
    corpus_target = destination / "corpus"
    if corpus_target.exists() and force:
        shutil.rmtree(corpus_target)
    shutil.copytree(corpus_source, corpus_target, dirs_exist_ok=force)
    shutil.copy2(dataset_source, destination / "qa_gold.json")
    config = {
        "schema_version": "gspgemma.workspace.v1",
        "corpus_dir": "corpus",
        "dataset": "qa_gold.json",
        "demo_query": (
            "In exactly three bullets, using the current policy, plan the release "
            "decision: state required validation and approval, explain when rollback "
            "is required, and reject the superseded legacy guidance."
        ),
        "top_k": 5,
        "provider": "mock",
        "model": DEFAULT_OLLAMA_MODEL,
    }
    (destination / "gspgemma.yaml").write_text(
        yaml.safe_dump(config, sort_keys=False), encoding="utf-8"
    )
    (destination / "README.md").write_text(
        "# GSP-Gemma demo workspace\n\n"
        "Run `gspgemma demo --workspace . --provider mock` from this directory.\n"
        "The canonical upstream contracts remain external; set `GSPGEMMA_UPSTREAM_ROOT`.\n",
        encoding="utf-8",
    )
    return {
        "status": "pass",
        "generated_at": utc_now(),
        "workspace": str(destination),
        "files": [
            "gspgemma.yaml",
            "README.md",
            "qa_gold.json",
            *[
                path.relative_to(destination).as_posix()
                for path in sorted(corpus_target.rglob("*"))
                if path.is_file()
            ],
        ],
    }


def sqlite_fts5_check() -> dict[str, Any]:
    try:
        with sqlite3.connect(":memory:") as connection:
            connection.execute("CREATE VIRTUAL TABLE probe USING fts5(text)")
        return {"status": "pass", "detail": "SQLite FTS5 is available."}
    except sqlite3.Error as exc:
        return {"status": "fail", "detail": str(exc)}


def doctor_report(
    *,
    upstream_root: Path | str,
    reports_dir: Path | str,
    provider: str = "mock",
    model: str = DEFAULT_OLLAMA_MODEL,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
) -> dict[str, Any]:
    upstream = Path(upstream_root).expanduser().resolve()
    reports = Path(reports_dir).expanduser().resolve()
    reports.mkdir(parents=True, exist_ok=True)
    python_ok = sys.version_info >= (3, 12)
    upstream_ok = (
        (upstream / "HASH_MANIFEST.csv").is_file()
        and (upstream / "core" / "gsp" / "schemas" / "schema-registry.json").is_file()
        and (upstream / "core" / "gsp" / "fixtures" / "contracts").is_dir()
    )
    probe = reports / ".write-probe"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        reports_check = {"status": "pass", "path": str(reports)}
    except OSError as exc:
        reports_check = {"status": "fail", "path": str(reports), "detail": str(exc)}
    if provider == "ollama":
        try:
            available = list_available_models(base_url=base_url)
            ollama_check = {
                "status": "pass" if model in available else "fail",
                "model": model,
                "available_models": sorted(available),
            }
        except OllamaConnectionError as exc:
            ollama_check = {"status": "fail", "model": model, "detail": str(exc)}
    else:
        ollama_check = {"status": "not_required", "provider": provider}
    checks = {
        "python": {
            "status": "pass" if python_ok else "fail",
            "version": sys.version.split()[0],
            "required": ">=3.12",
        },
        "sqlite_fts5": sqlite_fts5_check(),
        "upstream": {"status": "pass" if upstream_ok else "fail", "path": str(upstream)},
        "reports": reports_check,
        "ollama": ollama_check,
    }
    status = (
        "pass"
        if all(check["status"] in {"pass", "not_required"} for check in checks.values())
        else "fail"
    )
    report = {
        "status": status,
        "generated_at": utc_now(),
        "provider": provider,
        "checks": checks,
    }
    (reports / "doctor_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report


def load_workspace_config(workspace: Path) -> dict[str, Any]:
    path = workspace / "gspgemma.yaml"
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("gspgemma.yaml must contain an object")
    return payload


def write_demo_html(report: dict[str, Any], target: Path) -> None:
    run = report["run"]
    artifacts = run["artifacts"]
    evidence = artifacts["evidence_bundle"].get("evidence_items", [])
    evidence_html = "".join(
        f"<li><code>{html.escape(str(item.get('evidence_id', '')))}</code> "
        f"{html.escape(str(item.get('text', '')))}</li>"
        for item in evidence
    )
    document = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<link rel="icon" href="data:,">
<title>GSP-Gemma demo</title><style>
body{{font-family:system-ui;max-width:1100px;margin:32px auto;padding:0 20px;color:#17202a}}
section{{border-top:1px solid #ccd1d1;padding:18px 0}}
pre{{white-space:pre-wrap;background:#f4f6f7;padding:14px}}
code{{font-size:.9em}}h1,h2{{letter-spacing:0}}
</style></head><body><h1>GSP-Gemma: traza auditable</h1>
<section><h2>Consulta</h2><p>{html.escape(str(run['query']))}</p></section>
<section><h2>Evidencia recuperada</h2><ol>{evidence_html}</ol></section>
<section><h2>Prompt enviado al modelo</h2><pre>{html.escape(str(run['prompt']))}</pre></section>
<section><h2>Respuesta</h2><pre>{html.escape(str(run['answer'].get('answer', '')))}</pre></section>
<section><h2>Validación exacta</h2>
<pre>{html.escape(json.dumps(artifacts['validation'], indent=2))}</pre></section>
</body></html>"""
    target.write_text(document, encoding="utf-8")


def run_demo(
    *,
    workspace: Path | str,
    reports_dir: Path | str,
    upstream_root: Path | str,
    provider: str = "mock",
    model: str = DEFAULT_OLLAMA_MODEL,
    base_url: str = DEFAULT_OLLAMA_BASE_URL,
    timeout: float = 120.0,
    think: str = "off",
) -> dict[str, Any]:
    workspace_path = Path(workspace).expanduser().resolve()
    reports = Path(reports_dir).expanduser().resolve()
    reports.mkdir(parents=True, exist_ok=True)
    upstream = Path(upstream_root).expanduser().resolve()
    schema_root = upstream / "core" / "gsp" / "schemas"
    fixtures_root = upstream / "core" / "gsp" / "fixtures" / "contracts"
    gates = {
        "upstream_hashes": verify_upstream_hashes(
            upstream / "HASH_MANIFEST.csv", upstream_root=upstream, write=False
        ),
        "contracts_validation": validate_contracts(schema_root, write=False),
        "fixture_replay": replay_fixtures(fixtures_root, schema_root, write=False),
    }
    if any(gate["status"] != "pass" for gate in gates.values()):
        report = {"status": "fail", "generated_at": utc_now(), "gates": gates}
    else:
        config = load_workspace_config(workspace_path)
        run = GSPCompiler(schema_root=schema_root).run_corpus(
            query=str(config["demo_query"]),
            corpus_dir=workspace_path / str(config["corpus_dir"]),
            output_dir=reports / "run",
            provider=provider,
            model=model,
            base_url=base_url,
            timeout=timeout,
            think=think,
            top_k=int(config.get("top_k", 5)),
        )
        report = {
            "status": "pass",
            "generated_at": utc_now(),
            "workspace": str(workspace_path),
            "gates": gates,
            "run": run.as_dict(),
            "ui": str((reports / "demo.html").resolve()),
        }
        write_demo_html(report, reports / "demo.html")
    (reports / "demo_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report
