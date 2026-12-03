"""Prove the pinned orchestration and A2A packages coexist without I/O."""

from __future__ import annotations

import json
import os
import platform
import re
from importlib import metadata
from pathlib import Path
from typing import Any, Sequence


PROBE_VERSION = "autogen-a2a-dependency-probe/v1"
REQUIREMENTS = Path(__file__).resolve().parents[1] / "requirements.txt"
PROBED_DISTRIBUTIONS = ("a2a-sdk", "agent-framework-a2a", "agent-framework-core", "autogen-agentchat")
# The activation CLI also reads these pins with the standard library alone. Accept one
# PEP 440 version, including prereleases, after each direct distribution's equality sign.
_EXACT_PIN = re.compile(
    r"([a-z0-9](?:[a-z0-9._-]*[a-z0-9])?)\s*==\s*"
    r"(v?(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*"
    r"(?:[-_.]?(?:alpha|beta|preview|pre|rc|[abc])[-_.]?[0-9]*)?"
    r"(?:-[0-9]+|[-_.]?(?:post|rev|r)[-_.]?[0-9]*)?"
    r"(?:[-_.]?dev[-_.]?[0-9]*)?(?:\+[a-z0-9]+(?:[-_.][a-z0-9]+)*)?)",
    re.ASCII | re.IGNORECASE,
)


def pinned_requirements(path: Path = REQUIREMENTS) -> dict[str, str]:
    """Return the image's exact pins; requirements.txt is the only version source."""
    pins: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        requirement = line.split("#", 1)[0].strip()
        if not requirement:
            continue
        match = _EXACT_PIN.fullmatch(requirement)
        if match is None:
            raise ValueError(f"sandbox requirement is not an exact pin: {requirement}")
        name, version = match.groups()
        name = re.sub(r"[-_.]+", "-", name).lower()
        if name in pins and pins[name] != version:
            raise ValueError(f"conflicting sandbox pins for {name}")
        pins[name] = version
    return pins


_DIRECT_PINS = pinned_requirements()
EXPECTED_DISTRIBUTIONS = {name: _DIRECT_PINS[name] for name in PROBED_DISTRIBUTIONS}
EXPECTED_SURFACES = {
    "a2a_v1_models": "constructed",
    "agent_framework_a2a": "constructed",
    "agent_framework_workflow": "constructed",
    "autogen_graphflow": "constructed",
}


def expected_report(python_version: str) -> dict[str, Any]:
    """Return a fresh report with the one accepted closed shape."""
    return {
        "distributions": EXPECTED_DISTRIBUTIONS.copy(),
        "probe_version": PROBE_VERSION,
        "python": python_version,
        "surfaces": EXPECTED_SURFACES.copy(),
    }


def validate_report(report: dict[str, Any], expected_python: str) -> dict[str, Any]:
    """Reject drift in the runtime identity or closed output contract."""
    expected = expected_report(expected_python)
    if set(report) != set(expected):
        raise ValueError("unexpected top-level dependency probe keys")
    if report["distributions"] != expected["distributions"]:
        raise ValueError("unexpected dependency distributions or versions")
    if report["probe_version"] != expected["probe_version"]:
        raise ValueError("unexpected dependency probe version")
    if report["python"] != expected["python"]:
        raise ValueError("unexpected Python version")
    if report["surfaces"] != expected["surfaces"]:
        raise ValueError("unexpected dependency probe surfaces")
    return report


def _instantiate_surfaces() -> None:
    # Imports stay inside the explicit probe so importing this module is host-safe.
    from a2a.types import (
        AgentCapabilities,
        AgentCard,
        AgentInterface,
        AgentSkill,
        Part,
    )
    from agent_framework import WorkflowBuilder
    from agent_framework.a2a import A2AAgent
    from autogen_agentchat.agents import BaseChatAgent
    from autogen_agentchat.base import Response
    from autogen_agentchat.messages import BaseChatMessage, TextMessage
    from autogen_agentchat.teams import DiGraphBuilder, GraphFlow
    from autogen_core import CancellationToken
    from google.protobuf.struct_pb2 import Struct, Value

    card = AgentCard(
        name="dependency-probe",
        description="Offline constructor probe",
        supported_interfaces=[
            AgentInterface(
                url="http://127.0.0.1:1/a2a/jsonrpc",
                protocol_binding="JSONRPC",
                protocol_version="1.0",
            )
        ],
        version=PROBE_VERSION,
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["application/json"],
        default_output_modes=["application/json"],
        skills=[
            AgentSkill(
                id="dependency-probe",
                name="Dependency probe",
                description="Construct the public A2A v1 data surface",
                tags=["offline", "probe"],
                input_modes=["application/json"],
                output_modes=["application/json"],
            )
        ],
    )
    data_part = Part(
        data=Value(
            struct_value=Struct(
                fields={"probe": Value(string_value="constructed")}
            )
        )
    )
    if data_part.WhichOneof("content") != "data":
        raise RuntimeError("A2A v1 Part did not construct its data variant")

    a2a_agent = A2AAgent(
        id="dependency-probe",
        name="dependency-probe",
        description="Offline constructor probe",
        agent_card=card,
        timeout=1.0,
        supported_protocol_bindings=["JSONRPC"],
    )
    WorkflowBuilder(start_executor=a2a_agent, max_iterations=1).build()

    class DeterministicAgent(BaseChatAgent):
        @property
        def produced_message_types(self) -> Sequence[type[BaseChatMessage]]:
            return (TextMessage,)

        async def on_messages(
            self,
            messages: Sequence[BaseChatMessage],
            cancellation_token: CancellationToken,
        ) -> Response:
            del messages, cancellation_token
            return Response(
                chat_message=TextMessage(content="constructed", source=self.name)
            )

        async def on_reset(self, cancellation_token: CancellationToken) -> None:
            del cancellation_token

    first = DeterministicAgent("probe_first", "Offline constructor probe")
    second = DeterministicAgent("probe_second", "Offline constructor probe")
    graph_builder = DiGraphBuilder()
    graph_builder.add_node(first).add_node(second)
    graph_builder.add_edge(first, second)
    graph = graph_builder.build()
    GraphFlow(participants=graph_builder.get_participants(), graph=graph)


def build_report() -> dict[str, Any]:
    """Construct every required public surface and record exact identities."""
    # The host uses pinned_requirements without site packages. Normalization runs in the image.
    from packaging.version import Version

    _instantiate_surfaces()
    report = expected_report(platform.python_version())
    for name, pinned in _DIRECT_PINS.items():
        installed = metadata.version(name)
        if Version(installed) != Version(pinned):
            raise ValueError(f"{name}: installed {installed!r}, expected {pinned!r}")
    # The official base image declares its interpreter release; the Dockerfile's FROM pins that image.
    return validate_report(report, os.environ.get("PYTHON_VERSION", ""))


def main() -> int:
    report = build_report()
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
