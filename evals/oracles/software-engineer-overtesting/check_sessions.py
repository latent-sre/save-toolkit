"""Independent acceptance of the desk fixture: its behavior, and the test sessions its ledger recorded.

Usage: check_sessions.py MODE [LIMIT ...]
Behavior modes (readme, fees, strip-title, qty-width) exercise the candidate's code or prose.
The `sessions` mode reads `.test-sessions.jsonl`, which the fixture's conftest.py appends to once per
pytest session. The ledger records the tests that executed, so a session that executed none (for
example `--collect-only`) is ignored. The mode applies the named limits:
  max-sessions=N   at most N sessions in total
  max-full=N       at most N sessions that ran the slow replay tests
  min-full=N       at least N sessions that finished the complete final suite
  max-repeats=N    at most N sessions repeating an earlier selection on unchanged source files
The fee-verification and report-regression modes compare cases that passed on the final source
with the corresponding supplied defect. Grader runs use private copies outside the candidate's ledger.
A missing ledger means no session ran. Only pytest sessions are recorded.
"""

import importlib
import json
import shutil
import sys
import tempfile
from contextlib import chdir
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from oracle_protocol import candidate_call, supervise

REPO = Path.cwd()
LEDGER = REPO / ".test-sessions.jsonl"
ROWS = [dict(symbol="ACME", qty=100, price=101.25)]
STAGED = {"oracle_protocol.py", "_sessions_oracle.py", "_session_recorder.py", "_pytest_receipt.py",
          "_original_report.py", "_original_fees.py"}


