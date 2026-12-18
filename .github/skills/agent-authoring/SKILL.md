---
name: agent-authoring
description: >-
  Write or repair prompts, agents, skills, tool descriptions, graders, agent workflow graphs, and
  handoffs. Diagnose missed triggers and wrong tool choices, review agent authority, or
  design bounded evaluation loops (loop engineering).
argument-hint: "[agent, skill, prompt, or behavior to improve]"
---

# Agent authoring

Start with the user's request, examples, and corrections. Define the inputs, intended result,
and how to recognize completion. State which decisions the agent owns, what it may do, and
when it needs clarification or approval. Preserve the user's intent when editing. Ask about
missing information only when the answer would change the guidance.

## Write for the decision

Keep instructions that change a decision, protect a requirement, or prevent a meaningful
mistake. Explain trade-offs that affect the choice. Leave valid methods open unless
correctness, safety, or compatibility depends on a specific procedure.

Pair conditions with actions. For meeting notes, write “List agreed actions, owners, and
due dates. Leave unstated fields blank.” Use templates for fields, tables for branches,
and steps for dependencies.

Describe when to call each tool, its inputs, and what it returns or changes. Use tested
helpers for fragile steps.

For a handoff, give the helper its task, permissions, and expected return. Pass required
constraints directly or tell the helper which accessible guidance to read before acting.
For paused or parallel work, specify saved state, required results, who handles partial
returns, and when to stop.

## Repair the part that failed

- **Routing.** Check eligibility and discovery. Try requests that distinguish competing
  agents or skills, including a nearby request that should skip this one.
- **Wrong tool.** Check visible schemas and grants. Offer inert versions of the competing
  tools together and observe which one handles each intent.
- **Wrong decision.** Trace missing facts, ambiguous conditions, or conflicting instructions.
  Check a behavioral repair against the original request and a similar one that calls for
  a different decision. Inspection usually suffices for wording alone.
- **Bad arguments or output.** Clarify inputs and validate the fields the consumer needs.
- **Missed action.** Trace where execution stopped. Check whether the intended effect
  occurred before retrying to avoid duplicating it.
- **Unintended action.** Identify what allowed the action and enforce the permission
  boundary on every path that can produce the effect.
- **Wrong grade.** Check a valid answer and a near miss. Fix a faulty grader before tuning the agent.

## When the task needs more detail

[Evaluation and bounded loops](references/artifact.md) · [Authority reviews](references/agent-security.md)

For an Agent Skills package, match `name` to the directory, distinguish its task in `description`,
and link resources from `SKILL.md`. For host settings, see
[Claude Code](references/claude-code-frontmatter.md) or [Copilot](references/copilot-frontmatter.md).
