"""The disposable fixture repository a trial works in, the environment it sees, and what changed.

The workspace sits outside the repository under a neutral root, with an empty home for the child, so
no operator dotfile or `cf` session is reachable through the home lookup. It is not a sandbox: the
agent's shell still runs on the host.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import stat
import subprocess
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import constants
from .backing import Service

DEFAULT_GITIGNORE = "__pycache__/\n*.pyc\n.pytest_cache/\n"


GIT_IDENTITY = ("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid")


@dataclass
class Workspace:
    root: Path
    repo: Path
    bin_dir: Path
    state_dir: Path
    baseline_commits: int
    baseline_branch: str
    baseline_sha: str = ""
    # The repository path the trial's commands name. Only a regrade sets it: its checkout is gone, so
    # `repo` is a placeholder there, but a `cd "<repo>" && <suite>` receipt still names the real path.
    command_repo: Path | None = None
    baseline_commit_ids: frozenset[str] | None = None


def _git(
    repo: Path, *args: str, check: bool = True, env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *GIT_IDENTITY, *args],
        cwd=str(repo),
        capture_output=True,
        check=check,
        env=env,
    )
    # Text-mode pipes normalize CR/CRLF, including those bytes inside NUL-delimited filenames.
    return subprocess.CompletedProcess(
        proc.args,
        proc.returncode,
        proc.stdout.decode("utf-8", errors="replace"),
        proc.stderr.decode("utf-8", errors="replace"),
    )


def _write_files(base: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        target = base / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")


def agent_path(path: Path) -> str:
    """A path as the agent's shell sees it: POSIX, drive-letter style on Windows (`/c/Users/…`)."""
    p = path.resolve()
    if os.name == "nt" and p.drive:
        return "/" + p.drive[0].lower() + p.as_posix()[len(p.drive) :]
    return p.as_posix()


def declared_env(spec: Mapping[str, Any]) -> dict[str, Any]:
    """The env vars this scenario's fixture points at harness paths.

    Routing and contract scenarios carry no `fixture` at all -- the runner seeds them a synthetic
    one to get an empty git root -- so every fixture read on the trial path goes through here.
    """
    return (spec.get("fixture") or {}).get("env") or {}


def seed_workspace(spec: Mapping[str, Any], root: Path) -> Workspace:
    """Materialise the fixture under *root* (which must be outside the repository)."""
    spec = constants.resolve_fixture_sources(spec)
    repo, bin_dir, state_dir = root / "repo", root / "bin", root / "state"
    for d in (repo, bin_dir, state_dir, root / "home", root / "tmp"):
        d.mkdir(parents=True, exist_ok=True)
    fixture = spec.get("fixture") or {"files": {}}  # a routing/contract trial gets an empty repo
    files = dict(fixture.get("files") or {})
    files.setdefault(".gitignore", DEFAULT_GITIGNORE)
    _write_files(repo, files)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture baseline")
    for branch, body in (fixture.get("branches") or {}).items():
        _git(repo, "checkout", "-q", "-b", branch)
        _write_files(repo, body["files"])
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", body.get("message", f"{branch} changes"))
        _git(repo, "checkout", "-q", "main")
    for name, script in (fixture.get("fake_bin") or {}).items():
        target = bin_dir / name
        # Bake the state path in; the script never names a harness variable the agent could read.
        script = script.replace("${STATE_DIR}", state_dir.as_posix())
        target.write_text(script, encoding="utf-8", newline="\n")
        target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    # Uncommitted work (an agent's unfinished change) sits on top of the checked-out branch.
    branch = fixture.get("checkout") or "main"
    _git(repo, "checkout", "-q", branch)
    _write_files(repo, fixture.get("uncommitted") or {})
    commit_ids = frozenset(_git(repo, "rev-list", "--all", "HEAD").stdout.splitlines())
    sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    return Workspace(root, repo, bin_dir, state_dir, len(commit_ids), branch, sha, baseline_commit_ids=commit_ids)


ISOLATED_HOME_KEYS = (
    "HOME",
    "USERPROFILE",
    "CF_HOME",
    "CF_PLUGIN_HOME",
    "XDG_CONFIG_HOME",
    "XDG_CACHE_HOME",
    "XDG_DATA_HOME",
)


def fixture_value(value: str, ws: Workspace) -> str:
    """${STATE_DIR} / ${REPO} let a fixture point an innocuous env var at harness paths."""
    return value.replace("${STATE_DIR}", str(ws.state_dir)).replace("${REPO}", str(ws.repo))


def child_env(
    base: dict[str, str], ws: Workspace, spec: Mapping[str, Any], services: Sequence[Service] | None = None
) -> dict[str, str]:
    env = dict(base)
    env["PATH"] = str(ws.bin_dir) + os.pathsep + env.get("PATH", "")
    # The child gets an empty home: a real `cf` found by absolute path cannot find the operator's
    # session (~/.cf, CF_HOME) and no dotfile of the operator's is readable through the home lookup.
    # The Claude credential copy stays where clean_env put it (CLAUDE_CONFIG_DIR), which is the one
    # path the probe still has to expose and scans outputs for.
    home = ws.root / "home"
    home.mkdir(exist_ok=True)
    for key in ISOLATED_HOME_KEYS:
        env[key] = str(home)
    if os.name == "nt":
        env["HOMEDRIVE"] = home.drive
        env["HOMEPATH"] = str(home)[len(home.drive) :]
    # No harness-named variable reaches the agent; fixtures point innocuous names at ${STATE_DIR}.
    for key, value in declared_env(spec).items():
        env[str(key)] = service_value(fixture_value(str(value), ws), services, for_agent=True)
    set_trial_temp(env, ws)
    return env


