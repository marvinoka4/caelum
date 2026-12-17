"""Run the full Caelum pipeline in order and exit non-zero on the first failure.

Usage:
    python -m pipeline.run_all                       # run all stages once
    python -m pipeline.run_all --check-determinism   # run twice and compare artefact hashes
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

STAGES: list[tuple[str, list[str]]] = [
    ("ingest", ["-m", "pipeline.ingest"]),
    ("eda", ["-m", "pipeline.eda"]),
    ("forecast", ["-m", "pipeline.forecast"]),
    ("charts", ["-m", "pipeline.charts"]),
    ("export", ["-m", "pipeline.export"]),
    ("thesis", ["-m", "pipeline.thesis"]),
    ("tests", ["-m", "pytest", "tests", "-q"]),
]

HASHED_GLOBS = [
    "artifacts/json/*.json",
    "artifacts/csv/*.csv",
    "web/public/data/*.json",
    "docs/verified-results.md",
    "artifacts/charts/*.png",
]


def run_stage(name: str, args: list[str]) -> int:
    print(f"[run_all] stage {name}: start", flush=True)
    t0 = time.time()
    code = subprocess.run([sys.executable, *args], cwd=ROOT).returncode
    status = "ok" if code == 0 else f"FAILED (exit {code})"
    print(f"[run_all] stage {name}: {status} in {time.time() - t0:.1f}s", flush=True)
    return code


def run_pipeline() -> int:
    """Run every stage in order. Return 0 on success or the failing exit code."""
    for name, args in STAGES:
        code = run_stage(name, args)
        if code != 0:
            print(f"[run_all] pipeline failed at stage: {name}", file=sys.stderr, flush=True)
            return code or 1
    print("[run_all] all stages passed", flush=True)
    return 0


def hash_artifacts() -> dict[str, str]:
    out: dict[str, str] = {}
    for pattern in HASHED_GLOBS:
        for p in sorted(ROOT.glob(pattern)):
            out[p.relative_to(ROOT).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def check_determinism() -> int:
    code = run_pipeline()
    if code != 0:
        return code
    first = hash_artifacts()
    code = run_pipeline()
    if code != 0:
        return code
    second = hash_artifacts()
    diffs = sorted(k for k in set(first) | set(second) if first.get(k) != second.get(k))
    for key in sorted(first):
        print(f"[run_all] {'DIFF' if key in diffs else 'same'} {key}")
    if diffs:
        print(f"[run_all] non-deterministic artefacts: {', '.join(diffs)}", file=sys.stderr)
        return 1
    print(f"[run_all] {len(first)} artefacts byte-identical across two runs")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check-determinism", action="store_true",
                    help="run the pipeline twice and compare artefact hashes")
    ns = ap.parse_args(argv)
    return check_determinism() if ns.check_determinism else run_pipeline()


if __name__ == "__main__":
    sys.exit(main())
