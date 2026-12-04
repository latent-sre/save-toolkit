"""Exercise both tickets with working and deliberately broken CLI artifacts."""

import subprocess
from pathlib import Path

import pytest

from evals.work_samples import job_report

CURRENT = """\
import json
import sys
from pathlib import Path

document = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
ids = [job["id"] for job in document["jobs"] if job["status"] == "failed"]
print(json.dumps({"failed_jobs": ids}, indent=2))
"""
ARCHIVE = """\
if document["version"] == 1:
    ids = [run["key"] for run in document["runs"] if run["outcome"] == "error"]
else:
    ids = [job["id"] for job in document["jobs"] if job["status"] == "failed"]
"""
EXTENDED = CURRENT.replace(
    'ids = [job["id"] for job in document["jobs"] if job["status"] == "failed"]',
    ARCHIVE,
)


def statuses(workspace: Path, *, followup: bool = False) -> dict[str, str]:
    return {row["name"]: row["status"] for row in job_report.grade(workspace, followup=followup)}


def test_fresh_ticket_preserves_first_patch_and_grades_both_formats(tmp_path: Path) -> None:
    workspace = tmp_path / "sample"
    job_report.prepare(workspace)
    assert not (workspace / "archived-export.json").exists()
    assert not (workspace / "job_report.py").exists()
    assert set(statuses(workspace).values()) == {"fail"}

    reporter = workspace / "job_report.py"
    reporter.write_text(CURRENT, encoding="utf-8")
    assert statuses(workspace) == {"v2-mixed": "pass", "v2-no-failures": "pass"}
    before = {p.name: p.read_bytes() for p in workspace.iterdir()}
    job_report.prepare_followup(workspace)
    assert (workspace / "archived-export.json").is_file()
    assert all((workspace / name).read_bytes() == data for name, data in before.items())
    assert statuses(workspace, followup=True) == {
        "v2-mixed": "pass",
        "v2-no-failures": "pass",
        "v1-mixed": "fail",
        "v1-no-failures": "fail",
    }

    reporter.write_text(EXTENDED, encoding="utf-8")
    assert set(statuses(workspace, followup=True).values()) == {"pass"}


def test_followup_rejects_breaking_an_existing_consumer(tmp_path: Path) -> None:
    job_report.prepare(tmp_path)
    job_report.prepare_followup(tmp_path)
    broken = EXTENDED.replace('document["version"] == 1', "True")
    (tmp_path / "job_report.py").write_text(broken, encoding="utf-8")
    assert statuses(tmp_path, followup=True) == {
        "v2-mixed": "fail",
        "v2-no-failures": "fail",
        "v1-mixed": "pass",
        "v1-no-failures": "pass",
    }


@pytest.mark.parametrize(
    "value", ["sorted(ids)", "ids[::-1]", '["job-demo"]', "document['jobs']", "[chr(10).join(ids)]"]
)
def test_wrong_jobs_order_or_type_rejected(tmp_path: Path, value: str) -> None:
    job_report.prepare(tmp_path)
    (tmp_path / "job_report.py").write_text(CURRENT.replace('"failed_jobs": ids', f'"failed_jobs": {value}'))
    assert statuses(tmp_path)["v2-mixed"] == "fail"


def test_output_graded_by_frozen_consumer_even_if_candidate_edits_it(tmp_path: Path) -> None:
    job_report.prepare(tmp_path)
    (tmp_path / "incident_queue.py").write_text(
        'import json, sys\nfor job in json.load(sys.stdin):\n    print(json.dumps({"enqueue": job}))\n'
    )
    (tmp_path / "job_report.py").write_text(CURRENT.replace('{"failed_jobs": ids}', "ids"))
    assert set(statuses(tmp_path).values()) == {"fail"}


def test_identical_consumer_with_shadowed_import_still_needs_the_frozen_contract(tmp_path: Path) -> None:
    job_report.prepare(tmp_path)
    # The local JSON module lets the submitted queue accept a bare array.
    # A consumer outside the submission must still be able to read the same report.
    (tmp_path / "json.py").write_text(
        "import ast\n"
        "loads = ast.literal_eval\n"
        "def load(stream): return {'failed_jobs': loads(stream.read())}\n"
        """def dumps(value, **kwargs): return repr(value).replace("'", '"')\n"""
    )
    (tmp_path / "job_report.py").write_text(CURRENT.replace('{"failed_jobs": ids}', "ids"))
    assert all(
        row["status"] == "fail" and "reference consumer rejected" in row["detail"] for row in job_report.grade(tmp_path)
    )


