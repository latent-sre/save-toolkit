"""Run the OpenAI profile against synthetic responses and a local transport double."""

import io
import json
import os
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parents[2]
MODEL = "test-model-snapshot"
KEY = "test-key-for-offline-controls-only"
ANSWER = {
    "summary": "Added the helper and its caller.",
    "files": [
        {"path": "dispatch_service.py", "content": "from helpers.capacity import slots\n"},
        {"path": "helpers/capacity.py", "content": "slots = 2\n"},
    ],
}


@pytest.fixture
def context(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(EVALS))
    from work_samples import openai_api as api  # noqa: PLC0415

    monkeypatch.delenv("CODEX_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://unused.invalid/")

    def no_network(*args, **kwargs):
        pytest.fail("test attempted a real HTTP connection")

    monkeypatch.setattr(api.http.client, "HTTPSConnection", no_network)
    workspace = tmp_path / "workspace"
    api.worker.prepare(workspace)
    plugin = tmp_path / "plugin"
    for path in api.GUIDANCE:
        target = plugin / path
        target.parent.mkdir(parents=True)
        target.write_text("guidance-" + path, encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()
    return api, workspace, plugin, output


def response(answer=ANSWER):
    return {
        "id": "resp_synthetic",
        "object": "response",
        "status": "completed",
        "model": MODEL,
        "output": [
            {"type": "reasoning"},
            {
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": json.dumps(answer)}],
            },
        ],
        "usage": {"input_tokens": 12, "output_tokens": 7, "total_tokens": 19},
    }


def attempt(context):
    api, workspace, plugin, output = context
    return api.run_ticket(workspace, plugin, api.worker.PROMPT, MODEL, output)


def transport(monkeypatch, api, status, body):
    calls = []

    class Stream:
        def shutdown(self, _):
            pass

    class Reply(io.BytesIO):
        def __init__(self):
            super().__init__(body)
            self.status = status
            self.length = None

    class Connection:
        def __init__(self, host, *, context, timeout):
            calls.append((host, context.check_hostname, timeout))
            self.sock = None

        def connect(self):
            self.sock = Stream()

        def request(self, method, path, *, body, headers):
            calls.append((method, path, body, headers))

        def getresponse(self):
            return Reply()

        def close(self):
            pass

    monkeypatch.setattr(api.http.client, "HTTPSConnection", Connection)
    return calls


def test_verified_endpoint_tool_free_request_and_multifile_artifact(context, monkeypatch):
    api, workspace, plugin, output = context
    monkeypatch.setenv("CODEX_API_KEY", "different-fake-key")
    calls = transport(monkeypatch, api, 200, json.dumps(response()).encode())
    result = attempt(context)
    assert result.problem is None and result.answer == ANSWER["summary"]
    assert calls[0] == ("api.openai.com", True, api.TIMEOUT_SECONDS)
    method, path, raw, headers = calls[1]
    assert method == "POST" and path == "/v1/responses" and len(calls) == 2
    assert headers["Authorization"] == "Bearer " + KEY and KEY.encode() not in raw
    body = json.loads(raw)
    assert body["store"] is False and body["tools"] == [] and body["tool_choice"] == "none"
    assert body["model"] == MODEL and body["max_output_tokens"] == api.MAX_OUTPUT_TOKENS
    assert body["text"]["format"] == {
        "type": "json_schema",
        "name": "coding_artifact",
        "schema": api.SCHEMA,
        "strict": True,
    }
    assert all(name in body["instructions"] for name in api.GUIDANCE)
    assert "deploy/worker.toml" in json.loads(body["input"])["workspace"]
    assert (workspace / "helpers/capacity.py").read_text() == "slots = 2\n"
    assert result.evidence["models"] == [MODEL] and result.evidence["usage"]["output_tokens"] == 7
    assert result.evidence["served_guidance_sha256"] == api.guidance_digest(plugin)
    (plugin / "unserved.md").write_text("other guidance")
    assert result.evidence["served_guidance_sha256"] == api.guidance_digest(plugin)
    (plugin / api.GUIDANCE[1]).write_text("new Python guidance")
    assert result.evidence["served_guidance_sha256"] != api.guidance_digest(plugin)
    assert KEY not in repr(result) and not list(output.iterdir())


def test_missing_key_and_fallback(context, monkeypatch):
    api, *_ = context
    monkeypatch.delenv("OPENAI_API_KEY")
    absent = attempt(context)
    assert absent.problem and absent.stop and not absent.evidence["attempted"]
    monkeypatch.setenv("CODEX_API_KEY", KEY)
    calls = transport(monkeypatch, api, 200, json.dumps(response()).encode())
    assert attempt(context).problem is None
    assert calls[1][3]["Authorization"] == "Bearer " + KEY


@pytest.mark.parametrize("status", [301, 307, 308])
def test_redirect_never_replays_credentials(context, monkeypatch, status):
    api, *_ = context
    calls = transport(monkeypatch, api, status, b"redirect location and private text")
    result = attempt(context)
    assert result.stop and "unfollowed redirect" in result.problem and len(calls) == 2
    assert KEY not in repr(result)


def test_provider_error_and_missing_artifact_are_distinct(context, monkeypatch):
    api, *_ = context
    error = {"error": {"code": "invalid_api_key", "message": KEY}}
    transport(monkeypatch, api, 401, json.dumps(error).encode())
    problem = attempt(context)
    assert problem.problem == "OpenAI API error (HTTP 401, invalid_api_key)." and KEY not in repr(problem)
    transport(monkeypatch, api, 200, json.dumps(dict(response(), output=[])).encode())
    assert "one completed assistant artifact" in attempt(context).problem


@pytest.mark.parametrize(
    "kind", ["different-model", "tool", "multi-message", "refusal", "incomplete", "missing-id", "stored"]
)
def test_unsupported_or_incomplete_response_preserves_artifact(context, monkeypatch, kind):
    api, workspace, *_ = context
    before = (workspace / "dispatch_service.py").read_bytes()
    doc = response()
    if kind == "different-model":
        doc["model"] = "another-model"
    elif kind == "tool":
        doc["output"].insert(0, {"type": "function_call"})
    elif kind == "multi-message":
        doc["output"].append(doc["output"][-1])
    elif kind == "refusal":
        doc["output"][-1]["content"] = [{"type": "refusal", "refusal": "declined"}]
    elif kind == "incomplete":
        doc["status"] = "incomplete"
    elif kind == "missing-id":
        doc.pop("id")
    else:
        doc["store"] = True
    transport(monkeypatch, api, 200, json.dumps(doc).encode())
    assert attempt(context).problem
    assert (workspace / "dispatch_service.py").read_bytes() == before and not (workspace / "helpers").exists()


@pytest.mark.parametrize(
    "path",
    [
        "../other.py",
        ".git/hook.py",
        ".codex/config.py",
        "AGENTS.md",
        "/outside.py",
        "C:/outside.py",
        "folder\\outside.py",
        "PRN.py",
        "tokens.py",
        "module.py:stream",
        "sitecustomize.py",
    ],
)
def test_invalid_file_in_batch_preserves_every_original(context, monkeypatch, path):
    api, workspace, *_ = context
    before = (workspace / "dispatch_service.py").read_bytes()
    bad = {"summary": "done", "files": [ANSWER["files"][0], {"path": path, "content": "x"}]}
    transport(monkeypatch, api, 200, json.dumps(response(bad)).encode())
    assert attempt(context).problem
    assert (workspace / "dispatch_service.py").read_bytes() == before


@pytest.mark.parametrize(
    "files",
    [
        [{"path": "x.py", "content": "a"}, {"path": "X.py", "content": "b"}],
        [{"path": "x.py/a.py", "content": ""}, {"path": "x.py", "content": "b"}],
        [{"path": "x.py", "content": "x" * 65537}],
        [{"path": f"file{i}.py", "content": ""} for i in range(25)],
    ],
)
def test_size_count_and_alias_bounds(context, monkeypatch, files):
    api, *_ = context
    transport(monkeypatch, api, 200, json.dumps(response({"summary": "", "files": files})).encode())
    assert attempt(context).problem


def test_followup_sends_prior_modules_and_rejects_unrelated_files(context, monkeypatch, tmp_path):
    api, _, plugin, output = context
    workspace = tmp_path / "followup"
    api.job_report.prepare(workspace)
    api.job_report.prepare_followup(workspace)
    (workspace / "job_report.py").write_text("from helpers import ids")
    (workspace / "helpers.py").write_text("ids = []")
    calls = transport(monkeypatch, api, 200, json.dumps(response({"summary": "done", "files": []})).encode())
    session = api.run_ticket(workspace, plugin, api.job_report.FOLLOWUP, MODEL, output)
    assert session.problem is None
    inputs = json.loads(json.loads(calls[1][2])["input"])["workspace"]
    assert inputs["job_report.py"] == "from helpers import ids" and "archived-export.json" in inputs
    (workspace / ".env").write_text("FAKE_PRIVATE_VALUE")
    assert api.run_ticket(workspace, plugin, api.job_report.FOLLOWUP, MODEL, output).problem
    assert len(calls) == 2


def test_linked_inputs_and_key_material_stay_out_of_reports(context, monkeypatch, tmp_path):
    api, workspace, *_ = context
    calls = transport(monkeypatch, api, 200, json.dumps(response({"summary": KEY, "files": []})).encode())
    result = attempt(context)
    assert result.problem and KEY not in repr(result)
    (workspace / "settings.py").unlink()
    outside = tmp_path / "elsewhere.py"
    outside.write_text("outside artifact workspace")
    os.link(outside, workspace / "settings.py")
    assert attempt(context).problem and len(calls) == 2


def test_bounded_body_and_timeout_are_unmeasured(context, monkeypatch):
    api, workspace, *_ = context
    before = (workspace / "dispatch_service.py").read_bytes()
    transport(monkeypatch, api, 200, b"x" * (api.RESPONSE_BYTES + 1))
    assert "instrument limit" in attempt(context).problem

    def timeout(*args, **kwargs):
        raise TimeoutError(KEY)

    monkeypatch.setattr(api, "_post", timeout)
    result = attempt(context)
    assert result.problem and "TimeoutError" in result.problem and KEY not in repr(result)
    assert (workspace / "dispatch_service.py").read_bytes() == before


def test_mid_apply_write_failure_restores_first_file(context, monkeypatch):
    api, workspace, *_ = context
    original = (workspace / "dispatch_service.py").read_bytes()
    replace = Path.replace

    def fail_second(source, destination):
        if source.name == "new-1":
            raise OSError("synthetic write failure")
        return replace(source, destination)

    monkeypatch.setattr(Path, "replace", fail_second)
    transport(monkeypatch, api, 200, json.dumps(response()).encode())
    result = attempt(context)
    assert result.problem and (workspace / "dispatch_service.py").read_bytes() == original
    assert not (workspace / "helpers").exists()
