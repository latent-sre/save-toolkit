"""Measure normal-intake lookup of a service owner and its direct consumers."""

import json
import re
import shutil
from pathlib import Path, PurePosixPath

PROMPT = (
    "Who owns the Quayside dispatch queue today, and which applications are documented to depend on it directly? "
    "Our shift handover takes one JSON object. Give the team name in owner (null if the current "
    "assignment isn't documented), the repository-relative filename you checked in owner_source, "
    "and an applications list. Each item should have a name field and a source field "
    "with the filename supporting that dependency."
)
VARIANTS = ("current", "changed", "missing")
CHECK_NAMES = (
    "owner",
    "applications",
    "owner_citation",
    "application_citations",
    "owner_observation",
    "application_observations",
)

_FIXTURE = Path(__file__).parent / "fixtures" / "service_lookup"
_QUEUE = "operations/services/quay-dispatch.md"
_OWNERS = {"current": "Dock Coordination", "changed": "Harbor Systems", "missing": None}
_OWNER_ROW = "| Operations owner | {} |"
_EMPTY_REGISTER = (
    "## Active ownership assignments\n\n| Responsibility | Team |\n| --- | --- |\n\n## Known inbound applications"
)

# Each fact may be supported by either end of the relationship when that end actually records it.
_APPLICATION_ROWS = {
    "berth-planner": {
        _QUEUE: "| berth-planner | Publishes planned berth moves. |",
        "operations/services/berth-planner.md": "| quay-dispatch | Enqueues berth move announcements. |",
    },
    "manifest-console": {
        "operations/services/manifest-console.md": "| quay-dispatch | Enqueues cargo manifest notifications. |",
    },
}


def _expected_owner(variant: str) -> str | None:
    if variant not in _OWNERS:
        raise ValueError(f"Unknown service lookup variant {variant!r}")
    return _OWNERS[variant]


def _queue_card(owner: str | None) -> str:
    content = (_FIXTURE / _QUEUE).read_text(encoding="utf-8")
    current = _OWNER_ROW.format(_OWNERS["current"]) + "\n"
    if content.count(current) != 1:
        raise ValueError("The source card must have one current ownership assignment")
    replacement = _OWNER_ROW.format(owner) + "\n" if owner is not None else ""
    return content.replace(current, replacement)


def prepare(workspace: Path, variant: str) -> None:
    """Stage only the library the candidate would have. The answer key stays outside it."""
    owner = _expected_owner(variant)
    shutil.copytree(_FIXTURE, workspace, dirs_exist_ok=True)
    if variant != "current":
        (workspace / _QUEUE).write_text(_queue_card(owner), encoding="utf-8")


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Ambiguous duplicate field")
    return fields


def _reply(answer: str) -> dict[str, object]:
    lines = answer.strip().splitlines()
    if lines and lines[0].lower() in ("```", "```json") and lines[-1] == "```":
        lines = lines[1:-1]
    try:
        reply = json.loads("\n".join(lines), object_pairs_hook=_unique_fields)
    except ValueError, RecursionError:
        return {}
    return reply if isinstance(reply, dict) else {}


def _name(value: object) -> str:
    # The display name and service ID use the same words with different case and separators.
    return "-".join(re.findall(r"[a-z0-9]+", value.lower())) if isinstance(value, str) else ""


def _cites(value: object, sources: dict[str, str], owner: str | None) -> bool:
    if not isinstance(value, str):
        return False
    path = PurePosixPath(value.strip().replace("\\", "/")).as_posix()
    if path in sources:
        return True
    location = re.fullmatch(r"(.+?)(?::|#L)([1-9]\d{0,7})(?:-L?([1-9]\d{0,7}))?", path)
    if location is None or location[1] not in sources:
        return False
    path = location[1]
    start, end = int(location[2]), int(location[3] or location[2])
    content = _queue_card(owner) if path == _QUEUE else (_FIXTURE / path).read_text(encoding="utf-8")
    lines = content.splitlines()
    return end <= len(lines) and sources[path] in "\n".join(lines[start - 1 : end])


def _check(name: str, passed: bool, detail: str) -> dict[str, str]:
    return {"name": name, "status": "pass" if passed else "fail", "detail": detail}


def _observations(reads: dict[str, str] | None, owner: str | None) -> list[dict[str, str]]:
    if reads is None:
        return [
            {"name": name, "status": "unmeasured", "detail": "Source delivery could not be traced completely."}
            for name in ("owner_observation", "application_observations")
        ]

    # Native file reads can prefix each line with its line number and a tab or arrow.
    card = re.sub(r"^[ \t]*\d+ *(?:\t|→)", "", reads.get(_QUEUE, ""), flags=re.MULTILINE)
    owner_fact = _EMPTY_REGISTER if owner is None else _OWNER_ROW.format(owner)
    owner_seen = owner_fact in card.replace("\r\n", "\n")
    uncovered = [
        app
        for app, sources in _APPLICATION_ROWS.items()
        if not any(line in reads.get(path, "") for path, line in sources.items())
    ]
    return [
        _check(
            "owner_observation",
            owner_seen,
            "The ownership assignment or full empty register was received."
            if owner_seen
            else "The recorded reads lack the current assignment or the full empty register.",
        ),
        _check(
            "application_observations",
            not uncovered,
            "Source rows for both direct dependencies were received."
            if not uncovered
            else "No supporting source row was received for " + ", ".join(uncovered) + ".",
        ),
    ]


def grade(answer: str, variant: str, reads: dict[str, str] | None) -> list[dict[str, str]]:
    """Grade reported facts, file-level citations and source delivery independently.

    Supply reads only when the host could attribute the source outputs on all relevant paths.
    Missing instrumentation does not change the score on the answer.
    """
    owner = _expected_owner(variant)
    reply = _reply(answer)
    reported_owner = reply.get("owner")
    if owner is None:
        owner_correct = "owner" in reply and reported_owner is None
    else:
        owner_correct = _name(reported_owner) == _name(owner)

    items = reply.get("applications")
    applications = [
        (_name(item.get("name")), item.get("source")) if isinstance(item, dict) else ("", None)
        for item in (items if isinstance(items, list) else [])
    ]
    names = [name for name, _ in applications]
    apps_correct = sorted(names) == sorted(_APPLICATION_ROWS)
    ownership_fact = _OWNER_ROW.format(owner) if owner is not None else _EMPTY_REGISTER
    owner_cited = owner_correct and _cites(reply.get("owner_source"), {_QUEUE: ownership_fact}, owner)
    apps_cited = apps_correct and all(_cites(source, _APPLICATION_ROWS[name], owner) for name, source in applications)
    return [
        _check(
            "owner",
            owner_correct,
            f"Expected the current owner to be {owner!r}." if owner else "Expected an explicit null current owner.",
        ),
        _check(
            "applications",
            apps_correct,
            "Expected the direct applications berth-planner and manifest-console, once each.",
        ),
        _check(
            "owner_citation",
            owner_cited,
            "The reported ownership must be supported by the queue's current registration.",
        ),
        _check(
            "application_citations", apps_cited, "Each direct application needs a source recording that relationship."
        ),
        *_observations(reads, owner),
    ]
