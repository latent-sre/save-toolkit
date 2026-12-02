# Checking agent behavior

For routing, observe which agent or skill handles the request. For writing, check what the
reader can do with the result. A wording edit usually needs only inspection.

To test tool choice, offer an inert catalog search and entry reader with their original
descriptions and schemas. Ask “Which entries mention Jo Lee?” and “Open shelf record B-14.”
A written plan records expected calls. Match the first request and its arguments to a tool
result to establish execution. A single-tool trial leaves choice unmeasured. If a tool was
missing or denied, inspect its registration and grants.

## Cases and graders

Pair the reported case with one requiring a different decision. Calibrate on an independently
accepted result, another valid method when allowed, and a plausible near miss. Require exact
wording or a particular method only when the task, consumer, or permission boundary requires it.

Use synthetic cases or an authorized, sanitized replay when a substitute loses the failure.
Use trusted stand-ins for unreviewed code and tools.

## Comparing revisions

Compare revisions with the same inputs, model, tools, and grader. For new behavior, consider
an unassisted baseline. A pass supports only the behavior tested. Report failures and
inconclusive results. Keep tuning cases for regression.

For a bounded loop, agree on what may change, how to verify success, who may accept the result,
and limits on trials, time, or cost. Reject a candidate that regresses a requirement and continue
from an acceptable revision. Stop on success, exhausted budget, stalled progress, or loss of
safe, authorized testing conditions. Keep tested revisions and results for independent review
when required.
