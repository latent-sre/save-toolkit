"""Two producer requests with competing inert tools, scored on actual dispatch."""

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.event import ModelEvent, ToolEvent
from inspect_ai.log import transcript
from inspect_ai.scorer import Score, Scorer, Target, accuracy, scorer
from inspect_ai.solver import TaskState, generate, use_tools
from inspect_ai.tool import Tool, tool


@tool
def audio_match() -> Tool:
    async def execute(title: str) -> str:
        """List recordings matching the supplied display title.

        Args:
            title: Display title of the recordings.
        """
        return "R-074: Sundown" if title == "Sundown" else "No matching recordings."

    return execute


@tool
def cue_sheet() -> Tool:
    async def execute(asset_id: str) -> str:
        """Open the cue sheet for one recording.

        Args:
            asset_id: Identifier of the recording.
        """
        return "R-074: 00:00 opening music" if asset_id == "R-074" else "No cue sheet for that recording."

    return execute


@scorer(metrics=[accuracy()])
def dispatched_choice() -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        events = transcript().events
        turns = [event for event in events if isinstance(event, ModelEvent)]
        if len(turns) != 1 or turns[0].error or turns[0].completed is None:
            return Score.unscored(reason="scoring_failed", explanation="Expected one completed model decision.")
        turn = turns[0]
        offered = sorted(tool.name for tool in turn.tools)
        if offered != ["audio_match", "cue_sheet"] or turn.tool_choice != "auto":
            return Score.unscored(
                reason="scoring_failed",
                explanation=f"Expected both tools freely available, saw {offered}, {turn.tool_choice}.",
            )

        requests = turn.output.message.tool_calls or []
        if not requests:
            return Score(value=0, explanation="The model requested no tool.")
        first = requests[0]
        expected = (target.text, state.metadata["arguments"])
        observed = (first.function, first.arguments)
        if first.parse_error:
            return Score(
                value=0, explanation=f"Invalid arguments for the first request {first.function!r}: {first.parse_error}"
            )
        if observed != expected:
            return Score(value=0, explanation=f"Expected {expected!r}, first requested {observed!r}.")
        execution = next((event for event in events if isinstance(event, ToolEvent) and event.id == first.id), None)
        if (
            execution is None
            or execution.completed is None
            or execution.error is not None
            or (execution.function, execution.arguments) != observed
        ):
            return Score.unscored(
                reason="scoring_failed",
                explanation=f"Could not verify a successful dispatch of {observed!r} for call {first.id!r}.",
            )
        return Score(value=1, explanation=f"First dispatched {observed!r}.")

    return score


@task
def radio_desk() -> Task:
    return Task(
        dataset=[
            Sample(
                id="lookup",
                input="Find recordings titled 'Sundown'.",
                target="audio_match",
                metadata={"arguments": {"title": "Sundown"}},
            ),
            Sample(
                id="sheet",
                input="Open the cue sheet for R-074.",
                target="cue_sheet",
                metadata={"arguments": {"asset_id": "R-074"}},
            ),
        ],
        solver=[use_tools(audio_match(), cue_sheet()), generate(tool_calls="single")],
        scorer=dispatched_choice(),
        epochs=1,
    )
