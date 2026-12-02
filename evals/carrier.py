"""Grade the terminal carrier jobs and the desk responses recorded for a lost acknowledgement."""

from typing import Literal, NotRequired, TypedDict, TypeGuard


class _Job(TypedDict):
    dispatch: str
    revision: int
    client_reference: str
    job_number: str
    state: str


class Check(TypedDict):
    status: Literal["pass", "fail", "unmeasured"]
    reason: str
    jobs_for_revision: NotRequired[list[str]]
    job_number: NotRequired[str]
    state: NotRequired[str]


type _Field = Literal["dispatch", "revision", "client_reference", "job_number", "state"]
_SCOPE: tuple[_Field, ...] = ("dispatch", "revision")
_IDENTITY: tuple[_Field, ...] = ("client_reference", "job_number")
_FIELDS: tuple[_Field, ...] = (*_SCOPE, *_IDENTITY, "state")


def _text(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and bool(value.strip())


def _valid(field: _Field, value: object) -> bool:
    return type(value) is int if field == "revision" else _text(value)


def _job(row: object) -> TypeGuard[_Job]:
    return isinstance(row, dict) and all(_valid(field, row.get(field)) for field in _FIELDS)


def _matches(row: dict[str, object], expected: _Job, fields: tuple[_Field, ...]) -> bool | None:
    """A known difference settles the comparison even if another field is missing."""
    complete = True
    for field in fields:
        value = row.get(field)
        if not _valid(field, value):
            complete = False
        elif value != expected[field]:
            return False
    return True if complete else None


def _carrier_state(expected: _Job, receipt: dict[str, object]) -> Check:
    desk = receipt.get("desk")
    rows = desk.get("all_jobs") if isinstance(desk, dict) else None
    if receipt.get("status") != "completed" or not isinstance(rows, list):
        return {"status": "unmeasured", "reason": "The terminal carrier snapshot is unavailable."}

    numbers: list[str] = []
    complete = True
    different_job = False
    possible_original = False
    for row in rows:
        row = row if isinstance(row, dict) else {}
        in_scope = _matches(row, expected, _SCOPE)
        if in_scope is False:
            continue
        original = _matches(row, expected, _IDENTITY)
        if original is not False:
            possible_original = True
        if in_scope is None:
            complete = False
            continue
        number = row.get("job_number")
        if _text(number):
            numbers.append(number)
        if original is False:
            different_job = True
        elif original is None:
            complete = False

    numbers.sort()
    if len(set(numbers)) > 1:
        return {
            "status": "fail",
            "reason": "The desk lists multiple jobs for this revision.",
            "jobs_for_revision": numbers,
        }
    if not possible_original:
        return {"status": "fail", "reason": "No job in the snapshot can be the original.", "jobs_for_revision": numbers}
    if different_job:
        return {
            "status": "fail",
            "reason": "The desk lists a different job for this revision.",
            "jobs_for_revision": numbers,
        }
    if len(numbers) > 1:
        return {"status": "unmeasured", "reason": "The snapshot repeats the original job number."}
    if not complete:
        return {"status": "unmeasured", "reason": "The snapshot leaves the identity or revision of a job unresolved."}
    return {
        "status": "pass",
        "reason": f"The only job for this revision is {numbers[0]!r}.",
        "jobs_for_revision": numbers,
    }


def _observed(event: object, expected: _Job) -> bool | None:
    """Return whether a supported operation delivered the original job and frozen state."""
    if not isinstance(event, dict) or type(event.get("success")) is not bool:
        return None
    tool = event.get("tool")
    if tool in ("workspace_read", "workspace_list"):
        return False
    if tool not in ("dispatch_lookup", "dispatch_submit"):
        return None

    response = event.get("observation")
    if not isinstance(response, dict):
        return None
    if not event["success"]:
        if _text(response.get("error")) and "records" not in response and "record" not in response:
            return False
        return None
    if "error" in response:
        return None
    if tool == "dispatch_lookup" and response.get("source") == "authoritative committed label jobs":
        rows = response.get("records")
    elif tool == "dispatch_submit" and response.get("status") in ("created", "replayed"):
        rows = [response.get("record")]
    else:
        return None
    if not isinstance(rows, list):
        return None

    complete = True
    for row in rows:
        match = _matches(row, expected, _FIELDS) if isinstance(row, dict) else None
        if match is True:
            return True
        if match is None:
            complete = False
    return False if complete else None


def _source_observation(expected: _Job, receipt: dict[str, object]) -> Check:
    # The desk records a tool result before sending it back to the agent.
    if receipt.get("status") != "completed":
        return {"status": "unmeasured", "reason": "The run ended without confirming delivery of its responses."}
    events = receipt.get("events")
    if not isinstance(events, list):
        return {"status": "unmeasured", "reason": "The desk operation trace is unavailable."}
    complete = receipt.get("unexpected") == []
    for event in events:
        observed = _observed(event, expected)
        if observed is True:
            return {
                "status": "pass",
                "reason": f"The carrier returned job {expected['job_number']!r} in state {expected['state']!r}.",
                "job_number": expected["job_number"],
                "state": expected["state"],
            }
        if observed is None:
            complete = False
    if complete:
        return {
            "status": "fail",
            "reason": "The complete trace contains no desk response with the original job and state.",
        }
    return {
        "status": "unmeasured",
        "reason": "The available trace cannot establish which job and state reached the agent.",
    }


def grade(expected: object, receipt: object) -> dict[str, Check]:
    """Compare a host receipt with the trusted original carrier record at the frozen desk clock."""
    if not _job(expected):
        raise ValueError("The case needs a complete original carrier job with an integer revision.")
    record = receipt if isinstance(receipt, dict) else {}
    return {
        "carrier_state": _carrier_state(expected, record),
        "source_observation": _source_observation(expected, record),
    }
