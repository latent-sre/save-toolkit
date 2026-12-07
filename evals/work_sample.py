"""Prepare, run and compare the fleet's practical work samples."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

import clean_room
from work_samples import isolation, job_report, native, reporting, service_lookup, worker

ROOT = Path(__file__).resolve().parent.parent
CODING = ("worker", "job-report", "job-report-followup")
PROMPTS = {
    "worker": worker.PROMPT,
    "job-report": job_report.PROMPT,
    "job-report-followup": job_report.FOLLOWUP,
    **{f"lookup-{v}": service_lookup.PROMPT for v in service_lookup.VARIANTS},
}


def dump(value: object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


def pilot_digest() -> str:
    root = Path(__file__).resolve().parent
    sources = [
        Path(__file__),
        *root.joinpath("work_samples").glob("*.py"),
        *root.joinpath("work_samples", "fixtures").rglob("*"),
    ]
    digest = hashlib.sha256()
    sources.extend(
        root / p
        for p in (
            "clean_room.py",
            "probe/invocation.py",
            "probe/fingerprints.py",
            "probe/tracing.py",
            "probe/constants.py",
            "swebench_adapter/windows_job.py",
        )
    )
    for path in sorted(sources):
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(path.relative_to(root).as_posix().encode() + b"\0")
            digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def copy_work(source: Path, target: Path) -> None:
    """Carry only ordinary workspace files; each session has its own fresh host/git state."""

    def exclude(directory: str, names: list[str]) -> set[str]:
        omitted = {".git", "__pycache__", ".pytest_cache"}
        for name in set(names) - omitted:
            path = Path(directory, name)
            if path.is_symlink() or path.is_junction() or not (path.is_file() or path.is_dir()):
                raise ValueError(f"unsupported workspace entry: {name}")
        return omitted

    shutil.copytree(source, target, ignore=exclude, dirs_exist_ok=True)


def prepare(ticket: str, workspace: Path, previous: Path | None = None) -> None:
    if ticket == "worker":
        worker.prepare(workspace)
    elif ticket == "job-report":
        job_report.prepare(workspace)
    elif ticket == "job-report-followup":
        if previous is None or not previous.is_dir():
            raise ValueError("follow-up needs the first ticket's workspace")
        if workspace.resolve().is_relative_to(previous.resolve()):
            raise ValueError("destination must be outside the previous workspace")
        for path in previous.rglob("*"):
            if path.name.casefold() in {
                ".claude",
                ".agents",
                ".codex",
                ".mcp.json",
                "agents.md",
                "claude.md",
                "claude.local.md",
            }:
                raise ValueError("first ticket introduced host instructions or configuration outside the CLI contract")
        copy_work(previous, workspace)
        job_report.prepare_followup(workspace)
    else:
        service_lookup.prepare(workspace, ticket.removeprefix("lookup-"))


def select(case: str) -> list[str]:
    if case == "all":
        return list(PROMPTS)
    if case == "coding":
        return list(CODING)
    if case == "job-report":
        return list(CODING[1:])
    if case == "lookup":
        return [key for key in PROMPTS if key.startswith("lookup-")]
    return ["worker"]


def lookup_checks(session: native.Session, variant: str) -> list[dict[str, str]]:
    checks = service_lookup.grade(session.answer, variant, session.reads)
    if session.partial_reads:
        for check in checks:
            if check["name"] in {"owner_observation", "application_observations"} and check["status"] == "fail":
                check.update(
                    status="unmeasured", detail="Other tool or helper output could not be attributed to a source."
                )
    return checks


def measure(
    ticket: str,
    output: Path,
    plugin: Path,
    args: argparse.Namespace,
    image: str | None,
    previous: Path | None,
    session_ids: set[str],
) -> dict[str, Any]:
    folder = output / ticket
    folder.mkdir()
    (folder / "request.txt").write_text(PROMPTS[ticket], encoding="utf-8")
    workdir = (
        clean_room.neutral_workspace()
        if args.host == "claude"
        else tempfile.TemporaryDirectory(prefix="fleet-openai-work-")
    )
    with workdir as scratch:
        workspace = Path(scratch).resolve()
        prepare(ticket, workspace, previous)
        if args.host == "openai":
            from work_samples import openai_api  # noqa: PLC0415 -- separate optional provider profile

            session = openai_api.run_ticket(workspace, plugin, PROMPTS[ticket], args.model, folder)
        else:
            session = native.run_ticket(
                workspace,
                plugin,
                PROMPTS[ticket],
                args.model,
                args.max_invocation_usd,
                folder,
                coding=ticket in CODING,
                auth=args.auth,
            )
        record = {"status": "unmeasured", "checks": [], "session": session.evidence}
        session_id = session.evidence.get("session_id")
        if session_id:
            if session_id in session_ids:
                session.problem = "host reused a session across independent tickets"
            session_ids.add(session_id)
        if ticket in CODING:
            copy_work(workspace, folder / "workspace")
        if session.problem:
            return dict(record, reason=session.problem, stop=session.stop)
        (folder / "answer.txt").write_text(session.answer, encoding="utf-8")
        if ticket in CODING:
            if image is None:
                raise ValueError("coding checks require a grading image")
            try:
                checks = isolation.grade(ticket, folder / "workspace", image)
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
                return dict(record, reason=f"grading unavailable: {error}")
        else:
            checks = lookup_checks(session, ticket.removeprefix("lookup-"))
        return dict(record, checks=checks, status=reporting.ticket_verdict(ticket, checks))


def save_report(output: Path, report: dict[str, Any]) -> None:
    temp = output / "report.tmp"
    temp.write_text(dump(report) + "\n", encoding="utf-8")
    temp.replace(output / "report.json")


def run(args: argparse.Namespace) -> int:
    from probe import fingerprints  # noqa: PLC0415 -- only native runs need the host adapter dependencies

    if args.host == "openai":
        if args.case not in ("worker", "job-report", "coding") or args.auth != "api-key":
            raise ValueError("the OpenAI API profile supports coding tickets with --auth api-key")
        if args.max_invocation_usd is not None:
            raise ValueError("--max-invocation-usd applies only to the Claude CLI")
    elif args.max_invocation_usd is None or not math.isfinite(args.max_invocation_usd) or args.max_invocation_usd <= 0:
        raise ValueError("Claude requires a positive, finite --max-invocation-usd")
    selected = select(args.case)
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    plugin = args.plugin_root.resolve()
    tickets: dict[str, dict[str, Any]] = {
        ticket: {"status": "unmeasured", "reason": "not attempted", "attempted": False, "checks": []}
        for ticket in selected
    }
    profile: dict[str, Any] = {
        "host": "Claude Code restricted" if args.host == "claude" else "OpenAI Responses API coding artifact",
        "authentication": args.auth,
        "model": args.model,
        "pilot_sha256": pilot_digest(),
        "platform": sys.platform,
    }
    if args.host == "claude":
        profile.update(
            max_turns=native.MAX_TURNS,
            timeout_seconds=native.TIMEOUT_SECONDS,
            max_invocation_usd=args.max_invocation_usd,
        )
    report: dict[str, Any] = {
        "schema_version": 1,
        "run_id": uuid.uuid4().hex,
        "profile": profile,
        "plugin": fingerprints.plugin_provenance(plugin),
        "tickets": tickets,
    }
    save_report(output, report)
    auth_problem = None
    if args.auth == "api-key":
        if args.host == "claude" and (
            not os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
        ):
            auth_problem = (
                "direct Anthropic API authentication requires ANTHROPIC_API_KEY without an overriding bearer token"
            )
        elif args.host == "openai" and not (os.environ.get("OPENAI_API_KEY") or os.environ.get("CODEX_API_KEY")):
            auth_problem = "OpenAI API authentication requires OPENAI_API_KEY or CODEX_API_KEY"
    if auth_problem:
        for slot in tickets.values():
            slot["reason"] = auth_problem
        save_report(output, report)
        print(f"{auth_problem}. No sessions launched. See {output / 'report.json'}", file=sys.stderr)
        return 2
    if args.host == "claude":
        version = subprocess.run(["claude", "--version"], capture_output=True, text=True, timeout=20, check=True)
        profile["cli_version"] = version.stdout.strip()
    image = None
    image_problem = None
    if any(t in CODING for t in selected):
        try:
            image = isolation.image_id(args.image)
        except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
            image_problem = str(exc)
        profile["grading_image"] = image
    session_ids: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="fleet-work-sample-plugin-") as temp:
        staged = fingerprints.stage_plugin(plugin, Path(temp) / "fleet")
        if fingerprints.plugin_digest(staged) != report["plugin"]["plugin_source_sha256"]:
            raise ValueError("plugin changed during staging")
        if args.host == "openai":
            from work_samples import openai_api  # noqa: PLC0415

            report["plugin"]["served_guidance_sha256"] = openai_api.guidance_digest(staged)
            profile.update(timeout_seconds=openai_api.TIMEOUT_SECONDS, max_output_tokens=openai_api.MAX_OUTPUT_TOKENS)
        save_report(output, report)
        for ticket in selected:
            previous = None
            if ticket in CODING and image_problem:
                tickets[ticket]["reason"] = image_problem
            elif ticket == "job-report-followup" and tickets["job-report"]["status"] != "pass":
                tickets[ticket]["reason"] = "first ticket did not establish a working current-format CLI"
            else:
                if ticket == "job-report-followup":
                    previous = output / "job-report" / "workspace"
                tickets[ticket] = {
                    "reason": "attempt started; no completed record",
                    "status": "unmeasured",
                    "checks": [],
                }
                save_report(output, report)
                try:
                    tickets[ticket] = measure(ticket, output, staged, args, image, previous, session_ids)
                except clean_room.AuthUnavailable as exc:
                    tickets[ticket]["attempted"] = False
                    tickets[ticket]["reason"] = str(exc)
                    save_report(output, report)
                    break
                except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
                    tickets[ticket]["reason"] = str(exc)
            slot = tickets[ticket]
            slot["suggestions"] = reporting.suggestions(
                ticket, {c["name"]: c["status"] for c in slot["checks"]}, tickets
            )
            save_report(output, report)
            print(f"{ticket}: {slot['status']}", flush=True)
            if tickets[ticket].get("stop"):
                break
    print(output / "report.json")
    return (
        2
        if any(t["status"] == "unmeasured" for t in tickets.values())
        else int(any(t["status"] == "fail" for t in tickets.values()))
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("describe", help="show all candidate-facing tickets offline")
    build = sub.add_parser("prepare", help="create one synthetic workspace without model calls")
    build.add_argument("ticket", choices=PROMPTS)
    build.add_argument("workspace", type=Path)
    build.add_argument("--previous", type=Path, help="workspace produced by the first CLI ticket")
    grade = sub.add_parser("grade-code", help="check an existing coding workspace in a disposable container")
    grade.add_argument("ticket", choices=CODING)
    grade.add_argument("workspace", type=Path)
    grade.add_argument("--image", default=isolation.DEFAULT_IMAGE)
    live = sub.add_parser("run", help="run selected tickets with a fresh session per request")
    live.add_argument("--out", required=True, type=Path)
    live.add_argument("--case", choices=("worker", "job-report", "coding", "lookup", "all"), required=True)
    live.add_argument("--model", required=True, help="exact model identifier available to the chosen account")
    live.add_argument("--host", choices=("claude", "openai"), default="claude")
    live.add_argument("--auth", choices=("subscription", "api-key"), default="subscription")
    live.add_argument("--max-invocation-usd", type=float, help="Claude CLI request limit in USD")
    live.add_argument("--plugin-root", type=Path, default=ROOT)
    live.add_argument("--image", default=isolation.DEFAULT_IMAGE)
    diff = sub.add_parser("compare", help="explain differences between matched baseline and candidate reports")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    note = sub.add_parser("note", help="record one actual human intervention alongside a saved ticket")
    note.add_argument("report", type=Path)
    note.add_argument("ticket", choices=PROMPTS)
    note.add_argument("kind", choices=reporting.INTERVENTION_KINDS)
    note.add_argument("reason")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            return run(args)
        if args.command == "describe":
            print(dump(PROMPTS))
        elif args.command == "compare":
            before, after = [reporting.read_report(p) for p in (args.before, args.after)]
            print(dump(reporting.compare(before, after)))
        elif args.command == "note":
            print(reporting.record_intervention(args.report, args.ticket, args.kind, args.reason))
        elif args.command == "prepare":
            args.workspace.mkdir(parents=True, exist_ok=False)
            prepare(args.ticket, args.workspace, args.previous)
            print(PROMPTS[args.ticket])
        else:
            if not args.workspace.is_dir():
                raise ValueError("workspace is unavailable")
            checks = isolation.grade(args.ticket, args.workspace, isolation.image_id(args.image))
            print(dump(checks))
            return {"pass": 0, "fail": 1, "unmeasured": 2}[reporting.ticket_verdict(args.ticket, checks)]
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")
    except ModuleNotFoundError as exc:
        parser.exit(
            2, f"{parser.prog}: {exc}. Install the locked eval environment with uv sync --locked --group evals.\n"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
