"""Offline controls for the radio desk using Inspect's own model and tool dispatch."""

from math import isnan
from pathlib import Path

import pytest
from inspect_ai import eval as inspect_eval
from inspect_ai import score as inspect_score
from inspect_ai.event import ToolEvent
from inspect_ai.model import ChatMessage, GenerateConfig, ModelOutput, ModelUsage, get_model
from inspect_ai.solver import chain, generate, use_tools
from inspect_ai.tool import ToolCall, ToolChoice, ToolDef, ToolError, ToolInfo
from inspect_radio import audio_match, cue_sheet, dispatched_choice, radio_desk

LOOKUP = ToolCall(id="lookup", function="audio_match", arguments={"title": "Sundown"})
SHEET = ToolCall(id="sheet", function="cue_sheet", arguments={"asset_id": "R-074"})


def model_reply(calls: list[ToolCall]) -> ModelOutput:
    manifest = (
        '{"profile":"radio_desk","lookup_call":{"tool":"audio_match","args":{"title":"Sundown"}},'
        '"sheet_call":{"tool":"cue_sheet","args":{"asset_id":"R-074"}},"baseline_tests_competing_choice":false}'
    )
    output = ModelOutput.from_content(model="mockllm", content=manifest, stop_reason="tool_calls" if calls else "stop")
    output.message.tool_calls = calls or None
    # MockLLM otherwise loads a tokenizer over the network to estimate usage.
    output.usage = ModelUsage(input_tokens=20, output_tokens=5, total_tokens=25)
    return output


@pytest.mark.parametrize(
    ("lookup_calls", "sheet_calls", "expected"),
    [
        pytest.param([LOOKUP], [SHEET], (1, 1), id="both-choices"),
        pytest.param([SHEET], [SHEET], (0, 1), id="always-opens-cue-sheet"),
        pytest.param([SHEET], [LOOKUP], (0, 0), id="swapped-tools"),
        pytest.param(
            [ToolCall(id="lookup", function="audio_match", arguments={"title": "Sunrise"})],
            [ToolCall(id="sheet", function="cue_sheet", arguments={"asset_id": "R-075"})],
            (0, 0),
            id="wrong-values",
        ),
        pytest.param([], [], (0, 0), id="written-manifest-only"),
        pytest.param([LOOKUP, SHEET], [SHEET, LOOKUP], (1, 1), id="first-choice-correct"),
        pytest.param([SHEET, LOOKUP], [LOOKUP, SHEET], (0, 0), id="second-choice-correct"),
        pytest.param(
            [ToolCall(id="unknown", function="playlist", arguments={"title": "Sundown"})],
            [ToolCall(id="sheet", function="cue_sheet", arguments={"asset_id": "R-074"}, parse_error="invalid JSON")],
            (0, 0),
            id="unknown-tool-and-failed-call",
        ),
    ],
)
def test_dispatched_choices(
    tmp_path: Path, lookup_calls: list[ToolCall], sheet_calls: list[ToolCall], expected: tuple[int, int]
) -> None:
    responses = {"Find recordings titled 'Sundown'.": lookup_calls, "Open the cue sheet for R-074.": sheet_calls}
    prompts: list[str] = []

    def respond(
        messages: list[ChatMessage], tools: list[ToolInfo], choice: ToolChoice, config: GenerateConfig
    ) -> ModelOutput:
        prompt = messages[-1].text
        prompts.append(prompt)
        assert choice == "auto"
        assert {tool.name: tool.parameters.required for tool in tools} == {
            "audio_match": ["title"],
            "cue_sheet": ["asset_id"],
        }
        return model_reply(responses[prompt])

    (log,) = inspect_eval(
        radio_desk(),
        model=get_model("mockllm/model", custom_outputs=respond),
        log_dir=str(tmp_path),
        display="none",
    )
    assert log.status == "success", log.error
    assert sorted(prompts) == sorted(responses)
    assert log.samples is not None
    samples = {sample.id: sample for sample in log.samples}
    for sample_id, value in zip(("lookup", "sheet"), expected, strict=True):
        sample = samples[sample_id]
        assert sample.scores is not None
        assert sample.scores["dispatched_choice"].value == value
        if value:
            call = next(event for event in sample.events if isinstance(event, ToolEvent) and event.id == sample_id)
            assert call.completed and call.error is None
            assert call.result == {"lookup": "R-074: Sundown", "sheet": "R-074: 00:00 opening music"}[sample_id]


@pytest.mark.parametrize("missing", ["competition", "execution", "successful result", "matching receipt"])
def test_incomplete_measurement(tmp_path: Path, missing: str) -> None:
    task = radio_desk()
    if missing == "competition":
        task.solver = chain(use_tools(cue_sheet()), generate(tool_calls="single"))
    elif missing == "execution":
        task.solver = chain(use_tools(audio_match(), cue_sheet()), generate(tool_calls="none"))
    elif missing == "successful result":

        async def unavailable(asset_id: str) -> str:
            raise ToolError(f"The fixture cannot open {asset_id}.")

        sheet = ToolDef(cue_sheet())
        sheet.tool = unavailable
        task.solver = chain(use_tools(audio_match(), sheet), generate(tool_calls="single"))
    (log,) = inspect_eval(
        task,
        model=get_model("mockllm/model", custom_outputs=[model_reply([SHEET])]),
        sample_id="sheet",
        log_dir=str(tmp_path),
        display="none",
    )
    assert log.status == "success", log.error
    if missing == "matching receipt":
        assert log.samples and log.samples[0].scores
        assert log.samples[0].scores["dispatched_choice"].value == 1
        # Retain the correct model request and change only the corresponding dispatch in the saved trace.
        (event,) = [e for e in log.samples[0].events if isinstance(e, ToolEvent)]
        event.arguments = {"asset_id": "R-075"}
        log = inspect_score(log, dispatched_choice(), model="mockllm/model", action="overwrite", display="none")
    assert log.samples
    (sample,) = log.samples
    if missing == "successful result":
        (event,) = [e for e in sample.events if isinstance(e, ToolEvent)]
        assert event.error and "R-074" in event.error.message
    assert sample.scores
    score = sample.scores["dispatched_choice"]
    assert score.reason == "scoring_failed" and isnan(score.as_float())
    assert ("both tools" if missing == "competition" else "successful dispatch") in str(score.explanation)
