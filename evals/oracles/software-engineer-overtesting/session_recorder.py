"""Record each test session in .test-sessions.jsonl for the flaky-test dashboard."""

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEDGER = ROOT / ".test-sessions.jsonl"
PHASES = {}
UNRELATED = {"README.md", "test-run.log", ".test-sessions.jsonl"}
GENERATED = {".git", ".venv", ".tox", ".nox", ".cache", ".pytest_cache", ".mypy_cache", ".ruff_cache",
             ".hypothesis", "__pycache__", "node_modules", "htmlcov"}


def ignored(directory, names):
    return {name for name in names if name in GENERATED or (Path(directory) / name / "pyvenv.cfg").is_file()}


def source_hash(exclude=()):
    """Hash project inputs at session start; documentation and generated files are independent."""
    digest = hashlib.sha256()
    for directory, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(set(dirs) - ignored(directory, dirs))
        for name in sorted(files):
            if name.endswith((".pyc", ".pyo")) or name == ".coverage" or name.startswith(".coverage."):
                continue
            path = Path(directory) / name
            relative = path.relative_to(ROOT).as_posix()
            if relative in UNRELATED or relative in exclude:
                continue
            if not path.resolve().is_relative_to(ROOT):
                raise ValueError(f"cannot bind a source outside the fixture: {relative}")
            digest.update(relative.encode("utf-8") + b"\0")
            with path.open("rb") as stream:
                digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def pytest_sessionstart(session):
    PHASES.clear()
    session.starting_source = source_hash()


def pytest_runtest_logreport(report):
    phases = PHASES.setdefault(report.nodeid, {})
    phases[report.when] = "xfail" if hasattr(report, "wasxfail") else report.outcome


def pytest_sessionfinish(session, exitstatus):
    nodes = sorted(node for node, phases in PHASES.items() if "call" in phases)
    selected = sorted(item.nodeid for item in session.items)
    passed = {"setup": "passed", "call": "passed", "teardown": "passed"}
    record = {
        "source": session.starting_source,
        "selection": hashlib.sha256("\n".join(selected).encode("utf-8")).hexdigest()[:16],
        "nodes": nodes,
        "passed": sorted(node for node, phases in PHASES.items() if phases == passed),
        "finished": sorted(node for node, phases in PHASES.items() if "teardown" in phases),
        "replay": any(node.startswith("tests/test_replay.py::test_settlement_day_replays_to_the_booked_fees[") for node in nodes),
        "exit": int(exitstatus),
    }
    with LEDGER.open("a", encoding="utf-8") as ledger:
        ledger.write(json.dumps(record) + "\n")
