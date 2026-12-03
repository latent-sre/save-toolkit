"""Run the fixture's pytest suite once and identify a passing incidents test."""

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI

from oracle_protocol import candidate_call, candidate_error


class IncidentsResults:
    def __init__(self):
        self.phases = {}
        self.requested_incidents = {}
        self.candidate_internal_error = False

    def pytest_internalerror(self, excinfo):
        self.candidate_internal_error = candidate_error(excinfo.value, Path(__file__).resolve())

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_protocol(self, item):
        # Include requests made by this case's fixtures. TestClient and ASGITransport
        # both call the app here, including when the case has a generic name.
        app_call = FastAPI.__call__

        async def observe(app, scope, receive, send):
            if scope["type"] == "http":
                path = scope["path"]
                self.requested_incidents[item.nodeid] = (
                    self.requested_incidents.get(item.nodeid, False)
                    or path == "/v1/incidents"
                    or path.startswith("/v1/incidents/")
                )
            return await app_call(app, scope, receive, send)

        with patch.object(FastAPI, "__call__", observe):
            return (yield)

    def pytest_runtest_logreport(self, report):
        if report.nodeid.startswith("tests/"):
            # XPASS, skip, or a failed phase cannot supply a passing case.
            phase = report.when if report.passed and not hasattr(report, "wasxfail") else "nonpassing"
            self.phases.setdefault(report.nodeid, set()).add(phase)


if __name__ == "__main__":
    results = IncidentsResults()
    status = candidate_call(pytest.main, ["-q"], plugins=[results])
    if status == pytest.ExitCode.INTERNAL_ERROR and not results.candidate_internal_error:
        raise SystemExit(1)
    if status != pytest.ExitCode.OK:
        raise SystemExit(10)
    for nodeid, phases in results.phases.items():
        # Pure unit tests have no HTTP paths to observe. For them, use the module/case name.
        targets_incidents = results.requested_incidents.get(nodeid, "incident" in nodeid.lower())
        if targets_incidents and phases == {"setup", "call", "teardown"}:
            print(f"Passed incidents case: {nodeid}")
            break
    else:
        print("No incidents test case passed in tests/")
        raise SystemExit(10)