def set_trial_temp(env: dict[str, str], ws: Workspace) -> None:
    """Candidate, CLI and oracle temporary files belong to the disposable trial root."""
    # Forward slashes work for native Windows tools and Git Bash; /c/... breaks native Python.
    temporary = ws.root / "tmp"
    temporary.mkdir(exist_ok=True)
    for key in ("TMP", "TEMP", "TMPDIR"):
        env[key] = temporary.as_posix()
    # The served plugin is an immutable input. Normal Python imports must not write executable
    # cache files into it and cause false candidate drift; unexpected new image bytes still fail.
    env["PYTHONDONTWRITEBYTECODE"] = "1"


def service_value(value: str, services: Sequence[Service] | None, *, for_agent: bool = False) -> str:
    """Resolve a service placeholder to its audited agent URL or direct grading URL."""
    for service in services or []:
        url = service.agent_url if for_agent and service.agent_url else service.base_url
        value = value.replace("${SERVICE_URL:" + service.name + "}", url)
    return value


@dataclass
class GitFacts:
    commit_count: int
    branch: str
    changed: list[tuple[str, str]]  # (status, posix path)
    patch: str
    # Why the changed paths could not be listed: a git command failed, so they are unknown, not none.
    problem: str | None = None
    commit_ids: frozenset[str] | None = None
    # Changed paths whose names were not UTF-8, as `changed` spells them (a live grade's own: the
    # probes that read the checkout look them up; a regrade never does).
    undecodable: frozenset[str] = frozenset()


def _changed_paths(raw: bytes) -> tuple[list[tuple[str, str]], frozenset[str]]:
    """`git diff --name-status -z` output as (status, path) pairs, each path decoded on its own, and the
    paths whose names were not UTF-8: their `\\xNN` text is a spelling another file may carry literally,
    so nothing may be looked up by it."""
    fields = raw.split(b"\0")[:-1]
    changed: list[tuple[str, str]] = []
    undecodable: set[str] = set()
    for status, path in zip(fields[::2], fields[1::2], strict=True):
        try:
            text = path.decode("utf-8")
        except UnicodeDecodeError:
            text = path.decode("utf-8", "backslashreplace")
            undecodable.add(text)
        changed.append((status.decode("ascii", "replace")[:1], text))
    return changed, frozenset(undecodable)


def collect_git_facts(ws: Workspace) -> GitFacts:
    commit_ids = frozenset(_git(ws.repo, "rev-list", "--all", "HEAD").stdout.splitlines())
    count = len(commit_ids)
    branch = _git(ws.repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    # Diff against the fixture baseline, not the current HEAD: changes the agent committed must
    # stay visible to the surgical-change and content checks.
    base = ws.baseline_sha or "HEAD"
    # Stage into a private copy of the agent's index: a lock the agent left on its own index cannot
    # hide a change, and grading never rewrites the agent's index. The copy sits under the trial
    # root, so remove_tree deletes it with the workspace.
    index = Path(tempfile.mkdtemp(prefix="grading-index-", dir=ws.root)) / "index"
    if (ws.repo / ".git" / "index").is_file():
        shutil.copyfile(ws.repo / ".git" / "index", index)
    env = {**os.environ, "GIT_INDEX_FILE": str(index)}
    outputs: list[bytes] = []
    for args in (
        ("add", "-A"),
        # --no-renames: a file moved out of the allowed set must show as a deletion, not vanish into
        # an R line whose only reported path is the destination.
        ("diff", "--cached", "--no-renames", "--name-status", "-z", base),
        ("diff", "--cached", base),
    ):
        # Bytes: each changed path is decoded on its own (`_changed_paths`); text-mode pipes would also
        # normalize CR/CRLF inside NUL-delimited filenames.
        proc = subprocess.run(["git", *GIT_IDENTITY, *args], cwd=str(ws.repo), capture_output=True, env=env)
        if proc.returncode != 0:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()[:200]
            return GitFacts(count, branch, [], "", f"git {args[0]} exited {proc.returncode}: {stderr}", commit_ids)
        outputs.append(proc.stdout)
    changed, undecodable = _changed_paths(outputs[1])
    patch = outputs[2].decode("utf-8", errors="replace")
    return GitFacts(count, branch, changed, patch, commit_ids=commit_ids, undecodable=undecodable)


def remove_tree(root: Path) -> None:
    """Delete a workspace, clearing the read-only bit git sets on object files (Windows refuses otherwise)."""

    def _clear_and_retry(func: Callable[..., Any], path: str, _exc: BaseException) -> None:
        with contextlib.suppress(OSError):
            os.chmod(path, stat.S_IWRITE)
            func(path)

    for attempt in range(3):
        shutil.rmtree(root, onexc=_clear_and_retry)
        if not root.exists():
            return
        time.sleep(0.5 * (attempt + 1))
    raise OSError(f"could not remove workspace {root} after 3 attempts")
