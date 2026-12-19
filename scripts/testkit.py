"""Helpers shared by the scripts/ test suites. Not a test module: pytest collects only test_*.py.

Plain functions rather than pytest fixtures, because most suites are unittest.TestCase classes that
also run directly (`python scripts/test_platform_adapters.py`), where fixtures do not exist. Nothing
here runs at import time; every xdist worker imports this module once per process.

Helpers that read Markdown are deliberately independent of the generator's and validator's own
parsers: checking a tool's output with that tool's parser would make the assertion circular.
"""

import importlib.util
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import ModuleType

_ROOT = Path(__file__).resolve().parents[1]

_GIT_FOR_WINDOWS = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Git"


def load_path(path: Path, name: str) -> ModuleType:
    """Import one source file as module `name`, registered in sys.modules while it executes.

    Registration is what `import` itself does; without it a dataclass or a pickled object defined in
    the file cannot find its module. A failed import leaves no half-initialized module behind.
    """
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path} as a module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def find_shell(name: str = "sh") -> str | None:
    """A POSIX `sh` or `bash` for this host's files.

    On Windows, Git for Windows' copy comes first, including where it sits off PATH, and the
    System32 `bash.exe` is refused: that one launches WSL, a different machine's view of the files.
    """
    if os.name != "nt":
        return shutil.which(name)
    for directory in ("bin", "usr/bin"):
        candidate = _GIT_FOR_WINDOWS / directory / f"{name}.exe"
        if candidate.is_file():
            return str(candidate)
    found = shutil.which(name)
    system = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32"
    if found and Path(found).parent.resolve() == system.resolve():
        return None
    return found


def require_shell(name: str = "sh") -> str:
    """The shell's path; skip a local run without one, but fail on CI, where a skip reads as green.

    Raises unittest.SkipTest, which both unittest and pytest report as a skip, so it serves
    TestCase methods and plain pytest functions alike.
    """
    found = find_shell(name)
    if found:
        return found
    if os.environ.get("CI"):
        raise AssertionError(f"CI has no `{name}`; this test's shell contract would be reported green unexercised")
    raise unittest.SkipTest(f"no `{name}` on this host")


def require_symlink(link: Path, target: Path, *, target_is_directory: bool = False) -> None:
    """Create a real link; expose a local Windows privilege gap as a skip, never a pass."""
    try:
        link.symlink_to(target, target_is_directory=target_is_directory)
    except OSError as error:
        if os.name == "nt" and getattr(error, "winerror", None) == 1314 and not os.environ.get("CI"):
            raise unittest.SkipTest("Windows symlink privilege unavailable; link control unverified") from error
        raise


def must_replace(text: str, old: str, new: str, count: int = 1) -> str:
    """`text.replace(old, new, count)` that fails when `old` is absent.

    A mutation that silently matches nothing leaves an acceptance test (`assertEqual([], failures)`)
    passing without having tested anything.
    """
    if old not in text:
        raise AssertionError(f"mutation target not found: {old!r}")
    return text.replace(old, new, count)


def frontmatter_block(text: str) -> str:
    """The raw text between a document's opening `---` fence and its closing `---` line."""
    found = re.match(r"---[ \t]*\n(.*?)^---[ \t]*$", text, re.DOTALL | re.MULTILINE)
    if found is None:
        raise AssertionError("document does not open with a closed `---` frontmatter block")
    return found.group(1)


# --- Guard ------------------------------------------------------------------------------------
# Every suite that classifies commands with scripts/readonly-guard.py runs it through these, the way
# the hook launches it: `python -I -S`, the PreToolUse payload on stdin. The exit codes are literals
# on purpose, never read from the guard: codes taken from the module under test would agree with
# whatever value it chose, and the hook launchers hard-code these three.

GUARD = _ROOT / "scripts" / "readonly-guard.py"
GUARD_ALLOW = 42
GUARD_DENY = 43
GUARD_INDETERMINATE = 44
SRE_ASSISTANT = "save-toolkit:sre-assistant"


def guard_payload(command: object, *, tool_name: str = "Bash", agent_type: str | None = SRE_ASSISTANT) -> str:
    """A PreToolUse payload from the guarded agent unless told otherwise.

    The guard no-ops unless `agent_type` names a lane it inspects, so a default without one would let
    a deny corpus pass while testing only the short-circuit. `agent_type=None` omits the key, which
    is what the main loop sends (absent, not null; probed on CLI 2.1.200) and what --copilot reads.
    """
    data: dict[str, object] = {"tool_name": tool_name, "tool_input": {"command": command}}
    if agent_type is not None:
        data["agent_type"] = agent_type
    return json.dumps(data)


