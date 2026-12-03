"""Where the runner's inputs live, and the tool inventories a trial is measured against."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path, PureWindowsPath
from typing import Any

PACKAGE_DIR = Path(__file__).resolve().parent
EVALS_DIR = PACKAGE_DIR.parent
ROOT = EVALS_DIR.parent
SCENARIO_DIR = ROOT / "evals" / "build-scenarios"
ORACLE_DIR = (ROOT / "evals" / "oracles").resolve()
CONTRACT_SCENARIO_DIR = ROOT / "evals" / "scenarios"


def stays_inside(relative: str) -> bool:
    """Whether a path a scenario names stays inside the folder it is relative to: not absolute, and
    no `..` part. Fixture files, references and probe-owned writes all name repository paths."""
    path = Path(relative)
    return not path.is_absolute() and ".." not in path.parts


def oracle_source(relative: object) -> Path | None:
    """The oracle file a check's `writes_from` names, or None unless it is a file under evals/oracles/."""
    source = (ROOT / str(relative)).resolve()
    return source if source.is_file() and ORACLE_DIR in source.parents else None


def resolve_fixture_sources(spec: Mapping[str, Any]) -> Mapping[str, Any]:
    """Expand reusable UTF-8 files into the fixture the agent sees and the case digest measures."""
    fixture = spec.get("fixture")
    if not isinstance(fixture, dict) or "files_from" not in fixture:
        return spec
    inline = fixture.get("files", {})
    sources = fixture["files_from"]
    if not isinstance(inline, dict) or not isinstance(sources, dict):
        raise ValueError("fixture.files and fixture.files_from must be mappings")
    files = dict(inline)
    destinations = {PureWindowsPath(name) for name in files if isinstance(name, str)}
    for name, relative in sources.items():
        if not isinstance(name, str) or not isinstance(relative, str) or not relative:
            raise ValueError("fixture.files_from must map workspace filenames to reviewed source paths")
        destination = PureWindowsPath(name)
        if not destination.name or destination.anchor or ".." in destination.parts or not stays_inside(name):
            raise ValueError(f"fixture.files_from destination {name!r} must be a relative filename inside the repo")
        if any(
            destination == other or destination in other.parents or other in destination.parents
            for other in destinations
        ):
            raise ValueError(f"fixture.files_from destination {name!r} conflicts with another fixture file")
        source = oracle_source(relative)
        if source is None:
            raise ValueError(f"fixture.files_from source {relative!r} is not a file under evals/oracles/")
        try:
            files[name] = source.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ValueError(f"fixture.files_from source {relative!r} could not be read as UTF-8") from exc
        destinations.add(destination)
    effective = dict(fixture)
    del effective["files_from"]
    effective["files"] = files
    return {**spec, "fixture": effective}


# The measured plugin's name: the namespace its skills and agents fire under, as a trial's prompt and
# `--agent` pin name them. A grade reads the namespace a run actually used from its trace
# (`tracing.runtime_namespace`).
PLUGIN = "save-toolkit"


def namespaced(component: str) -> str:
    """A skill or agent as the plugin's namespace spells it: `save-toolkit:<component>`."""
    return f"{PLUGIN}:{component}"


BUILD_TOOLS = ("Read", "Edit", "Write", "Grep", "Glob", "Bash", "Skill", "Task")
# Tools that can change files. A trial holding any of these never gets the measured checkout as a
# working directory, so a mistaken or fixture-supplied instruction cannot edit the candidate.
SHELL_TOOLS = frozenset({"Bash", "PowerShell"})
WRITING_TOOLS = frozenset({"Edit", "Write", "NotebookEdit"}) | SHELL_TOOLS
READ_TOOLS = ("Glob", "Grep", "Read")
# The dispatch tool goes by two names: `Agent` in agent frontmatter and in the calls a trace records,
# `Task` in the inventory a trial requests and the runtime advertises.
DISPATCH_TOOLS = frozenset({"Task", "Agent"})


def requested_tool_name(name: str) -> str:
    """A tool as a trial's inventory names it: either name of the dispatch tool is `Task`."""
    return "Task" if name in DISPATCH_TOOLS else name


# The one incident-conversation profile a saved run may index; `layout.saved_folders` reads the index.
INCIDENT_PROFILE = "incident-v1"
