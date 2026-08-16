from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from gspgemma.reports import utc_now

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def git_output(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def tracked_source_hashes() -> list[dict[str, Any]]:
    entries = []
    for relative in git_output("ls-files").splitlines():
        path = PROJECT_ROOT / relative
        if path.is_file():
            entries.append(
                {
                    "path": relative.replace("\\", "/"),
                    "sha256": sha256(path),
                    "bytes": path.stat().st_size,
                }
            )
    return entries


def copy_file(source: Path, destination: Path) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return {
        "path": destination.name,
        "sha256": sha256(destination),
        "bytes": destination.stat().st_size,
    }


def compact_agentic_metrics(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        "status": payload.get("status"),
        "provider": payload.get("provider"),
        "model": payload.get("model"),
        "think": payload.get("think"),
        "evaluation_split": payload.get("evaluation_split"),
        "top_k": payload.get("top_k"),
        "uses_gold_during_generation": payload.get("uses_gold_during_generation"),
        "selected_scenario_ids": payload.get("selected_scenario_ids", []),
        "metrics": payload.get("metrics", {}),
        "paired_metrics": payload.get("paired_metrics", {}),
        "verdict": payload.get("verdict", {}),
    }


def freeze_release(
    *,
    output: Path,
    wheel: Path,
    sdist: Path,
    distribution_audit: Path,
    semantic_root: Path,
    agentic_root: Path,
    verification_report: Path,
) -> dict[str, Any]:
    status = git_output("status", "--porcelain")
    if status:
        raise RuntimeError("Release freeze requires a clean Git worktree.")
    target = output.expanduser().resolve()
    if target.exists():
        raise FileExistsError(f"Release target already exists: {target}")
    target.mkdir(parents=True)

    artifacts = []
    for source in (wheel, sdist, distribution_audit, verification_report):
        source_path = source.expanduser().resolve()
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        artifacts.append(copy_file(source_path, target / source_path.name))

    semantic_json = semantic_root / "semantic_heldout_benchmark.json"
    semantic_md = semantic_root / "REPORT_SEMANTIC_HELDOUT_BENCHMARK.md"
    agentic_json = agentic_root / "agentic_metrics.json"
    agentic_md = agentic_root / "REPORT_AGENTIC_HELDOUT_DEEP_AUDIT.md"
    artifacts.append(copy_file(semantic_json, target / semantic_json.name))
    artifacts.append(copy_file(semantic_md, target / semantic_md.name))
    artifacts.append(copy_file(agentic_md, target / agentic_md.name))
    compact_agentic_path = target / "agentic_metrics_compact.json"
    compact_agentic_path.write_text(
        json.dumps(compact_agentic_metrics(agentic_json), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    artifacts.append(
        {
            "path": compact_agentic_path.name,
            "sha256": sha256(compact_agentic_path),
            "bytes": compact_agentic_path.stat().st_size,
        }
    )

    manifest = {
        "schema_version": "gspgemma.portfolio-release.v2",
        "status": "frozen",
        "generated_at": utc_now(),
        "version": "0.2.0",
        "source_commit": git_output("rev-parse", "HEAD"),
        "source_branch": git_output("branch", "--show-current"),
        "source_worktree_clean": True,
        "source_files": tracked_source_hashes(),
        "release_artifacts": artifacts,
        "human_validation": {
            "owner_assisted_review": "supplemental_only",
            "independent_expected_claims_review": "not_performed",
            "scientific_validation": "not_claimed",
        },
        "claim_scope": {
            "semantic": "limited Gemma 4 E2B held-out signal",
            "agentic": "bounded deterministic-simulator signal with provenance gate failure",
            "universal_gsp_over_rag": False,
            "cross_model_portability": False,
        },
    }
    manifest_path = target / "release_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Freeze a clean portfolio release asset set.")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--wheel", required=True, type=Path)
    parser.add_argument("--sdist", required=True, type=Path)
    parser.add_argument("--distribution-audit", required=True, type=Path)
    parser.add_argument("--verification-report", required=True, type=Path)
    parser.add_argument("--semantic-root", required=True, type=Path)
    parser.add_argument("--agentic-root", required=True, type=Path)
    args = parser.parse_args()
    manifest = freeze_release(
        output=args.output,
        wheel=args.wheel,
        sdist=args.sdist,
        distribution_audit=args.distribution_audit,
        verification_report=args.verification_report,
        semantic_root=args.semantic_root,
        agentic_root=args.agentic_root,
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

