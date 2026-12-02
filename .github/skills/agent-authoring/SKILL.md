---
name: agent-authoring
description: >-
  Use when writing or repairing prompts, agents, skills, tool descriptions, graders, or agent
  workflow graphs and handoffs. Covers missed skill selection, wrong tool choices, bounded
  evaluation loops (Loop Engineering), and reviews of an agent’s tool authority.
---

# Agent authoring

Start with the user’s request. Define inputs, desired results, and permitted actions. Use
supplied examples and corrections. Preserve intent in edits. Ask only when the answer would
change the instructions.

## Write for the decision

Pair conditions with actions. For meeting notes, write “List agreed actions, owners, and due dates.
Leave unstated fields blank.” Use templates for fields, tables for branches, and steps for dependencies.
Leave valid methods open. Explain a failure’s cause or a trade-off when it changes the choice.

Describe when to call a tool, its inputs, and what it returns or changes. Use tested helpers
for fragile steps.

For handoffs, state the task, permissions, and expected return. Keep shared rules in one place.
Check that helpers receive them or can open their source. For paused or parallel work, specify
saved state, required results, who handles partial returns, and when to stop.

## Repair the part that failed

- **Routing.** Check eligibility. Try a request for each competing agent or skill description.
- **Wrong tool.** Check visible schemas and grants. Test both intents with both inert tools.
- **Wrong decision.** Look for missing facts, ambiguous conditions, or conflicting instructions. Replay the case.
- **Bad arguments or output.** Clarify arguments and validate the fields the consumer needs.
- **Missed or unintended action.** Enforce the rule wherever the effect can occur. Confirm the outcome before retrying.
- **Wrong grade.** Check a valid answer and a near miss. Fix a faulty grader before tuning the agent.

## When the task needs more detail

[Evaluation and bounded loops](references/artifact.md) · [Authority reviews](references/agent-security.md)

For an Agent Skills package, match `name` to the directory, distinguish its task in `description`,
and link resources from `SKILL.md`. For host settings, see
[Claude Code](references/claude-code-frontmatter.md) or [Copilot](references/copilot-frontmatter.md).
