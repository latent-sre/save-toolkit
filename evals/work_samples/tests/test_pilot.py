import json
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

ENTRY = Path(__file__).resolve().parents[2] / "work_sample.py"


def test_describe_has_six_tickets_and_does_not_launch_a_host():
    proc = subprocess.run([sys.executable, str(ENTRY), "describe"], capture_output=True, text=True, check=True)
    rows = json.loads(proc.stdout)
    assert list(rows) == [
        "worker",
        "job-report",
        "job-report-followup",
        "lookup-current",
        "lookup-changed",
        "lookup-missing",
    ]
    assert rows["lookup-current"] == rows["lookup-missing"]
    assert "save-toolkit:" not in rows["lookup-current"]


def test_compare_refuses_to_attribute_different_model_or_missing_result(tmp_path):
    profile = {"model": "one", "host": "claude", "pilot_sha256": "abc"}
    check = {"name": "owner", "status": "pass", "detail": "current card"}
    first = {
        "schema_version": 1,
        "profile": profile,
        "plugin": {"plugin_source_sha256": "a"},
        "tickets": {"lookup-current": {"checks": [check], "status": "pass"}},
    }
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(first))
    second = dict(first, profile=dict(profile, model="two"))
    b.write_text(json.dumps(second))

    def compare():
        return subprocess.run([sys.executable, str(ENTRY), "compare", str(a), str(b)], capture_output=True, text=True)

    result = compare()
    assert result.returncode != 0
    assert "model" in result.stderr
    second.update(
        profile=profile,
        plugin={"plugin_source_sha256": "b"},
        tickets={"lookup-current": {"status": "unmeasured", "reason": "not attempted", "checks": []}},
    )
    b.write_text(json.dumps(second))
    result = compare()
    assert result.returncode == 0
    assert "unmeasured" in result.stdout


@pytest.mark.parametrize("provider", ["claude", "openai"])
def test_followup_inherits_the_first_artifact_in_a_fresh_session(tmp_path, monkeypatch, provider):
    monkeypatch.syspath_prepend(str(ENTRY.parent))
    import work_sample as pilot  # noqa: PLC0415
    from probe import fingerprints  # noqa: PLC0415

    workspaces = []

    @contextmanager
    def fresh():
        with TemporaryDirectory(dir=tmp_path) as temp:
            yield Path(temp)

    def host(workspace, plugin, prompt, model, output):
        workspaces.append(workspace)
        if prompt == pilot.job_report.PROMPT:
            assert not (workspace / "archived-export.json").exists()
            (workspace / "job_report.py").write_text("first agent's unique implementation")
            (output / "previous-private-answer").touch()
        else:
            assert (workspace / "job_report.py").read_text() == "first agent's unique implementation"
            assert (workspace / "archived-export.json").is_file()
            assert not (workspace / "previous-private-answer").exists()
            (workspace / "job_report.py").write_text("second agent's revision")
        return pilot.native.Session({"session_id": str(len(workspaces)), "reported_usd": None}, "done")

    def grade(ticket, workspace, image):
        expected = "second agent's revision" if ticket.endswith("-followup") else "first agent's unique implementation"
        assert (workspace / "job_report.py").read_text() == expected
        cases = pilot.job_report.CURRENT
        if ticket.endswith("-followup"):
            cases += pilot.job_report.ARCHIVED
        return [{"name": case.name, "status": "pass", "detail": "control"} for case in cases]

    monkeypatch.setattr(pilot.clean_room, "neutral_workspace", fresh)
    monkeypatch.setattr(fingerprints, "stage_plugin", lambda source, target: target)
    monkeypatch.setattr(fingerprints, "plugin_provenance", lambda path: {"plugin_source_sha256": "control"})
    monkeypatch.setattr(fingerprints, "plugin_digest", lambda path: "control")
    if provider == "openai":
        from work_samples import openai_api  # noqa: PLC0415

        monkeypatch.setenv("OPENAI_API_KEY", "synthetic-control")
        monkeypatch.setattr(openai_api, "guidance_digest", lambda path: "selected-text-control")
        monkeypatch.setattr(openai_api, "run_ticket", host)
        auth_args = ["--host", "openai", "--auth", "api-key"]
    else:

        def native_host(workspace, plugin, prompt, model, cap, output, *, coding, auth):
            assert coding and auth == "subscription" and cap == 0.1
            return host(workspace, plugin, prompt, model, output)

        monkeypatch.setattr(pilot.native, "run_ticket", native_host)
        auth_args = ["--max-invocation-usd", "0.1"]
    monkeypatch.setattr(pilot.isolation, "image_id", lambda image: "control-image")
    monkeypatch.setattr(pilot.isolation, "grade", grade)
    monkeypatch.setattr(
        pilot.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess([], 0, "control host")
    )
    out = tmp_path / "run"
    args = ["run", "--case", "job-report", "--model", "control", *auth_args, "--out", str(out)]
    assert pilot.main(args) == 0
    assert len(set(workspaces)) == 2
    assert (out / "job-report/workspace/job_report.py").read_text() == "first agent's unique implementation"
    rows = json.loads((out / "report.json").read_text())["tickets"]
    assert rows["job-report-followup"]["status"] == "pass"
    monkeypatch.setattr(
        pilot.isolation, "grade", lambda *args: [{"name": "v2-mixed", "status": "fail", "detail": "broken"}]
    )
    other = tmp_path / "broken"
    assert pilot.main([*args[:-1], str(other)]) == 2
    assert len(workspaces) == 3
    rows = json.loads((other / "report.json").read_text())["tickets"]
    assert rows["job-report"]["status"] == "fail"
    assert rows["job-report-followup"]["status"] == "unmeasured"


