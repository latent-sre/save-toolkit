"""Native adapter controls exercise the host command and recorded tool evidence without model calls."""

import json
from pathlib import Path

import pytest


@pytest.mark.parametrize("change", ["valid", "wrong-session", "extra-tool", "missing-profile", "auth-failure"])
def test_trace_admission_and_provider_key_isolation(tmp_path, monkeypatch, change):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from probe import invocation  # noqa: PLC0415
    from work_samples import native  # noqa: PLC0415

    workspace = tmp_path / "repo"
    workspace.mkdir()
    served = tmp_path / "fleet"
    (served / ".claude-plugin").mkdir(parents=True)
    (served / ".claude-plugin/plugin.json").write_text('{"name":"save-toolkit"}')
    model = "control-model"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-auth-control")
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)

    def process(command, *, cwd, env, stdout, stderr, timeout):
        assert cwd == str(workspace) and "--restricted" in command and "--agent" not in command
        assert env["ANTHROPIC_API_KEY"] == "synthetic-auth-control"
        assert "synthetic-auth-control" not in command
        assert "--strict-mcp-config" in command and native.clean_room.EMPTY_MCP_CONFIG in command
        assert not (Path(env["CLAUDE_CONFIG_DIR"]) / ".credentials.json").exists()
        plugins = [] if change == "missing-profile" else [{"name": "save-toolkit", "path": str(served)}]
        events = [
            {
                "type": "system",
                "subtype": "init",
                "session_id": "one",
                "model": model,
                "tools": list(native.READ_TOOLS),
                "plugins": plugins,
            }
        ]
        if change == "extra-tool":
            events.append(
                {
                    "type": "assistant",
                    "message": {
                        "model": model,
                        "content": [
                            {"type": "tool_use", "id": "tool1", "name": "Bash", "input": {"command": "control"}}
                        ],
                    },
                }
            )
        events.append(
            {
                "type": "result",
                "subtype": "success",
                "is_error": change == "auth-failure",
                "session_id": "other" if change == "wrong-session" else "one",
                "result": "Not logged in" if change == "auth-failure" else "control answer",
            }
        )
        for event in events:
            print(json.dumps(event), file=stdout)
        return int(change == "auth-failure")

    monkeypatch.setattr(invocation, "run_cli", process)
    result = native.run_ticket(
        workspace, served, "ordinary question", model, 0.25, tmp_path, coding=False, auth="api-key"
    )
    assert (result.problem is None) == (change == "valid")
    assert result.stop == (change == "auth-failure")
    assert "synthetic-auth-control" not in json.dumps(result.evidence)


def test_key_mode_cannot_fall_back_to_subscription(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from work_samples import native  # noqa: PLC0415

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(native.clean_room.AuthUnavailable, match="ANTHROPIC_API_KEY"):
        native.run_ticket(tmp_path, tmp_path, "request", "control", 0.1, tmp_path, coding=False, auth="api-key")
