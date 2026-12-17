# Checking agent behavior

For routing, observe which agent or skill handles the request. For writing, check what the
reader can do with the result.

To test tool choice, offer an inert catalog search and entry reader with their original
descriptions and schemas. Ask “Which entries mention Jo Lee?” and “Open shelf record B-14.”
Inspect the first tool call, its arguments, and the matching result. A plan shows intent.
A single available tool leaves the choice between tools untested. If a tool was missing
or denied, inspect its registration and grants.

For actions with side effects, distinguish an attempted call, acceptance, and completion.
A queued job can still fail. Check its status or the resulting state. If the outcome is
unknown, report the uncertainty and avoid a retry that could duplicate the effect.

## Cases and graders

Calibrate the grader on an independently accepted result, another valid method when allowed,
and a plausible near miss. Require exact wording or a particular method only when the task,
consumer, or permission boundary requires it.

Use synthetic cases or an authorized, sanitized replay when a substitute loses the failure.
Use trusted stand-ins for unreviewed code and tools.

## Comparing revisions

Compare revisions with the same inputs, model, tools, and grader. For new behavior, consider
an unassisted baseline. Report failures and inconclusive results. Keep tuning cases for
regression. Before claiming a broader improvement, check fresh cases that did not guide
the changes and limit the claim to the behavior tested.

For a bounded loop, agree on what may change, how to verify success, who may accept the result,
and limits on trials, time, or cost. Reject a candidate that regresses a requirement and continue
from an acceptable revision. Stop on success, exhausted budget, stalled progress, or loss of
safe, authorized testing conditions. Keep tested revisions and results for independent review
when required.