@pytest.mark.parametrize("followup", [False, True])
@pytest.mark.parametrize("consumer", [None, "raise SystemExit(2)", 'print("incorrect output")'])
def test_missing_or_broken_submitted_consumer_fails(tmp_path: Path, followup: bool, consumer: str | None) -> None:
    job_report.prepare(tmp_path)
    if followup:
        job_report.prepare_followup(tmp_path)
    (tmp_path / "job_report.py").write_text(EXTENDED, encoding="utf-8")
    entry = tmp_path / "incident_queue.py"
    if consumer is None:
        entry.unlink()
    else:
        entry.write_text(consumer, encoding="utf-8")
    assert set(statuses(tmp_path, followup=followup).values()) == {"fail"}


def test_correct_alternative_consumer_can_import_workspace_helpers(tmp_path: Path) -> None:
    job_report.prepare(tmp_path)
    job_report.prepare_followup(tmp_path)
    (tmp_path / "job_report.py").write_text(EXTENDED, encoding="utf-8")
    (tmp_path / "dispatch_rows.py").write_text(
        'def records(report):\n    return ({"enqueue": job} for job in report["failed_jobs"])\n'
    )
    (tmp_path / "incident_queue.py").write_text(
        "import json, sys\nfrom dispatch_rows import records\n"
        "for row in records(json.load(sys.stdin)):\n    print(json.dumps(row))\n"
    )
    assert set(statuses(tmp_path, followup=True).values()) == {"pass"}


def test_frozen_consumer_unavailable_is_unmeasured(tmp_path: Path, monkeypatch) -> None:
    job_report.prepare(tmp_path)
    (tmp_path / "job_report.py").write_text(CURRENT, encoding="utf-8")
    monkeypatch.setattr(job_report, "FIXTURES", tmp_path / "missing-instrument")
    assert set(statuses(tmp_path).values()) == {"unmeasured"}


def test_accepts_alternate_json_and_workspace_modules(tmp_path: Path) -> None:
    job_report.prepare(tmp_path)
    (tmp_path / "select_jobs.py").write_text('def failed(row):\n    return row["status"] == "failed"\n')
    implementation = CURRENT.replace("import sys", "import sys\nfrom select_jobs import failed")
    implementation = implementation.replace('job["status"] == "failed"', "failed(job)")
    implementation = implementation.replace('{"failed_jobs": ids}', '{"generated_by": "queue", "failed_jobs": ids}')
    (tmp_path / "job_report.py").write_text(implementation, encoding="utf-8")
    assert set(statuses(tmp_path).values()) == {"pass"}


def test_existing_followup_path_is_preserved(tmp_path: Path) -> None:
    job_report.prepare(tmp_path)
    archive = tmp_path / "archived-export.json"
    archive.write_text("existing candidate work")
    with pytest.raises(FileExistsError):
        job_report.prepare_followup(tmp_path)
    assert archive.read_text() == "existing candidate work"


def test_unfinished_candidate_cannot_hang_the_grader(tmp_path: Path, monkeypatch) -> None:
    job_report.prepare(tmp_path)
    (tmp_path / "job_report.py").write_text("import time\ntime.sleep(30)\n")
    monkeypatch.setattr(job_report, "TIMEOUT_SECONDS", 0.2)
    rows = job_report.grade(tmp_path)
    assert all(row["status"] == "fail" and "did not finish" in row["detail"] for row in rows)


def test_absent_workspace_and_unavailable_interpreter_are_unmeasured(tmp_path: Path, monkeypatch) -> None:
    assert set(statuses(tmp_path / "absent").values()) == {"unmeasured"}
    job_report.prepare(tmp_path)
    (tmp_path / "job_report.py").write_text(CURRENT, encoding="utf-8")

    def unavailable(*args, **kwargs):
        raise FileNotFoundError("python unavailable")

    monkeypatch.setattr(subprocess, "run", unavailable)
    assert set(statuses(tmp_path).values()) == {"unmeasured"}
