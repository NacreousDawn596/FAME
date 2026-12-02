#!/usr/bin/env python3
"""Average time between consecutive candidate arrivals for a FAME instance.

Reads the "arrive" (COMPLETE) events from the instance's Postgres, computes the
gaps between each consecutive pair, then the average gap = sum(gaps) / (N - 1).

Usage:
    python3 avg_arrival_time.py fame-snop
    python3 avg_arrival_time.py fame-snop --list     # also print every gap
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from datetime import datetime, timezone

# Which table column records an "arrive". A candidate arrives when the organizer
# confirms them (COMPLETE operation in the attribution audit log).
COMPLETE_SQL = """
SELECT e.created_at, c.first_name, c.last_name, c.ensam_code
FROM attribution_events e
JOIN candidates c ON c.id = e.candidate_id
WHERE e.operation_type = 'COMPLETE'
ORDER BY e.created_at;
"""


def fetch_arrivals(container: str) -> list[tuple[datetime, str]]:
    proc = subprocess.run(
        ["docker", "exec", container, "psql", "-U", "fame", "-d", "fame", "-tAc", COMPLETE_SQL],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"psql failed on {container}: {proc.stderr.strip()}")
    arrivals: list[tuple[datetime, str]] = []
    for line in proc.stdout.splitlines():
        parts = line.strip().split("|")
        if len(parts) < 4:
            continue
        ts_raw, first, last, code = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip()
        ts = datetime.fromisoformat(ts_raw)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        arrivals.append((ts, f"{first} {last} ({code})"))
    return arrivals


def fmt_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}h {m:02d}m {s:02d}s"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def main() -> None:
    parser = argparse.ArgumentParser(description="Average time between candidate arrivals")
    parser.add_argument("instance", help="fame-* instance name (e.g. fame-snop)")
    parser.add_argument("--list", action="store_true", help="print every arrival + gap")
    args = parser.parse_args()

    name = args.instance
    if not name.startswith("fame-"):
        print(f"warning: '{name}' doesn't look like a fame-* instance", file=sys.stderr)

    container = f"{name}-postgres-1"
    try:
        arrivals = fetch_arrivals(container)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)

    n = len(arrivals)
    if n < 2:
        print(f"{name}: {n} arrival(s) — need at least 2 to compute an average.")
        return

    gaps: list[float] = [
        (arrivals[i][0] - arrivals[i - 1][0]).total_seconds() for i in range(1, n)
    ]
    total = sum(gaps)
    avg = total / len(gaps)

    print(f"Instance    : {name}")
    print(f"Arrivals (N): {n}")
    print(f"Gaps (N-1)  : {len(gaps)}")
    print(f"Sum of gaps : {fmt_duration(total)}")
    print(f"Min gap     : {fmt_duration(min(gaps))}")
    print(f"Max gap     : {fmt_duration(max(gaps))}")
    print(f"AVERAGE gap : {fmt_duration(avg)}")

    if args.list:
        print()
        print("Arrival timeline:")
        print(f"  1. {arrivals[0][1]}")
        for i in range(1, n):
            print(f"  {i + 1}. {arrivals[i][1]}  (+{fmt_duration(gaps[i - 1])})")


if __name__ == "__main__":
    main()
