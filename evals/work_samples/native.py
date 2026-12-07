"""Run one fresh, restricted Claude session and retain evidence of what it received."""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import Any

import clean_room
from probe.constants import requested_tool_name

MAX_TURNS = 24
TIMEOUT_SECONDS = 360
READ_TOOLS = ("Read", "Glob", "Grep", "Skill", "Task")
EDIT_TOOLS = (*READ_TOOLS, "Edit", "Write")


@dataclass
class Session:
    evidence: dict[str, Any]
    answer: str = ""
    reads: dict[str, str] | None = None
    partial_reads: bool = False
    problem: str | None = None
    stop: bool = False


def observed_reads(path: Path, workspace: Path) -> tuple[dict[str, str], bool]:
    """Match actual Read returns by call ID and parent. Other retrieval may be unattributable."""
    calls: dict[tuple[str, str], str] = {}
    reads: dict[str, str] = {}
    partial = False
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            parent = event.get("parent_tool_use_id") or ""
            for block in (event.get("message") or {}).get("content", []):
                if not isinstance(block, dict):
                    continue
                if event.get("type") == "assistant" and block.get("type") == "tool_use":
                    name = block.get("name")
                    if name in {"Grep", "Agent", "Task"}:
                        # Grep and helper returns may contain file contents without per-file receipts.
                        partial = True
                    if name == "Read":
                        file_path = (block.get("input") or {}).get("file_path")
                        if isinstance(file_path, str):
                            file = (workspace / file_path).resolve()
                            if file.is_relative_to(workspace):
                                calls[(parent, block["id"])] = file.relative_to(workspace).as_posix()
                elif event.get("type") == "user" and block.get("type") == "tool_result":
                    use_id = block.get("tool_use_id")
                    if not isinstance(use_id, str):
                        partial = True
                        continue
                    file_name = calls.pop((parent, use_id), None)
                    if file_name is None or block.get("is_error"):
                        continue
                    content = block.get("content")
                    if isinstance(content, list):
                        content = "\n".join(
                            b["text"] for b in content if isinstance(b, dict) and isinstance(b.get("text"), str)
                        )
                    if isinstance(content, str) and content:
                        # Claude numbers returned lines. Preserve just what was delivered, including partial reads.
                        lines = [re.sub(r"^\s*\d+(?:\t|→)", "", line) for line in content.splitlines()]
                        chunk = "\n".join(lines)
                        if file_name in reads:
                            chunk = reads[file_name] + "\n<next read>\n" + chunk
                        reads[file_name] = chunk
                    else:
                        partial = True
    return reads, partial or bool(calls)


def run_ticket(
    workspace: Path, plugin: Path, prompt: str, model: str, cap: float, output: Path, *, coding: bool, auth: str
) -> Session:
    from probe import invocation, tracing  # noqa: PLC0415 -- offline samples do not require probe dependencies

    tools = EDIT_TOOLS if coding else READ_TOOLS
    agent = "save-toolkit:software-engineer" if coding else None
    if coding and not (plugin / "agents" / "software-engineer.md").is_file():
        return Session({}, problem="the selected fleet has no software-engineer role")
    command = invocation.build_command(
        "claude", plugin, agent, prompt, model, tools, max_turns=MAX_TURNS, max_invocation_usd=cap
    )
    command.append("--restricted")
    if not coding:
        command.extend(["--allowedTools", ",".join(tools), "--permission-mode", "dontAsk"])
    trace_path = output / "trace.jsonl"
    started = monotonic()
    evidence: dict[str, Any] = {"requested_agent": agent, "requested_tools": list(tools)}
    if auth == "api-key":
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise clean_room.AuthUnavailable("ANTHROPIC_API_KEY is unavailable to the pilot process")
        if os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            raise clean_room.AuthUnavailable("ANTHROPIC_AUTH_TOKEN would override the requested direct API key")
    elif auth != "subscription":
        raise ValueError("select an explicit Claude authentication mode")
    with (
        clean_room.clean_env(subscriber_only=auth == "subscription") as env,
        trace_path.open("x", encoding="utf-8") as stdout,
        (output / "stderr.txt").open("x", encoding="utf-8") as stderr,
    ):
        try:
            code = invocation.run_cli(
                command, cwd=str(workspace), env=env, stdout=stdout, stderr=stderr, timeout=TIMEOUT_SECONDS
            )
        except subprocess.TimeoutExpired:
            return Session(dict(evidence, seconds=round(monotonic() - started, 2)), problem="CLI timed out")
    trace = tracing.parse_trace(trace_path)
    evidence.update(
        seconds=round(monotonic() - started, 2),
        exit_code=code,
        session_id=trace.session_id,
        models=trace.main_models,
        turns=trace.num_turns,
        reported_usd=trace.total_cost_usd,
        skills=trace.skills,
        helpers=trace.agents,
        tool_counts=trace.tool_counts,
        denials=trace.denials,
    )
    if code or trace.result_is_error or trace.result_subtype != "success" or not trace.tool_counts_complete:
        stop = clean_room.is_auth_failure(trace.result_text, code) or trace.result_subtype == "error_during_execution"
        return Session(
            evidence,
            problem=f"CLI exit {code}, result {trace.result_subtype or 'missing'}; see private trace",
            stop=stop,
        )
    # Both spellings of the dispatch tool are used by native hosts.
    trace.advertised_tools = [requested_tool_name(name) for name in trace.advertised_tools]
    problem = (
        invocation.plugin_identity_problem(trace, plugin)
        or invocation.runtime_boundary_problem(trace, tools)
        or invocation.read_boundary_problem(trace, (workspace, plugin))
    )
    if trace.main_models != [model]:
        problem = problem or f"could not verify the selected main model ({trace.main_models})"
    if not trace.session_id or set(trace.init_session_ids) != {trace.session_id}:
        problem = problem or "session identity differs between startup and result"
    unexpected = {requested_tool_name(t) for t in trace.tool_counts} - set(tools)
    if unexpected:
        problem = problem or f"observed out-of-profile tool use: {sorted(unexpected)}"
    if any(requested_tool_name(name) in tools for name in trace.denials):
        problem = problem or "the host denied a tool granted by this profile"
    if trace.foreign_skills:
        problem = problem or "unexpected account skills were available"
    if problem:
        return Session(evidence, problem=problem)
    reads, partial = observed_reads(trace_path, workspace) if not coding else ({}, False)
    return Session(evidence, trace.result_text, reads, partial)
