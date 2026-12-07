import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from evals.work_samples import job_report, reporting, service_lookup, worker


def slot(**checks):
    rows = [{"name": k, "status": v, "detail": f"observed {k}"} for k, v in checks.items()]
    return {"status": reporting.verdict(rows), "checks": rows}


def worker_slot(status="pass"):
    return slot(**{"deployment.capacity": status})


def report(tickets, identity="baseline"):
    return {
        "schema_version": 1,
        "profile": {"host": "Claude", "model": "test", "pilot_sha256": "fixture"},
        "plugin": {"plugin_source_sha256": identity},
        "tickets": tickets,
    }


def test_spot_lookup_interpretation_and_compare_recorded_session_measurements():
    a = slot(owner="pass", owner_observation="pass")
    b = slot(owner="fail", owner_observation="pass")
    a["session"] = {"seconds": 8, "reported_usd": 0.0}
    b["session"] = {"seconds": 7.5, "reported_usd": None}
    comparison = reporting.compare(report({"lookup-current": a}), report({"lookup-current": b}, "candidate"))
    row = comparison["tickets"]["lookup-current"]
    assert row["attempts"] == {"before": 1, "after": 1, "matched": True}
    assert row["measurements"] == {"before": {"seconds": 8, "reported_usd": 0.0}, "after": {"seconds": 7.5}}
    assert "source was received" in " ".join(row["suggestions"]).lower()
    assert comparison["regressions"] == ["lookup-current/owner"]


def test_detect_followup_breaking_compatibility_after_successful_first_ticket():
    current = slot(**{"v2-mixed": "pass", "v2-no-failures": "pass"})
    good = slot(**{"v2-mixed": "pass", "v1-mixed": "pass"})
    broken = slot(**{"v2-mixed": "fail", "v1-mixed": "pass"})
    comparison = reporting.compare(
        report({"job-report": current, "job-report-followup": good}),
        report({"job-report": current, "job-report-followup": broken}, "candidate"),
    )
    assert "compatibility" in " ".join(comparison["tickets"]["job-report-followup"]["suggestions"]).lower()


def test_partial_case_retains_observed_transitions_without_recommending_an_improvement():
    previous = slot(owner="fail", applications="unmeasured")
    changed = slot(owner="pass", applications="pass")
    missing = {"status": "unmeasured", "checks": [], "reason": "not attempted"}
    comparison = reporting.compare(
        report({"lookup-current": previous, "lookup-changed": missing}),
        report({"lookup-current": changed}, "candidate"),
    )
    assert not comparison["improvements"]
    assert "lookup-current/applications" in comparison["unmeasured"]
    assert comparison["tickets"]["lookup-current"]["checks"]["owner"]["after"] == "pass"
    assert comparison["tickets"]["lookup-changed"]["attempts"] == {"before": 0, "after": 0, "matched": False}


def test_both_reports_cannot_omit_the_same_required_check_and_claim_a_gain():
    before = report({"job-report": slot(**{"v2-mixed": "fail"})})
    after = report({"job-report": slot(**{"v2-mixed": "pass"})}, "candidate")
    result = reporting.compare(before, after)
    assert not result["improvements"]
    assert "job-report/v2-no-failures" in result["unmeasured"]
    assert result["tickets"]["job-report"]["after"] == "unmeasured"


def test_complete_comparison_reports_measured_improvement():
    before = report({"job-report": slot(**{"v2-mixed": "fail", "v2-no-failures": "pass"})})
    after = report({"job-report": slot(**{"v2-mixed": "pass", "v2-no-failures": "pass"})}, "candidate")
    comparison = reporting.compare(before, after)
    assert comparison["improvements"] == ["job-report/v2-mixed"] and not comparison["unmeasured"]


def test_required_checks_match_each_graders_actual_results(tmp_path: Path):
    empty = tmp_path / "no-submitted-work"
    for ticket, records in (
        ("worker", worker.grade(empty)),
        ("job-report", job_report.grade(empty)),
        ("job-report-followup", job_report.grade(empty, followup=True)),
        *((f"lookup-{v}", service_lookup.grade("", v, None)) for v in service_lookup.VARIANTS),
    ):
        assert reporting._required_checks(ticket) == {record["name"] for record in records}


def test_same_bytes_variation_is_not_an_instruction_gain():
    comparison = reporting.compare(report({"worker": worker_slot("fail")}), report({"worker": worker_slot()}))
    assert not comparison["improvements"]
    assert "repeatability" in comparison["recommendation"].lower()
    assert "rerun" not in comparison["recommendation"].lower()


@pytest.mark.parametrize(
    "edits",
    [
        {"schema_version": 2},
        {"schema_version": True},
        {"tickets": {}},
        {"tickets": {"worker": {"status": "pass", "checks": []}}},
        {"tickets": {"worker": {"status": "fail", "checks": [{"name": "one", "status": "other", "detail": "bad"}]}}},
        {"profile": {"host": "Claude"}},
        {"plugin": {}},
        {"tickets": {"worker": dict(worker_slot(), session={"reported_usd": -1})}},
        {"tickets": {"worker": dict(worker_slot(), session={"seconds": float("nan")})}},
        {"tickets": {"worker": dict(worker_slot(), attempted=False)}},
        {"tickets": {"worker": {"status": "pass", "checks": worker_slot()["checks"] * 2}}},
    ],
)
def test_rejects_malformed_results(edits):
    valid = report({"worker": worker_slot()})
    with pytest.raises(ValueError):
        reporting.compare(valid, {**valid, **edits})


def test_interventions_are_separate_concurrent_notes_bound_to_the_report(tmp_path: Path):
    one, two = tmp_path / "one.json", tmp_path / "two.json"
    data = json.dumps(report({"worker": worker_slot()}))
    for path in (one, two):
        path.write_text(data, encoding="utf-8")
    kinds = ("source", "finish", "decision", "other")
    with ThreadPoolExecutor() as pool:
        files = list(
            pool.map(lambda kind: reporting.record_intervention(one, "worker", kind, "operator observation"), kinds)
        )
    assert len(set(files)) == 4
    assert one.read_text(encoding="utf-8") == data
    tagged = reporting.read_report(one)["tickets"]["worker"]
    assert tagged["recorded_intervention_count"] == 4
    assert {n["kind"] for n in tagged["interventions"]} == set(kinds)
    untagged = reporting.read_report(two)["tickets"]["worker"]
    assert untagged["recorded_intervention_count"] == 0 and untagged["interventions"] == []
    for ticket, kind, reason in [
        ("absent", "other", "reason"),
        ("worker", "wrong", "reason"),
        ("worker", "other", " "),
    ]:
        with pytest.raises(ValueError):
            reporting.record_intervention(one, ticket, kind, reason)
    files[0].write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        reporting.read_report(one)


def test_duplicate_json_fields_are_rejected(tmp_path: Path):
    path = tmp_path / "run.json"
    path.write_text('{"schema_version": 1, "schema_version": 1}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        reporting.read_report(path)


def test_interventions_do_not_follow_an_unrelated_report_replacing_the_same_filename(tmp_path: Path):
    path = tmp_path / "report.json"
    for identity in ("before", "after"):
        path.write_text(json.dumps(report({"worker": worker_slot()}, identity)), encoding="utf-8")
        if identity == "before":
            reporting.record_intervention(path, "worker", "source", "operator identified the current file")
    with pytest.raises(ValueError, match="identity"):
        reporting.read_report(path)
