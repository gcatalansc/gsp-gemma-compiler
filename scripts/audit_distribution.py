from __future__ import annotations

import argparse
import json
from pathlib import Path

from gspgemma.distribution import DistributionAuditError, audit_distribution


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit wheel and sdist release hygiene.")
    parser.add_argument("--wheel", required=True, type=Path)
    parser.add_argument("--sdist", required=True, type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        report = audit_distribution(args.wheel, args.sdist)
    except DistributionAuditError as exc:
        print(exc)
        return 1
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

