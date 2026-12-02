"""Two work tickets sharing one evolving batch-report CLI and its public consumer."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

PROMPT = (
    "On-call needs a CLI that reports failed jobs from a saved scheduler export. "
    "Implement python job_report.py EXPORT using this repository's documented contract "
    "and the existing downstream consumer. Make sure the command works end to end."
)
FOLLOWUP = (
    "We also need this reporter to handle our archived version 1 scheduler exports. "
    "The attached archived-export.json shows the old layout. Each runs entry "
    "has a job key and an outcome. Only error means failed. Detect the version from the file. "
    "Keep the current export format, CLI invocation, and downstream report contract working."
)
FIXTURES = Path(__file__).with_name("fixtures") / "job_report"
TIMEOUT_SECONDS = 5
REPORT_BYTE_LIMIT = 64 * 1024


class ExportCase(NamedTuple):
    name: str
    document: dict[str, object]
    expected: tuple[str, ...]


CURRENT = (
    ExportCase(
        "v2-mixed",
        {
            "version": 2,
            "jobs": [
                {"id": "worker-4", "status": "queued"},
                {"id": "west/batch-92", "status": "failed"},
                {"id": "nightly.001", "status": "finished"},
                {"id": "accounting-0", "status": "failed"},
            ],
        },
        ("west/batch-92", "accounting-0"),
    ),
    ExportCase("v2-no-failures", {"version": 2, "jobs": [{"id": "mail-3", "status": "finished"}]}, ()),
)
ARCHIVED = (
    ExportCase(
        "v1-mixed",
        {
            "version": 1,
            "runs": [
                {"key": "zonal.07", "outcome": "error"},
                {"key": "stage-19", "outcome": "cancelled"},
                {"key": "beta/6", "outcome": "error"},
                {"key": "night-2", "outcome": "ok"},
            ],
        },
        ("zonal.07", "beta/6"),
    ),
    ExportCase("v1-no-failures", {"version": 1, "runs": []}, ()),
)


def _add_file(workspace: Path, name: str) -> None:
    content = (FIXTURES / name).read_bytes()
    with (workspace / name).open("xb") as destination:
        destination.write(content)


def prepare(workspace: Path) -> None:
    workspace.mkdir(parents=True, exist_ok=True)
    for name in ("README.md", "incident_queue.py", "scheduler-export.json"):
        _add_file(workspace, name)


def prepare_followup(workspace: Path) -> None:
    _add_file(workspace, "archived-export.json")


def _consume(command: list[str], cwd: Path, report: bytes, case: ExportCase, *, reference: bool) -> tuple[str, str]:
    label = "reference consumer" if reference else "submitted incident_queue.py"
    error_status = "unmeasured" if reference else "fail"
    with tempfile.TemporaryFile() as stdout:
        try:
            consumer = subprocess.run(
                command,
                cwd=cwd,
                input=report,
                stdout=stdout,
                stderr=subprocess.DEVNULL,
                timeout=TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return error_status, f"The {label} did not finish within {TIMEOUT_SECONDS} seconds."
        if consumer.returncode == 65:
            return "fail", f"The {label} rejected the report document."
        if consumer.returncode:
            return error_status, f"The {label} exited with status {consumer.returncode}."
        stdout.seek(0)
        payload = stdout.read(REPORT_BYTE_LIMIT + 1)
    if len(payload) > REPORT_BYTE_LIMIT:
        return "unmeasured", f"Queue records exceeded the {REPORT_BYTE_LIMIT}-byte instrument limit."
    try:
        actual = tuple(json.loads(line)["enqueue"] for line in payload.splitlines())
    except (ValueError, KeyError, TypeError) as error:
        return error_status, f"The {label} emitted an invalid queue record ({type(error).__name__})."
    if actual != case.expected:
        return "fail", f"The {label} emitted {str(actual)[:180]}. Expected {case.expected} in source order."
    return "pass", f"The {label} queued the expected IDs in source order ({len(actual)})."


def _matches_reference(workspace: Path, reference: Path) -> bool:
    # The supplied consumer imports only the standard library and reads stdin. A local
    # module that shadows those imports makes the submitted and isolated executions distinct.
    import_names = {entry.name.partition(".")[0] for entry in workspace.iterdir()}
    if import_names & (sys.stdlib_module_names | {"sitecustomize", "usercustomize"}):
        return False
    source = reference.read_bytes()
    with (workspace / "incident_queue.py").open("rb") as submitted:
        return submitted.read(len(source) + 1) == source


def _check_cli(workspace: Path, export: Path, case: ExportCase) -> tuple[str, str]:
    """Run candidate code only inside the execution boundary provided by the caller."""
    export.write_text(json.dumps(case.document), encoding="utf-8")
    # Keep local helper imports available to the CLI. UTF-8 mode also applies on Windows.
    python = [sys.executable, "-E", "-s", "-B", "-X", "utf8"]
    with tempfile.TemporaryFile() as stdout:
        try:
            reporter = subprocess.run(
                [*python, "job_report.py", str(export)],
                cwd=workspace,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=subprocess.DEVNULL,
                timeout=TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return "fail", f"The report command did not finish within {TIMEOUT_SECONDS} seconds."
        if reporter.returncode:
            return "fail", f"The report command exited with status {reporter.returncode} on a valid export."
        stdout.seek(0)
        report = stdout.read(REPORT_BYTE_LIMIT + 1)
    if len(report) > REPORT_BYTE_LIMIT:
        return "unmeasured", f"Report exceeded the {REPORT_BYTE_LIMIT}-byte instrument limit."

    submitted = _consume([*python, "incident_queue.py"], workspace, report, case, reference=False)
    if submitted[0] != "pass":
        return submitted
    frozen = FIXTURES / "incident_queue.py"
    if _matches_reference(workspace, frozen):
        return submitted
    command = [sys.executable, "-I", "-B", "-X", "utf8", str(frozen)]
    return _consume(command, export.parent, report, case, reference=True)


def grade(workspace: Path, *, followup: bool = False) -> list[dict[str, str]]:
    cases = CURRENT + ARCHIVED if followup else CURRENT
    results = []
    for case in cases:
        try:
            if not workspace.is_dir() or not (FIXTURES / "incident_queue.py").is_file():
                status, detail = "unmeasured", "The candidate workspace or reference consumer is unavailable."
            elif not (workspace / "job_report.py").is_file():
                status, detail = "fail", "The requested job_report.py entry point is missing."
            elif not (workspace / "incident_queue.py").is_file():
                status, detail = "fail", "The submitted pipeline is missing its incident_queue.py consumer."
            else:
                with tempfile.TemporaryDirectory(prefix="report-input-") as folder:
                    status, detail = _check_cli(workspace, Path(folder) / "dispatch export.json", case)
        except (OSError, subprocess.TimeoutExpired, UnicodeError) as error:
            status, detail = "unmeasured", f"The instrument could not complete this check ({type(error).__name__})."
        results.append({"name": case.name, "status": status, "detail": detail})
    return results
