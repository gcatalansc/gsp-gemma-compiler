from __future__ import annotations

import argparse
import json
from pathlib import Path

from gspgemma.evaluation.engineering_release import freeze_engineering_release


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Freeze the clean v0.3.0 governed agentic engineering evidence."
    )
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--agentic-report", required=True, type=Path)
    parser.add_argument("--agentic-markdown", required=True, type=Path)
    parser.add_argument("--benchmark-manifest", required=True, type=Path)
    parser.add_argument("--wheel", required=True, type=Path)
    parser.add_argument("--sdist", required=True, type=Path)
    parser.add_argument("--distribution-audit", required=True, type=Path)
    parser.add_argument("--verification-report", required=True, type=Path)
    args = parser.parse_args()
    manifest = freeze_engineering_release(
        output=args.output,
        agentic_report=args.agentic_report,
        agentic_markdown=args.agentic_markdown,
        benchmark_manifest=args.benchmark_manifest,
        wheel=args.wheel,
        sdist=args.sdist,
        distribution_audit=args.distribution_audit,
        verification_report=args.verification_report,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
