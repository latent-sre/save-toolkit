---
name: agent-authoring
description: >-
  Use when writing or repairing prompts, agents, skills, tool descriptions, graders, or agent
  workflow graphs and handoffs. Covers missed skill selection, wrong tool choices, bounded
  evaluation loops (Loop Engineering), and reviews of an agent’s tool authority.
---

# Agent authoring

Start with a request the intended user would actually make. What will they give the agent, and
what output or action would let them get on with their work? Use an example they supplied, a
correction they made, or an accepted result. For a wording edit, preserve the existing meaning
and edit directly. When drafting from scratch, ask for a missing example only if different
answers would materially change the instructions.

## Write for the decision

Identify what the agent needs to know that it could not reasonably infer. Put the condition and
the action it calls for together. For example, a release-note writer needs to know whether the
audience sees a change: “For a renamed setting, give the old name, the new name, and when users
must switch. Omit internal renames that require no user action.” A nearby case with a different
answer often teaches more than another paragraph of rules.

Choose the form that makes the decision clear. A notes helper may need just one instruction.
“List each agreed action with its stated owner and due date. Leave either field blank when the
notes leave it open.” Use a template when a reader relies on fixed fields, a decision table for
branching choices, and an ordered procedure when one step depends on another.

Explain a failure mechanism when it changes the decision. For example, 40 pools capped at
20 connections each allow up to 800 pooled connections. Three additional retries allow up to
four attempts per request. Use measurements to establish actual connections or writes. If a
user suggests a method whose consequences would undermine their goal, explain the trade-off.

Use the description to help the host select the skill. Name the task and what distinguishes it
from a neighboring skill. Example requests can help when the distinction is hard to express.
In a portable Agent Skills package, put `name` and `description` in the frontmatter of
`SKILL.md` and match the name to its directory. Link supporting resources where the reader
needs them. Follow the destination project’s conventions where they apply.

Maintain shared guidance in one place. Check what a directly selected agent, a delegated
helper, or an installed skill actually receives. If the helper needs the caller’s editorial
style guide, pass the relevant rule with the task or give it an authorized reference it can
open in its own context.

Describe a tool from the agent’s point of choice. Say when to call it, what the caller needs to
know first, and what a successful call returns or changes. When two tools look plausible for the
same request, name the detail that decides between them. Explain an argument when its meaning is
easy to guess wrong, such as whether an offset counts bytes or characters.

For a task with several valid approaches, describe the result and leave the choice to the agent.
For a fragile operation such as capturing a filesystem snapshot, use a tested host operation or
helper. Tell the agent how a failure limits what it can conclude. Enforce permissions
where the action runs.

## Repair the part that failed

| What happened | What to change |
|---|---|
| The skill never fired, or a neighbor fired | Check that the skill was loaded and eligible for automatic selection at this entry point. If it was, inspect the descriptions the host presented and try one request on each side of the boundary. |
| The agent chose the wrong tool | Inspect the tools and schemas the agent could see. If a tool was missing, check its registration and grants. If both were offered, try two requests that distinguish them by intent, with both inert tools available each time. |
| The agent received the instruction and still made the wrong decision | Find the competing instruction, missing fact, or ambiguous condition. Revise it and check the case that exposed it. |
| The right tool received the wrong arguments, or the consumer rejected the output | Check the actual interface. Clarify the ambiguous argument or required field and validate machine-consumed structure at the boundary. |
| The agent skipped, repeated, or was allowed an action the workflow must control | Inspect the caller, tool, and runtime, including automatic retries. Put the invariant where every path to the effect passes through it. |
| A valid answer failed, or an incomplete answer passed | Check the grader against an independently accepted result and a plausible near miss. Score the observable outcome. Require exact text, syntax, or tool choice only when the task, consumer, or permission boundary depends on it. |

When designing an agent handoff, identify the work the receiver owns, the state and permissions it
needs, what it must return, and who handles a partial result. Choose a separate agent when that
boundary helps. For a workflow that can pause or fan out, decide what state survives a checkpoint,
which results a join needs, and when the workflow stops. After an interrupted action, establish
whether it took effect before retrying.

## When the task needs more detail

- For a grader, a behavioral comparison, or a bounded evaluation loop, use the
  [evaluation guidance](references/artifact.md).
- For a security review or a change to tool authority, use the
  [agent security guidance](references/agent-security.md).
- For Claude Code configuration, use the [Claude Code reference](references/claude-code-frontmatter.md).
- For a GitHub Copilot custom agent or VS Code harness, use the [Copilot reference](references/copilot-frontmatter.md).
  For another host, start with its own artifact format. Consult both hosts when porting between them.
