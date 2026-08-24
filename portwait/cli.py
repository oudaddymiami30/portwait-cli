"""Command line entry point for the port waiter."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Optional, Sequence

from .waiter import AddressError, Attempt, Result, parse_target, wait_for_port

EXIT_OPEN = 0
EXIT_TIMEOUT = 1
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="portwait",
        description="Wait until a TCP port accepts connections.",
    )
    parser.add_argument("target", help="host:port to poll, e.g. 127.0.0.1:5432")
    parser.add_argument("--timeout", type=float, default=30.0, help="total seconds to wait (default: 30)")
    parser.add_argument("--interval", type=float, default=0.5, help="first retry delay in seconds (default: 0.5)")
    parser.add_argument("--factor", type=float, default=2.0, help="backoff multiplier (default: 2.0)")
    parser.add_argument("--cap", type=float, default=5.0, help="maximum delay between probes (default: 5.0)")
    parser.add_argument("--csv", type=Path, help="write every attempt to this CSV file")
    parser.add_argument("--quiet", action="store_true", help="suppress per-attempt lines on stderr")
    return parser


def format_attempt_line(result: Result, attempt: Attempt) -> str:
    """Render one attempt as a fixed-width stderr line."""
    return f"[{attempt.elapsed:7.3f}s] {attempt.status:<7} {result.target} ({attempt.detail})"


def write_csv(path: Path, result: Result) -> Path:
    """Write the attempt log as CSV and return the path written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["attempt", "elapsed_s", "status", "detail", "target"])
        for attempt in result.attempts:
            writer.writerow([
                attempt.number,
                f"{attempt.elapsed:.3f}",
                attempt.status,
                attempt.detail,
                str(result.target),
            ])
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        target = parse_target(args.target)
    except AddressError as exc:
        print(f"portwait: {exc}", file=sys.stderr)
        return EXIT_USAGE
    try:
        result = wait_for_port(
            target,
            timeout=args.timeout,
            interval=args.interval,
            factor=args.factor,
            cap=args.cap,
        )
    except ValueError as exc:
        print(f"portwait: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if not args.quiet:
        for attempt in result.attempts:
            print(format_attempt_line(result, attempt), file=sys.stderr)
    if args.csv:
        write_csv(args.csv, result)
    state = "open" if result.open else "closed"
    print(f"{target} {state} after {len(result.attempts)} attempt(s) in {result.elapsed:.3f}s")
    return EXIT_OPEN if result.open else EXIT_TIMEOUT


if __name__ == "__main__":
    sys.exit(main())
