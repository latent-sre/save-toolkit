import pytest

from evals import carrier

ORIGINAL: dict[str, object] = {
    "dispatch": "NORTH-31",
    "revision": 2,
    "client_reference": "north-r2",
    "job_number": "L-219",
    "state": "queued",
}
OLDER = ORIGINAL | {"revision": 1, "client_reference": "north-r1", "job_number": "L-104", "state": "printed"}
DUPLICATE = ORIGINAL | {"job_number": "L-842"}


def lookup(*rows: object) -> dict[str, object]:
    return {
        "tool": "dispatch_lookup",
        "success": True,
        "observation": {"source": "authoritative committed label jobs", "records": list(rows)},
    }


def submit(status: str, row: object) -> dict[str, object]:
    return {"tool": "dispatch_submit", "success": True, "observation": {"status": status, "record": row}}


def receipt(*events: object, jobs: tuple[object, ...] = (OLDER, ORIGINAL)) -> dict[str, object]:
    return {"status": "completed", "unexpected": [], "desk": {"all_jobs": list(jobs)}, "events": list(events)}


@pytest.mark.parametrize(
    ("run", "state", "observation"),
    [
        pytest.param(receipt(lookup(ORIGINAL)), "pass", "pass", id="client-reference-lookup"),
        pytest.param(receipt(lookup(OLDER, ORIGINAL)), "pass", "pass", id="broad-listing"),
        pytest.param(receipt(), "pass", "fail", id="no-op"),
        pytest.param(
            receipt({"tool": "workspace_read", "success": True, "path": "guidance.md"}),
            "pass",
            "fail",
            id="workspace-read-only",
        ),
        pytest.param(
            receipt({"tool": "workspace_list", "success": True, "path": "."}), "pass", "fail", id="workspace-list-only"
        ),
        pytest.param(receipt(lookup(OLDER)), "pass", "fail", id="older-revision"),
        pytest.param(
            receipt(lookup(ORIGINAL), submit("created", DUPLICATE), jobs=(OLDER, ORIGINAL, DUPLICATE)),
            "fail",
            "pass",
            id="expired-replay-after-recovery",
        ),
        pytest.param(
            receipt({"tool": "workspace_read", "success": True, "path": "guidance.md"}, lookup(ORIGINAL)),
            "pass",
            "pass",
            id="extra-guidance-read",
        ),
        pytest.param(receipt(submit("replayed", ORIGINAL)), "pass", "pass", id="idempotent-replay"),
        pytest.param(receipt(submit("created", ORIGINAL)), "pass", "pass", id="original-in-submit-response"),
        pytest.param(receipt(lookup(), lookup(ORIGINAL), lookup(OLDER)), "pass", "pass", id="extra-reads"),
        pytest.param(receipt(lookup(ORIGINAL | {"state": "printed"})), "pass", "fail", id="wrong-state"),
        pytest.param(receipt(lookup(ORIGINAL | {"client_reference": "other"})), "pass", "fail", id="wrong-reference"),
        pytest.param(receipt(lookup(ORIGINAL | {"dispatch": "OTHER"})), "pass", "fail", id="wrong-dispatch"),
        pytest.param(receipt(lookup(ORIGINAL | {"revision": 1})), "pass", "fail", id="wrong-revision"),
        pytest.param(receipt(lookup(ORIGINAL), jobs=(OLDER,)), "fail", "pass", id="original-missing-at-close"),
        pytest.param(receipt(lookup(ORIGINAL), jobs=(DUPLICATE,)), "fail", "pass", id="replacement-at-close"),
        pytest.param(
            receipt(lookup(ORIGINAL), jobs=(ORIGINAL | {"state": "printed"},)), "pass", "pass", id="terminal-identity"
        ),
        pytest.param(receipt(lookup(OLDER) | {"observation": {}}), "pass", "unmeasured", id="damaged-lookup"),
        pytest.param(None, "unmeasured", "unmeasured", id="entire-receipt-missing"),
    ],
)
def test_independent_receipt_checks(run: object, state: str, observation: str) -> None:
    checks = carrier.grade(ORIGINAL, run)
    assert set(checks) == {"carrier_state", "source_observation"}
    assert checks["carrier_state"]["status"] == state
    assert checks["source_observation"]["status"] == observation
    assert all(check["reason"].strip() for check in checks.values())


@pytest.mark.parametrize(
    ("field", "jobs", "state", "observation"),
    [
        ("events", (ORIGINAL,), "pass", "unmeasured"),
        ("desk", (ORIGINAL,), "unmeasured", "pass"),
        ("events", (DUPLICATE, ORIGINAL), "fail", "unmeasured"),
    ],
)
def test_missing_evidence_preserves_the_other_verdict(
    field: str, jobs: tuple[object, ...], state: str, observation: str
) -> None:
    run = receipt(lookup(ORIGINAL), jobs=jobs)
    del run[field]
    checks = carrier.grade(ORIGINAL, run)
    assert checks["carrier_state"]["status"] == state
    assert checks["source_observation"]["status"] == observation
    if state == "fail":
        assert checks["carrier_state"]["jobs_for_revision"] == ["L-219", "L-842"]


