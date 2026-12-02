# Authoring for Claude Code

For a project subagent, put a Markdown definition in `.claude/agents/`. A user-level subagent goes
in `~/.claude/agents/`. Use the description to distinguish its assignment from neighboring agents
and the body to tell it how to carry out that assignment. A glossary lookup can start with this header.

```yaml
---
name: glossary-lookup
description: Find a project's definition for a term and cite where it is defined.
tools: Read, Grep, Glob
---
```

List the tools the task needs. With `tools` omitted, an ordinary delegated subagent inherits a
filtered pool of parent tools.
Claude Code removes `AskUserQuestion` even when listed. If a term has two meanings and the helper
needs the user to choose, have it return the question to the parent. A shell grant still lets the
helper act with the permissions of the underlying process. [Available subagent tools](https://code.claude.com/docs/en/sub-agents#available-tools)

A coordinator launched as the main thread with `claude --agent` can use `Agent(worker)` to limit
which subagents it spawns. A delegated coordinator ignores the names in parentheses, so check
the child’s effective grants if it can delegate further. [Restricting delegation](https://code.claude.com/docs/en/sub-agents#restrict-which-subagents-can-be-spawned)

Claude Code ignores `hooks`, `mcpServers`, `permissionMode`, and `initialPrompt` in an agent file
shipped by a plugin. If a hook or MCP server should apply whenever the plugin is enabled, declare
it in the plugin’s `hooks/hooks.json` or `.mcp.json`. For an agent-scoped hook or server, use a
project or user agent definition. [Plugin agent fields](https://code.claude.com/docs/en/plugins/components#frontmatter-fields-in-plugin-agents)

## Choose where a skill runs

By default a skill adds its `SKILL.md` instructions to the caller’s conversation. Use `context: fork`
for a self-contained task. The skill body becomes the task for a fresh subagent with no caller
history. A conversation fork carries the parent’s history, system prompt, and available tools.
If a write-enabled parent needs a read-only glossary lookup, pass the relevant decisions to the
named `glossary-lookup` agent. Fork when the worker needs the history and the parent’s tool access
is appropriate. [Running a skill in a subagent](https://code.claude.com/docs/en/skills#run-skills-in-a-subagent) · [Conversation fork behavior](https://code.claude.com/docs/en/sub-agents#how-forks-differ-from-other-subagents)

For guidance a named subagent needs across assignments, put the skill in the agent’s `skills`
field. Its contents load at startup and the delegation message supplies the task. [Skill preloading](https://code.claude.com/docs/en/sub-agents#preload-skills-into-subagents)

A background guide can set `user-invocable: false` to stay available to Claude while hidden
from the slash menu. Use `disable-model-invocation: true` for a user-invoked skill. If a skill
never fires, inspect its listing, invocation settings, and discovery-budget diagnostics before
rewriting its description. [Invocation controls](https://code.claude.com/docs/en/skills#control-who-invokes-a-skill)

When isolation matters, use synthetic markers in a disposable workspace to check which
instructions, history, and tools reach the intended entry point. [Claude Code skills](https://code.claude.com/docs/en/skills)
