# Authoring for VS Code Copilot

Create a native workspace agent in `.github/agents/<name>.agent.md`. Use the YAML header for
selection and supported capabilities, and the Markdown body for instructions.

```markdown
---
name: Glossary lookup
description: Look up a project term and report its definition with the source file.
tools: ['read', 'search']
---

Find the definition used by the component in question. If two definitions disagree, cite both
and explain which one that component uses.
```

Choose only the tools the task needs from the harness that will run the agent. In VS Code, `target`
selects the schema the editor checks. Select the executing harness in the session. [Harness compatibility](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#harness-compatibility)

When native Copilot CLI delegates to the glossary agent, it can add default tools to the groups
listed above. Set `strict-tools-list: true` to limit that worker to `read` and `search`. VS Code
drops this field during SDK conversion. For a converted helper, enforce any required limit in
the session or runtime and verify the effective tools at that entry point. [Copilot CLI tool limits](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/create-custom-agents-for-cli#delegating-focused-tasks-to-a-specific-model) · [VS Code conversion limits](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#copilot-specific-configuration)

If a reviewer relies on `AGENTS.md`, check how the user invokes it. The native Copilot CLI loads
repository instructions by default for a directly selected custom agent. A delegated custom agent
needs `include-custom-instructions: true` to receive them. VS Code drops that field when converting
agents to SDK configuration. On that path, pass the relevant conventions with the delegated task
or give the helper an explicit reference it can read. [Copilot CLI repository instructions](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/create-custom-agents-for-cli#applying-your-repositorys-custom-instructions-to-a-custom-agent) · [VS Code conversion limits](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#copilot-specific-configuration)

For a skill, package `SKILL.md` and its referenced resources. In VS Code, `user-invocable: false`
keeps a background skill available for automatic selection while hiding it from the slash menu.
In the Copilot harness, an agent can preload an enabled skill it needs at startup with
`skills: ['editorial-style']`. The Local harness does not accept that field. For an installed plugin,
check the resolved skill and its references in a neutral workspace so a local copy cannot mask a
missing file. [Skill visibility](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) · [Agent skill preloading](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#skills) · [Portable skill format](https://agentskills.io/specification)

## Porting a definition

A helper that only summarizes supplied text may need zero tools. GitHub’s cloud agent treats
`tools: []` as zero tools and an omitted `tools` field as all available tools. When VS Code converts
a plugin agent, either form becomes SDK `null`, which grants all tools available to the session.
Choose an entry point or runtime control that enforces the required limit. [GitHub cloud tool configuration](https://docs.github.com/en/copilot/reference/custom-agents-configuration#tools) · [VS Code converter](https://github.com/microsoft/vscode/blob/6d3601f8dcfb657dc04ed428feb35f024fa62bfa/src/vs/platform/agentHost/node/copilot/copilotPluginConverters.ts#L253) · [SDK tool contract](https://github.com/microsoft/copilot-sdk/blob/76b15b1f138bbefc66085ac9694bd4575f6f314d/nodejs/src/types.ts#L2453-L2456)

If a coordinator may invoke only named helpers, the Local harness supports `agents` with the `agent`
tool. The Copilot harness does not accept this allowlist. Remove delegation or report the limitation
when the destination cannot enforce a required restriction. Check the actual entry point with a
permitted action and a harmless disallowed action, and inspect the host’s denial. [Subagent configuration](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#subagent-configuration)