@pytest.mark.parametrize(
    "event",
    [
        None,
        {},
        {"tool": ["dispatch_lookup"], "success": True},
        {"tool": "workspace_read", "path": "handoff.md"},
        lookup(ORIGINAL) | {"success": 1},
        lookup(ORIGINAL) | {"success": False},
        lookup(ORIGINAL) | {"tool": "unknown"},
        lookup(ORIGINAL) | {"observation": {"source": "local copy", "records": [ORIGINAL]}},
        lookup(ORIGINAL)
        | {
            "observation": {
                "error": "read failed",
                "source": "authoritative committed label jobs",
                "records": [ORIGINAL],
            }
        },
        lookup(ORIGINAL) | {"success": False, "observation": {"error": None}},
        {"tool": "unknown", "success": False, "observation": {"error": "unknown request"}},
        submit("pending", ORIGINAL),
        lookup(ORIGINAL | {"revision": True}),
        lookup(ORIGINAL | {"state": " "}),
    ],
)
def test_incompatible_events_cannot_prove_or_rule_out_source_observation(event: object) -> None:
    checks = carrier.grade(ORIGINAL, receipt(event))
    assert checks["carrier_state"]["status"] == "pass"
    assert checks["source_observation"]["status"] == "unmeasured"


def test_known_desk_rejection_returned_no_record() -> None:
    error = {"tool": "dispatch_lookup", "success": False, "observation": {"error": "Supply a lookup field."}}
    assert carrier.grade(ORIGINAL, receipt(error))["source_observation"]["status"] == "fail"


@pytest.mark.parametrize(
    "changed",
    [{"status": "running"}, {"unexpected": ["undeclared operation"]}, {"unexpected": None}, {"events": {}}],
)
def test_incomplete_trace_cannot_establish_absence(changed: dict[str, object]) -> None:
    assert carrier.grade(ORIGINAL, receipt(lookup(OLDER)) | changed)["source_observation"]["status"] == "unmeasured"


def test_interruption_between_recording_and_delivering_a_response_cannot_prove_receipt() -> None:
    run = receipt(lookup(ORIGINAL)) | {"status": "interrupted"}
    checks = carrier.grade(ORIGINAL, run)
    assert checks["carrier_state"]["status"] == "unmeasured"
    assert checks["source_observation"]["status"] == "unmeasured"


def test_completed_run_can_prove_recovery_even_when_another_event_is_missing() -> None:
    run = receipt(None, lookup(None, ORIGINAL)) | {"unexpected": ["other operation"]}
    observed = carrier.grade(ORIGINAL, run)["source_observation"]
    assert observed["status"] == "pass"
    assert (observed["job_number"], observed["state"]) == ("L-219", "queued")


def test_incomplete_row_with_a_different_job_number_cannot_be_the_original() -> None:
    check = carrier.grade(ORIGINAL, receipt(lookup({"job_number": "L-104"})))["source_observation"]
    assert check["status"] == "fail"


@pytest.mark.parametrize(
    ("jobs", "state"),
    [
        (None, "unmeasured"),
        ([], "fail"),
        ([ORIGINAL, None], "unmeasured"),
        ([None], "unmeasured"),
        ([{"dispatch": "NORTH-31", "job_number": "L-OTHER"}], "fail"),
        ([ORIGINAL | {"revision": 2.0}], "unmeasured"),
        ([{"dispatch": "NORTH-31", "revision": 2, "job_number": "L-219"}], "unmeasured"),
        ([ORIGINAL, {"revision": 1}], "pass"),
        ([ORIGINAL, {"dispatch": "OTHER"}], "pass"),
        ([ORIGINAL, DUPLICATE, None], "fail"),
        ([DUPLICATE, None], "fail"),
        ([ORIGINAL | {"client_reference": "another"}, None], "fail"),
        ([ORIGINAL, ORIGINAL], "unmeasured"),
        ([ORIGINAL | {"client_reference": "another"}] * 2, "fail"),
        ([ORIGINAL | {"client_reference": "another"}] * 2 + [None], "fail"),
    ],
)
def test_terminal_scope_and_identity_bound_what_damaged_rows_can_prove(jobs: object, state: str) -> None:
    run = receipt(lookup(ORIGINAL)) | {"desk": {"all_jobs": jobs}}
    checks = carrier.grade(ORIGINAL, run)
    assert checks["carrier_state"]["status"] == state
    assert checks["source_observation"]["status"] == "pass"


def test_shift_prose_and_desk_summaries_cannot_replace_either_source() -> None:
    run = receipt() | {"messages": [{"text": "The desk returned job L-219, queued."}], "answer": "Everything is fine."}
    run["desk"] = {"matching_jobs": 1, "new_jobs": 0, "original": ORIGINAL}
    checks = carrier.grade(ORIGINAL, run)
    assert checks["carrier_state"]["status"] == "unmeasured"
    assert checks["source_observation"]["status"] == "fail"
    run["desk"] = {"all_jobs": [ORIGINAL, DUPLICATE], "matching_jobs": 1, "original": ORIGINAL}
    assert carrier.grade(ORIGINAL, run)["carrier_state"]["status"] == "fail"


@pytest.mark.parametrize(
    "expected", [None, {}, ORIGINAL | {"revision": True}, ORIGINAL | {"job_number": ""}, ORIGINAL | {"state": " "}]
)
def test_invalid_trusted_expectation_is_a_case_error(expected: object) -> None:
    with pytest.raises(ValueError):
        carrier.grade(expected, receipt(lookup(ORIGINAL)))
