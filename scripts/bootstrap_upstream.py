from __future__ import annotations

import argparse
import os
from pathlib import Path

from gspgemma.upstream import bootstrap_upstream


def main() -> int:
    parser = argparse.ArgumentParser(description="Provision exact external GSP contracts.")
    parser.add_argument(
        "--source",
        default=os.environ.get("GSPGEMMA_UPSTREAM_ARCHIVE", ""),
        help="Immutable ZIP path or URL. Defaults to GSPGEMMA_UPSTREAM_ARCHIVE.",
    )
    parser.add_argument("--target", required=True, type=Path)
    parser.add_argument("--github-env", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if not args.source:
        parser.error("--source or GSPGEMMA_UPSTREAM_ARCHIVE is required")
    target = bootstrap_upstream(args.source, args.target, force=args.force)
    if args.github_env:
        with args.github_env.open("a", encoding="utf-8") as handle:
            handle.write(f"GSPGEMMA_UPSTREAM_ROOT={target.as_posix()}\n")
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
