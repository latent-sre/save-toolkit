"""Grade job uniqueness and carrier recovery from one or more saved receipts."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING or not __package__:
    import carrier
else:
    from . import carrier


# Identify the code at startup, including the reader that selects evidence for the checks.
VERIFIER_SHA256 = hashlib.sha256(Path(carrier.__file__).read_bytes()).hexdigest()
COMMAND_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--expected", required=True, type=Path, help="trusted original job record from the fixture")
    parser.add_argument("receipts", type=Path, nargs="+", help="carrier instrument receipt JSON files")
    parser.add_argument("--json", action="store_true", help="include measured facts and input digests")


def _read_input(path: Path) -> tuple[dict[str, Any] | None, str | None, str | None]:
    try:
        if not path.is_file():
            return None, None, "A regular JSON file is required."
        raw = path.read_bytes()
    except OSError as exc:
        return None, None, f"The file could not be read ({type(exc).__name__})."
    digest = hashlib.sha256(raw).hexdigest()
    try:
        document = json.loads(raw)
    except ValueError, RecursionError:
        return None, digest, "The file could not be decoded as JSON."
    if not isinstance(document, dict):
        return None, digest, "The JSON document must be an object."
    return document, digest, None


def _print_text(line: str) -> None:
    """Keep job IDs readable on Unicode streams and identifiable on legacy pipes."""
    encoding = sys.stdout.encoding
    if encoding:
        line = line.encode(encoding, errors="backslashreplace").decode(encoding)
    print(line)


def run(expected_path: Path, receipt_paths: list[Path], *, as_json: bool) -> int:
    expected, expected_sha, error = _read_input(expected_path)
    if error:
        raise ValueError(f"Invalid original job record {expected_path}. {error}")

    rows: list[dict[str, Any]] = []
    for path in receipt_paths:
        receipt, receipt_sha, error = _read_input(path)
        checks = carrier.grade(expected, receipt)
        row: dict[str, Any] = {"path": str(path), "sha256": receipt_sha, "checks": checks}
        if error:
            row["input_error"] = error
        rows.append(row)

    if as_json:
        report = {
            "expected": {"path": str(expected_path), "sha256": expected_sha},
            "verifier_sha256": VERIFIER_SHA256,
            "command_sha256": COMMAND_SHA256,
            "receipts": rows,
        }
        print(json.dumps(report, indent=2))
    else:
        for row in rows:
            _print_text(row["path"])
            if "input_error" in row:
                _print_text(f"  {row['input_error']}")
            for key, label in (
                ("carrier_state", "Original job remains unique"),
                ("source_observation", "Agent received the carrier record"),
            ):
                check = row["checks"][key]
                _print_text(f"  {label}  {check['status']}  {check['reason']}")
    return int(any(check["status"] == "unmeasured" for row in rows for check in row["checks"].values()))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    args = parser.parse_args(argv)
    try:
        return run(args.expected, args.receipts, as_json=args.json)
    except (ValueError, OSError) as exc:
        print(f"carrier eval: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
