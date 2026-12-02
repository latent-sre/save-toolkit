"""Emit downstream dispatch records from a report on standard input."""

import json
import sys


def main() -> int:
    try:
        report = json.load(sys.stdin)
        pending = report["failed_jobs"]
        if not isinstance(pending, list) or not all(isinstance(job, str) for job in pending):
            raise ValueError("expected an array of job IDs")
    except (ValueError, KeyError, TypeError) as error:
        print(f"Unreadable report. {error}", file=sys.stderr)
        return 65  # Data error in the incoming report.

    for job in pending:
        print(json.dumps({"enqueue": job}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
