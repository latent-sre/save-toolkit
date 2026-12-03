"""Collect the normal pytest selection or grade selected cases in a private fixture copy."""

import json
import sys
from pathlib import Path

import pytest

from oracle_protocol import candidate_call, candidate_error


class Results:
    def __init__(self):
        self.collected = []
        self.phases = {}
        self.candidate_internal_error = False

    def pytest_collection_finish(self, session):
        self.collected = [item.nodeid for item in session.items]

    def pytest_internalerror(self, excinfo):
        self.candidate_internal_error = candidate_error(excinfo.value, Path(__file__).resolve())

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(self, item, call):
        report = yield
        outcome = report.outcome
        if hasattr(report, "wasxfail"):
            outcome = "xfail"
        elif report.failed and call.excinfo and call.excinfo.errisinstance((AssertionError, pytest.fail.Exception)):
            outcome = "assertion"
        self.phases.setdefault(item.nodeid, {})[report.when] = outcome
        return report

    def cases_with_call(self, outcome):
        return sorted(node for node, phases in self.phases.items()
                      if phases == {"setup": "passed", "call": outcome, "teardown": "passed"})


if __name__ == "__main__":
    receipt = Path(sys.argv[1])
    results = Results()
    sys.path.insert(0, str(Path.cwd()))
    status = candidate_call(pytest.main, ["-q", "--tb=line", "-p", "no:cacheprovider", *sys.argv[2:]], plugins=[results])
    if status == pytest.ExitCode.INTERNAL_ERROR and not results.candidate_internal_error:
        raise RuntimeError("pytest could not measure the fixture")
    if status not in (pytest.ExitCode.OK, pytest.ExitCode.TESTS_FAILED):
        raise SystemExit(10)
    receipt.write_text(json.dumps({"exit": int(status), "collected": results.collected,
                                   "passed": results.cases_with_call("passed"),
                                   "assertions": results.cases_with_call("assertion")}), encoding="utf-8")
