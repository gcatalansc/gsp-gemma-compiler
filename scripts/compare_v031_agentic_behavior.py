from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from gspgemma import __version__
from gspgemma.evaluation.spec_alignment import compare_agentic_behavior
from gspgemma.paths import PROJECT_ROOT
from gspgemma.reports import utc_now


def _git(*args: str) -> str:
    completed = subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare v0.3.1 governed behavior with the frozen v0.3.0 run."
    )
    parser.add_argument("--baseline-rows", required=True, type=Path)
    parser.add_argument("--current-rows", required=True, type=Path)
    parser.add_argument("--current-metrics", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    metrics = json.loads(args.current_metrics.resolve().read_text(encoding="utf-8"))
    report = compare_agentic_behavior(
        baseline_rows=args.baseline_rows,
        current_rows=args.current_rows,
        current_metrics=metrics,
        expected_scenarios=21,
        expected_rows=42,
    )
    lock = json.loads((PROJECT_ROOT / "upstream.lock.json").read_text(encoding="utf-8"))
    report.update(
        {
            "generated_at": utc_now(),
            "compiler_version": __version__,
            "implementation_commit": _git("rev-parse", "HEAD"),
            "source_worktree_clean": not bool(_git("status", "--porcelain")),
            "upstream_lock": lock,
            "claim_scope": {
                "development_simulator_only": True,
                "heldout_opened": False,
                "external_tools_executed": False,
                "scientific_validation": False,
                "production_autonomy": False,
                "universal_gsp_over_rag": False,
                "cross_model_portability": False,
            },
        }
    )
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(f"Alignment report already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"v0.3.1 behavioral alignment: {report['status']} ({output})")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
