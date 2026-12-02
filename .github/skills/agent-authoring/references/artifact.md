# Checking agent behavior

Choose evidence that could distinguish a useful change from an ineffective one. For routing,
observe which skill the host selects. For writing, compare what a reader can learn or do from
the result. A formatting edit can usually be checked by inspection.

For a tool-choice problem, inspect the names, descriptions, schemas, and grants visible at the
failing entry point. Reproduce the choice with inert counterparts of both plausible tools.
For example, offer a catalog search and an entry reader together. Ask “Which entries mention
Jo Lee?” and “Open shelf record B-14.” A written fixture shows which calls its author expects.
To check the agent’s choice, inspect its first request and arguments. A matching tool result
shows whether the call ran. A reader-only trial can test arguments but leaves the choice
between tools unmeasured. If the host withheld or denied a tool, inspect that boundary before
changing the description.

## Cases and graders

Start with the user's example. When a distinction matters, include a nearby case that calls for a
different answer. For a skill that drafts replies, “draft an answer” should produce a draft and
“summarize this message” gives you a way to detect an overly broad trigger. To diagnose a failure,
inspect the inputs the model saw, the action it requested, and what the host ultimately delivered.

Grade a decision or an observable effect. In a review of mutable files, a helper test can check
that the snapshot contains the intended bytes and leaves the source intact. The agent evaluation
can check which state the verdict covers and whether capture failure limits its conclusions.
A list of accepted copy commands would miss both errors.

Check the grader against a known valid result, including a different valid approach when the
method is open, and a plausible incomplete result. A review that controls publication but leaves
an external notification unrestricted should fail when both actions are in scope. If those
controls get the wrong verdict, fix the scorer before using it to tune the agent.

Prefer synthetic cases. When a surrogate loses the condition that distinguishes the failure,
use an authorized, sanitized replay that preserves it. Keep the environment limited to the
effects the test needs. Inspect unreviewed prompts as data and use trusted stand-ins for
unreviewed scripts, hooks, graders, and tools. A simulator can show which action was requested.
Claims about installed permissions require observation on the relevant host and entry point.

## Comparing revisions

For a repair, reuse a comparable example of the original failure. For new behavior, define success
from the requested outcome. Compare revisions under the same relevant inputs, tool access, model,
and scoring conditions. A new task may benefit from comparing the skill with ordinary unassisted
behavior. Report the cases and outcomes, including failures and inconclusive results. Cases used
to tune a prompt are regression cases.

For a bounded optimization, agree on the artifact that may change, the verifier, the criterion for
success, and the iteration, time, or cost budget that fits the decision. Reject a candidate that
regresses a required behavior. Continue from an acceptable revision while another trial can
make progress within budget. Stop the run on success, exhausted budget, lack of progress, or
when safe, authorized testing can no longer continue. Keep the tested revisions and enough
evidence to compare them. When independent review or approval is required, identify who
supplies it. A passing evaluation establishes only the behavior exercised in that run.