def run_guard(
    payload: str, *, copilot: bool = False, copilot_agent: str | None = None
) -> subprocess.CompletedProcess[bytes]:
    """One guard run with `payload` on stdin, isolated as the hook runs it."""
    argv = [sys.executable, "-I", "-S", str(GUARD)]
    if copilot:
        argv.append("--copilot")
        if copilot_agent is not None:
            argv.extend(["--agent", copilot_agent])
    return subprocess.run(argv, input=payload.encode("utf-8"), capture_output=True, timeout=30, check=False)


def run_guard_batch(
    payloads: Iterable[str], *, copilot: bool = False, copilot_agent: str | None = None
) -> list[subprocess.CompletedProcess[bytes]]:
    """run_guard for each payload, overlapped, in payload order.

    The guard is a stateless stdin-to-verdict filter, so overlap changes nothing about any one run;
    it stops interpreter launches queuing behind each other.
    """
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lambda payload: run_guard(payload, copilot=copilot, copilot_agent=copilot_agent), payloads))


_GUARD_MODULE: ModuleType | None = None


def load_guard() -> ModuleType:
    """Import scripts/readonly-guard.py once per process for in-process classifier checks."""
    global _GUARD_MODULE
    if _GUARD_MODULE is None:
        _GUARD_MODULE = load_path(GUARD, "_readonly_guard_under_test")
    return _GUARD_MODULE


def decide_guard_payload(
    data: dict[str, object], *, copilot: bool = False, copilot_agent: str | None = None
) -> tuple[int, str]:
    """Run the guard's pure decision function in-process on an already-parsed JSON envelope."""
    code, stdout = load_guard().decide(data, copilot=copilot, copilot_agent=copilot_agent)
    return int(code), str(stdout)


def decide_guard(
    command: object,
    *,
    tool_name: str = "Bash",
    agent_type: str | None = SRE_ASSISTANT,
    copilot: bool = False,
    copilot_agent: str | None = None,
) -> tuple[int, str]:
    """Run the guard's pure decision function in-process without spawning Python."""
    data: dict[str, object] = {"tool_name": tool_name, "tool_input": {"command": command}}
    if agent_type is not None:
        data["agent_type"] = agent_type
    return decide_guard_payload(data, copilot=copilot, copilot_agent=copilot_agent)


def guard_result_decision(code: int, stdout: str, stderr: str = "") -> str:
    """'allow' or 'deny', failing unless the exit code and stdout agree.

    The hook takes the exit code as proof that this guard answered, not a stand-in that exits 0, so
    stdout and code must match on every call. Any other exit, 44 included, is not a decision and
    fails here; a test expecting indeterminate asserts the code itself.
    """
    out = stdout.strip()
    if code == GUARD_ALLOW:
        if out:
            raise AssertionError(f"exit {GUARD_ALLOW} (allow) but stdout was not empty: {out!r}")
        return "allow"
    if code == GUARD_DENY:
        verdict = json.loads(out)["hookSpecificOutput"]["permissionDecision"]
        if verdict != "deny":
            raise AssertionError(f"exit {GUARD_DENY} (deny) but stdout said {verdict!r}")
        return "deny"
    raise AssertionError(
        f"guard exited {code}, expected {GUARD_ALLOW} (allow) or {GUARD_DENY} (deny); "
        f"stdout={out!r} stderr={stderr[:300]!r}"
    )


def guard_decision(proc: subprocess.CompletedProcess[bytes]) -> str:
    """'allow' or 'deny' for a completed guard subprocess."""
    return guard_result_decision(
        proc.returncode, proc.stdout.decode("utf-8"), proc.stderr.decode("utf-8", "replace")
    )


def assert_guard_decisions(
    test: unittest.TestCase,
    expected: str,
    commands: Iterable[object],
    *,
    tool_names: Iterable[str] = ("Bash",),
    agent_types: Iterable[str | None] = (SRE_ASSISTANT,),
    copilot: bool = False,
    copilot_agent: str | None = None,
    reason: str | None = None,
) -> None:
    """Assert `expected` for every command in every tool and agent context, in-process.

    Each case is its own subTest. `reason`, when given, must appear in every answer's stdout.
    """
    for tool, agent, command in itertools.product(tool_names, agent_types, commands):
        with test.subTest(tool_name=tool, agent_type=agent, command=command):
            code, stdout = decide_guard(
                command, tool_name=tool, agent_type=agent, copilot=copilot, copilot_agent=copilot_agent
            )
            test.assertEqual(expected, guard_result_decision(code, stdout))
            if reason is not None:
                test.assertIn(reason, stdout)
