# Authoring for Claude Code

Put project agents in `.claude/agents/`, personal agents in `~/.claude/agents/`, and plugin
agents in `<plugin-root>/agents/`. Describe the assignment in frontmatter and put instructions
in the body.

```yaml
---
name: glossary-lookup
description: Find a project term and cite its definition.
tools: Read, Grep, Glob
---
```

An ordinary delegate inherits a filtered tool pool when `tools` is omitted. It cannot use
`AskUserQuestion` even when listed, so return questions to the parent. A main-thread
`claude --agent` coordinator can restrict children with `Agent(worker)`. Delegates ignore
the parenthesized names, so `Agent(worker)` allowlists on agents invoked as subagents are
cooperative only rather than host-enforced. [Subagent capabilities](https://code.claude.com/docs/en/sub-agents#control-subagent-capabilities)

Distinguish tool availability from permission to use a tool. Verify that command restrictions
are enforced at the intended agent depth. In skills, `allowed-tools` preapproves tool use and
`disallowed-tools` denies specified tools while active.
[Skill permissions](https://code.claude.com/docs/en/skills#pre-approve-tools-for-a-skill)

Claude ignores `hooks`, `mcpServers`, `permissionMode`, and `initialPrompt` in plugin agents.
Use `hooks/hooks.json` and `.mcp.json` for plugin-wide setup, or a project or personal agent
for agent-scoped hooks or servers. Validate plugin frontmatter before relying on a tool
restriction. An agent with malformed YAML can still load with its fields ignored.
[Plugin agent fields](https://code.claude.com/docs/en/plugins/components#frontmatter-fields-in-plugin-agents)

## Choose where a skill runs

- An inline skill uses the caller’s context. With `context: fork`, the skill body is the task
  for a fresh subagent without caller history. [Forked skills](https://code.claude.com/docs/en/skills#run-skills-in-a-subagent)
- A conversation fork inherits the parent’s history, system prompt, and tools. For a read-only
  lookup from a write-enabled session, pass the relevant decisions to the restricted helper.
  [Conversation forks](https://code.claude.com/docs/en/sub-agents#how-forks-differ-from-other-subagents)
- A named agent's `skills` field preloads eligible skills at startup. Pass the task and
  any required context in the delegation message. [Skill preloading](https://code.claude.com/docs/en/sub-agents#preload-skills-into-subagents)

`user-invocable: false` hides the skill from the menu and prevents direct slash invocation.
`disable-model-invocation: true` reserves it for explicit invocation and blocks preloading.
For a missed trigger, check invocation settings and whether the skill listing included the
description. A crowded listing can retain the name alone. [Invocation controls](https://code.claude.com/docs/en/skills#control-who-invokes-a-skill)