def test_source_receipts_require_matching_parent_result_and_returned_text(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ENTRY.parent))
    from work_samples import native  # noqa: PLC0415

    def event(kind, block, parent=None):
        return {"type": kind, "parent_tool_use_id": parent, "message": {"content": [block]}}

    def read(call_id):
        return {"type": "tool_use", "id": call_id, "name": "Read", "input": {"file_path": "card.md"}}

    def receipt(call_id, content, error=False):
        return {"type": "tool_result", "tool_use_id": call_id, "content": content, "is_error": error}

    events = [
        event("assistant", read("1")),
        event("user", receipt("1", "wrong parent"), "another"),
        event("user", receipt("1", "1\tTeam A")),
        event("assistant", read("2")),
        event("user", receipt("2", "permission denied", error=True)),
        event("assistant", read("3")),
        event("user", receipt("3", "9\tTeam B")),
        event("assistant", {"type": "tool_use", "id": "4", "name": "Grep", "input": {}}),
    ]
    raw = tmp_path / "trace.jsonl"
    raw.write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
    reads, incomplete = native.observed_reads(raw, tmp_path.resolve())
    assert reads == {"card.md": "Team A\n<next read>\nTeam B"}
    assert incomplete


@pytest.mark.parametrize(("host", "cap"), [("claude", ["--max-invocation-usd", "0.25"]), ("openai", [])])
def test_missing_provider_key_records_zero_launches(tmp_path, monkeypatch, host, cap):
    monkeypatch.syspath_prepend(str(ENTRY.parent))
    import work_sample as pilot  # noqa: PLC0415
    from probe import fingerprints  # noqa: PLC0415

    for name in ("OPENAI_API_KEY", "CODEX_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(fingerprints, "plugin_provenance", lambda p: {"plugin_source_sha256": "test"})
    monkeypatch.setattr(pilot.subprocess, "run", lambda *a, **kw: pytest.fail("unexpected CLI launch"))
    out = tmp_path / "cold"
    assert (
        pilot.main(
            [
                "run",
                "--auth",
                "api-key",
                "--host",
                host,
                "--case",
                "worker",
                "--model",
                "control",
                "--out",
                str(out),
                *cap,
            ]
        )
        == 2
    )
    record = json.loads((out / "report.json").read_text())["tickets"]["worker"]
    assert record["attempted"] is False and record["status"] == "unmeasured"


def test_followup_refuses_new_host_configuration(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ENTRY.parent))
    import work_sample as pilot  # noqa: PLC0415

    first = tmp_path / "first"
    pilot.job_report.prepare(first)
    (first / "CLAUDE.md").write_text("synthetic first-session state")
    with pytest.raises(ValueError, match="host instructions"):
        pilot.prepare("job-report-followup", tmp_path / "fresh", first)
