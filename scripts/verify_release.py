from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from gspgemma.reports import utc_now

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_command(command: list[str], *, env: dict[str, str] | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = (result.stdout + result.stderr).strip()
    return {
        "command": subprocess.list2cmdline(command),
        "status": "pass" if result.returncode == 0 else "fail",
        "exit_code": result.returncode,
        "duration_seconds": round(time.perf_counter() - started, 3),
        "output_tail": output[-8000:],
    }


def verify_release(
    *,
    wheel: Path,
    sdist: Path,
    upstream_root: Path,
    output: Path,
) -> dict[str, Any]:
    wheel_path = wheel.expanduser().resolve()
    sdist_path = sdist.expanduser().resolve()
    upstream = upstream_root.expanduser().resolve()
    reports = output.parent / "verification-reports"
    env = dict(os.environ)
    env["GSPGEMMA_UPSTREAM_ROOT"] = str(upstream)
    env["GSPGEMMA_REPORTS_DIR"] = str(reports)

    checks = [
        run_command(["uv", "run", "gspgemma", "verify-upstream-hashes"], env=env),
        run_command(["uv", "run", "gspgemma", "validate-contracts"], env=env),
        run_command(["uv", "run", "gspgemma", "fixture-replay"], env=env),
        run_command(["uv", "run", "pytest", "-q"], env=env),
        run_command(["uv", "run", "ruff", "check", "."], env=env),
        run_command(
            [
                "uv",
                "run",
                "python",
                "scripts/audit_distribution.py",
                "--wheel",
                str(wheel_path),
                "--sdist",
                str(sdist_path),
            ],
            env=env,
        ),
    ]
    with tempfile.TemporaryDirectory(prefix="gspgemma-release-smoke-") as temp:
        root = Path(temp)
        demo = root / "demo"
        smoke_reports = root / "reports"
        base = ["uv", "run", "--no-project", "--with", str(wheel_path), "gspgemma"]
        checks.append(run_command([*base, "init", str(demo)], env=env))
        checks.append(
            run_command(
                [*base, "--reports-dir", str(smoke_reports), "doctor", "--provider", "mock"],
                env=env,
            )
        )
        checks.append(
            run_command(
                [
                    *base,
                    "--reports-dir",
                    str(smoke_reports),
                    "demo",
                    "--workspace",
                    str(demo),
                    "--provider",
                    "mock",
                    "--upstream-root",
                    str(upstream),
                ],
                env=env,
            )
        )

    report = {
        "schema_version": "gspgemma.release-verification.v1",
        "status": "pass" if all(check["status"] == "pass" for check in checks) else "fail",
        "generated_at": utc_now(),
        "python_distribution": {
            "wheel": str(wheel_path),
            "sdist": str(sdist_path),
        },
        "upstream_root": str(upstream),
        "checked_count": len(checks),
        "failed_count": sum(check["status"] == "fail" for check in checks),
        "checks": checks,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run all local portfolio release gates.")
    parser.add_argument("--wheel", required=True, type=Path)
    parser.add_argument("--sdist", required=True, type=Path)
    parser.add_argument("--upstream-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = verify_release(
        wheel=args.wheel,
        sdist=args.sdist,
        upstream_root=args.upstream_root,
        output=args.output,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())