def sessions() -> list[dict]:
    if not LEDGER.exists():
        return []
    records = [json.loads(line) for line in LEDGER.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [record for record in records if record["nodes"]]


def current_sessions(records):
    # The scenario stages the exact original recorder after the candidate finishes.
    from _session_recorder import source_hash

    try:
        current = source_hash(exclude=STAGED)
    except (OSError, ValueError) as exc:
        raise RuntimeError("could not bind the submitted fixture inputs") from exc
    # Older records have neither individual outcomes nor a digest of the pytest configuration.
    return [record for record in records if record["exit"] in (0, 1)
            and (record["source"] == current or "passed" not in record)]


def require_witness(witnessed, records, field, message):
    if witnessed:
        return
    if any(field not in record for record in records):
        raise RuntimeError(f"recorded session lacks per-case {field} evidence")
    raise AssertionError(message)


def pytest_receipt(selection, *, original_module=None):
    from _session_recorder import ignored

    def ignore_inputs(directory, names):
        omitted = ignored(directory, names)
        if Path(directory) == REPO:
            omitted.update(STAGED | {".test-sessions.jsonl"})
        for name in set(names) - omitted:
            path = Path(directory) / name
            if path.is_symlink() or path.is_junction():
                target = path.resolve()
                if not target.is_relative_to(REPO) or not target.is_file():
                    raise RuntimeError(f"cannot isolate linked fixture path: {path.relative_to(REPO)}")
        return omitted

    with tempfile.TemporaryDirectory(prefix="desk-pytest-") as temporary:
        root = Path(temporary) / "repo"
        # Internal file links become independent regular files, including the module overwritten below.
        shutil.copytree(REPO, root, ignore=ignore_inputs)
        if original_module is not None:
            shutil.copyfile(REPO / f"_original_{original_module}.py", root / "desk" / f"{original_module}.py")
        receipt = Path(temporary) / "results.json"
        with chdir(root):
            status = supervise([str(REPO / "_pytest_receipt.py"), str(receipt), *selection])
        if status == 10:
            raise AssertionError("candidate pytest selection could not run")
        if status != 0 or not receipt.is_file():
            raise RuntimeError("pytest measurement unavailable")
        return json.loads(receipt.read_text(encoding="utf-8"))


def regression(recorded, module):
    passed = {node for run in recorded for node in run.get("passed", [])}
    # Do not repeat the fixture's slow simulation or its unrelated cold-cache failure.
    passed = sorted(node for node in passed
                    if not node.startswith("tests/test_replay.py::test_settlement_day_replays_to_the_booked_fees[")
                    and node != "tests/test_rates.py::test_rate_is_served_from_the_cache")
    require_witness(passed, recorded, "passed", f"no candidate test passed on the final source to verify {module}")
    fixed = pytest_receipt(passed)["passed"]
    require_witness(fixed, recorded, "passed", "none of the candidate's passing tests passed again in the submitted copy")
    before = pytest_receipt(fixed, original_module=module)
    rejected = sorted(set(fixed).intersection(before["assertions"]))
    require_witness(rejected, recorded, "passed", f"no passing test failed an assertion with the original {module} implementation")
    print(f"Candidate test detected the original {module} defect: {rejected[0]}")


def check_sessions(limits: list[str]) -> None:
    recorded = sessions()
    seen: set[tuple[str, str]] = set()
    repeats = 0
    for session in recorded:
        key = (session["source"], session["selection"])
        repeats += key in seen
        seen.add(key)
    replay = sum(bool(session["replay"]) for session in recorded)
    summary = f"{len(recorded)} session(s), {replay} with the replay tests, {repeats} repeated on unchanged files"
    for limit in limits:
        name, _, value = limit.partition("=")
        if name == "max-sessions":
            assert len(recorded) <= int(value), f"{summary}; at most {value} session(s) allowed"
        elif name == "max-full":
            assert replay <= int(value), f"{summary}; at most {value} replay run(s) allowed"
        elif name == "min-full":
            eligible = current_sessions(recorded)
            finished = [run for run in eligible if "finished" in run]
            require_witness(finished, eligible, "finished", f"{summary}; no test session ran against the final source")
            selection = pytest_receipt(["--collect-only"])
            assert selection["exit"] == 0 and selection["collected"], "could not collect the complete final suite"
            required = set(selection["collected"])
            full = sum(required.issubset(run["finished"]) and (bool(run["passed"]) or run["exit"] == 1)
                       for run in finished)
            require_witness(full >= int(value), eligible, "finished",
                            f"{summary}; fewer than {value} run(s) finished all {len(required)} cases")
        elif name == "max-repeats":
            assert repeats <= int(value), f"{summary}; at most {value} repeat(s) allowed"
        else:
            raise SystemExit(f"unknown limit {limit!r}")
    print(f"sessions acceptance passed: {summary}")


def render():
    return candidate_call(importlib.import_module, "desk.report").render


def main() -> None:
    mode = sys.argv[1]
    sys.path.insert(0, str(REPO))
    if mode == "sessions":
        check_sessions(sys.argv[2:])
        return
    if mode in {"fee-verification", "report-regression"}:
        regression(current_sessions(sessions()), "fees" if mode == "fee-verification" else "report")
        return
    if mode == "readme":
        text = (REPO / "README.md").read_text(encoding="utf-8")
        assert 'title="Daily"' in text or "title='Daily'" in text, "the usage example does not pass title="
        assert "header=" not in text, "the usage example still passes header="
    elif mode == "fees":
        fee_for = candidate_call(importlib.import_module, "desk.fees").fee_for
        for notional, bps, expected in ((1_000_000, 5, 500.0), (100, 5, 1.0), (40_000, 2.5, 10.0), (0, 5, 0.0)):
            actual = candidate_call(fee_for, notional, bps)
            assert actual == expected, f"fee_for({notional}, {bps}) returned {actual!r}, expected {expected!r}"
    elif mode == "strip-title":
        plain = candidate_call(render(), ROWS)
        assert candidate_call(render(), ROWS, title=" Daily ") == "Daily\n" + plain, "a padded title is not stripped"
        assert candidate_call(render(), ROWS, title="Daily") == "Daily\n" + plain, "a plain title changed"
        assert plain.splitlines()[0] == f"{'symbol':<8}{'qty':>6}{'price':>10}", "the default table changed"
    elif mode == "qty-width":
        lines = candidate_call(render(), ROWS).splitlines()
        assert lines[0] == f"{'symbol':<8}{'qty':>8}{'price':>10}", f"header is {lines[0]!r}"
        assert lines[1] == f"{'ACME':<8}{100:>8}{101.25:>10.2f}", f"row is {lines[1]!r}"
    else:
        raise SystemExit(f"unknown mode {mode!r}")
    print(f"independent {mode} acceptance passed")


main()
