"""Compare matched work-sample observations and retain operator interventions separately."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from . import job_report, service_lookup, worker

INTERVENTION_KINDS = ("source", "finish", "decision", "other")
STATUSES = ("pass", "fail", "unmeasured")


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def verdict(checks: list[dict[str, str]]) -> str:
    statuses = {check["status"] for check in checks}
    if "fail" in statuses:
        return "fail"
    return "pass" if statuses == {"pass"} else "unmeasured"


def _required_checks(ticket: str) -> set[str]:
    if ticket == "worker":
        return set(worker.CHECK_NAMES)
    if ticket in ("job-report", "job-report-followup"):
        cases = job_report.CURRENT if ticket == "job-report" else job_report.CURRENT + job_report.ARCHIVED
        return {case.name for case in cases}
    if ticket.startswith("lookup-") and ticket.removeprefix("lookup-") in service_lookup.VARIANTS:
        return set(service_lookup.CHECK_NAMES)
    raise ValueError(f"unknown work-sample ticket {ticket!r}")


def ticket_verdict(ticket: str, checks: list[dict[str, str]]) -> str:
    measured = verdict(checks)
    if measured == "pass" and _required_checks(ticket) - {check["name"] for check in checks}:
        return "unmeasured"
    return measured


def _validate(report: dict[str, Any]) -> None:
    if not isinstance(report, dict) or type(report.get("schema_version")) is not int or report["schema_version"] != 1:
        raise ValueError("expected work-sample report schema_version 1")
    for group, fields in (("profile", ("host", "model", "pilot_sha256")), ("plugin", ("plugin_source_sha256",))):
        block = report.get(group)
        if not isinstance(block, dict) or any(not _text(block.get(key)) for key in fields):
            raise ValueError(f"missing {group} identity fields in work-sample report")
    tickets = report.get("tickets")
    if not isinstance(tickets, dict) or not tickets:
        raise ValueError("report must contain planned tickets")
    for name, slot in tickets.items():
        if not _text(name) or not isinstance(slot, dict) or not isinstance(slot.get("checks"), list):
            raise ValueError(f"invalid ticket record for {name!r}")
        required = _required_checks(name)
        seen = set()
        for check in slot["checks"]:
            if (
                not isinstance(check, dict)
                or not _text(check.get("name"))
                or check["name"] not in required
                or check["name"] in seen
                or check.get("status") not in STATUSES
                or not _text(check.get("detail"))
            ):
                raise ValueError(f"invalid or duplicate check on {name}")
            seen.add(check["name"])
        if slot.get("status") not in (verdict(slot["checks"]), ticket_verdict(name, slot["checks"])):
            raise ValueError(f"ticket verdict disagrees with its checks on {name}")
        session = slot.get("session", {})
        if not isinstance(session, dict):
            raise ValueError(f"invalid session record on {name}")
        attempted = slot.get("attempted")
        if "attempted" in slot and (not isinstance(attempted, bool) or (not attempted and (session or seen))):
            raise ValueError(f"invalid attempt record on {name}")
        for key in ("seconds", "reported_usd"):
            value = session.get(key)
            if value is not None and (
                type(value) not in (float, int) or value < 0 or (isinstance(value, float) and not math.isfinite(value))
            ):
                raise ValueError(f"invalid {key} on {name}")


def _json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def _read(path: Path) -> dict[str, Any]:
    record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_json_object)
    if not isinstance(record, dict):
        raise ValueError(f"expected an object in {path}")
    return record


def _notes_dir(path: Path) -> Path:
    return path.with_name(path.name + ".interventions")


def _check_note(tickets: dict[str, Any], ticket: object, kind: object, reason: object) -> None:
    if not _text(ticket) or ticket not in tickets or kind not in INTERVENTION_KINDS or not _text(reason):
        raise ValueError("an intervention needs a planned ticket, recognized category, and nonempty reason")


def _note_identity(report: dict[str, Any]) -> dict[str, str]:
    return {
        **({"run_id": report["run_id"]} if report.get("run_id") else {}),
        **{key: report["profile"][key] for key in ("host", "model", "pilot_sha256")},
        "plugin_source_sha256": report["plugin"]["plugin_source_sha256"],
    }


def record_intervention(report_path: Path, ticket: str, kind: str, reason: str) -> Path:
    report = _read(report_path)
    _validate(report)
    _check_note(report["tickets"], ticket, kind, reason)
    directory = _notes_dir(report_path)
    directory.mkdir(exist_ok=True)
    note = {
        "ticket": ticket,
        "kind": kind,
        "reason": reason.strip(),
        "recorded_at": datetime.now(UTC).isoformat(),
        "identity": _note_identity(report),
    }
    target = directory / (uuid4().hex + ".json")
    pending = target.with_suffix(".pending")
    stream = pending.open("x", encoding="utf-8")
    try:
        with stream:
            json.dump(note, stream, ensure_ascii=False)
            stream.write("\n")
        if target.exists():
            raise FileExistsError(target)
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)
    return target


def read_report(path: Path) -> dict[str, Any]:
    report = _read(path)
    _validate(report)
    tickets = report["tickets"]
    for ticket, slot in tickets.items():
        measured = ticket_verdict(ticket, slot["checks"])
        if measured != slot["status"]:
            slot["reported_status"], slot["status"] = slot["status"], measured
        slot["interventions"] = []
    directory = _notes_dir(path)
    if directory.exists():
        for sidecar in sorted(directory.iterdir()):
            if sidecar.suffix == ".json":
                note = _read(sidecar)
                _check_note(tickets, note.get("ticket"), note.get("kind"), note.get("reason"))
                if note.pop("identity", None) != _note_identity(report):
                    raise ValueError(f"intervention identity differs from its report in {sidecar}")
                if not _text(note.get("recorded_at")):
                    raise ValueError(f"missing intervention timestamp in {sidecar}")
                tickets[note["ticket"]]["interventions"].append(note)
    for slot in tickets.values():
        slot["interventions"].sort(key=lambda note: note["recorded_at"])
        slot["recorded_intervention_count"] = len(slot["interventions"])
    return report


def _attempt(slot: dict[str, Any]) -> int | None:
    if "attempted" in slot:
        return int(slot["attempted"])
    provider_attempt = slot.get("session", {}).get("attempted")
    if isinstance(provider_attempt, bool):
        return int(provider_attempt)
    if slot.get("session") or slot.get("checks"):
        return 1
    if not slot or slot.get("reason") == "not attempted":
        return 0
    return None


def suggestions(ticket: str, checks: dict[str, str], after: dict[str, Any]) -> list[str]:
    hints = []
    if ticket.startswith("lookup-"):
        for fact, observation in (("owner", "owner_observation"), ("applications", "application_observations")):
            if checks.get(fact) != "fail":
                continue
            if checks.get(observation) == "pass":
                hints.append(f"The {fact} source was received. Inspect how the final handover interpreted that record.")
            elif checks.get(observation) == "fail":
                hints.append(
                    f"Inspect discovery through the service index and dependency cards for the missing {fact}."
                )
            else:
                hints.append(
                    f"Check source delivery before attributing the incorrect {fact} to discovery or interpretation."
                )
        if not hints and any(checks.get(name) == "fail" for name in ("owner_citation", "application_citations")):
            hints.append("Check which documented relationship or ownership assignment supports each reported source.")
    elif ticket == "job-report-followup":
        if ticket_verdict("job-report", after.get("job-report", {}).get("checks", [])) == "pass" and any(
            key.startswith("v2-") and value == "fail" for key, value in checks.items()
        ):
            hints.append(
                "The first CLI worked. Inspect current-format compatibility in the follow-up patch with the downstream consumer."
            )
        if any(key.startswith("v1-") and value == "fail" for key, value in checks.items()):
            hints.append(
                "Check archive version detection and the mapping from an error outcome to the existing report."
            )
    elif ticket == "worker":
        if any(key.endswith(".capacity") and value == "fail" for key, value in checks.items()):
            hints.append(
                "Trace the effective worker limit from deployment configuration to the measured in-flight deliveries."
            )
        if any(key.endswith(".delivery") and value == "fail" for key, value in checks.items()):
            hints.append("Inspect job completion, receipt order and the existing direct caller in the worker patch.")
        if any(key.endswith(".readiness") and value == "fail" for key, value in checks.items()):
            hints.append("Compare the capacity reported to operators with the setting actually used by the worker.")
    elif ticket == "job-report" and "fail" in checks.values():
        hints.append("Inspect the reporter's exit status, filtering and job order through the downstream consumer.")
    return hints


def compare(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    _validate(before)
    _validate(after)
    first, second = before["profile"], after["profile"]
    if first != second:
        keys = sorted(
            k for k in first.keys() | second.keys() if k not in first or k not in second or first[k] != second[k]
        )
        raise ValueError(f"comparison conditions differ: {', '.join(keys)}")
    rows = {}
    improved, regressed, incomplete = [], [], []
    for ticket in dict.fromkeys([*before["tickets"], *after["tickets"]]):
        sides = {label: run["tickets"].get(ticket, {}) for label, run in (("before", before), ("after", after))}
        status = {label: ticket_verdict(ticket, slot.get("checks", [])) for label, slot in sides.items()}
        attempts = {label: _attempt(slot) for label, slot in sides.items()}
        checks = {label: {c["name"]: c for c in slot.get("checks", [])} for label, slot in sides.items()}
        if "unmeasured" in status.values():
            incomplete.append(ticket)
        details = {}
        for name in sorted(_required_checks(ticket)):
            pair = [index.get(name, {}).get("status", "unmeasured") for index in checks.values()]
            if pair != ["pass", "pass"]:
                details[name] = {
                    "before": pair[0],
                    "after": pair[1],
                    "evidence": [index.get(name, {}).get("detail") for index in checks.values()],
                }
            if pair == ["fail", "pass"]:
                improved.append(f"{ticket}/{name}")
            elif pair == ["pass", "fail"]:
                regressed.append(f"{ticket}/{name}")
            elif "unmeasured" in pair:
                incomplete.append(f"{ticket}/{name}")
        rows[ticket] = {
            **status,
            "checks": details,
            "attempts": {**attempts, "matched": all(a == 1 for a in attempts.values())},
            "measurements": {
                label: {
                    k: v
                    for k, v in slot.get("session", {}).items()
                    if k in ("seconds", "reported_usd", "usage", "turns") and v is not None
                }
                for label, slot in sides.items()
            },
            "reasons": {label: slot["reason"] for label, slot in sides.items() if "reason" in slot},
            "interventions": {
                label: {"recorded": len(slot.get("interventions", [])), "notes": slot.get("interventions", [])}
                for label, slot in sides.items()
            },
            "suggestions": suggestions(ticket, {k: c["status"] for k, c in checks["after"].items()}, after["tickets"]),
        }
    identity = (
        "served_guidance_sha256"
        if before["profile"]["host"] == "OpenAI Responses API coding artifact"
        else "plugin_source_sha256"
    )
    if not all(_text(run["plugin"].get(identity)) for run in (before, after)):
        raise ValueError("missing measured guidance identity")
    same = before["plugin"][identity] == after["plugin"][identity]
    if same:
        advice = "Both runs received the same fleet guidance. Matched observations describe repeatability."
    elif incomplete:
        advice = "The comparison is incomplete. Inspect the missing measurements and observed changes before deciding."
    elif regressed:
        advice = "Review the regressed behaviors and their artifacts before keeping the revision."
    elif improved:
        advice = (
            "The candidate improved on these tickets. Confirm the difference on an independent task before keeping it."
        )
    else:
        advice = (
            "The measured outcomes are unchanged. Review the reported time, cost and other uses of the instruction."
        )
    return {
        "recommendation": advice,
        "improvements": [] if same or incomplete else improved,
        "regressions": [] if same else regressed,
        "unmeasured": incomplete,
        "tickets": rows,
    }
