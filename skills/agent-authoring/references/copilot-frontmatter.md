# Authoring for VS Code Copilot

Put workspace agents in `.github/agents/<name>.agent.md`. Use frontmatter for the description
and tool groups such as `tools: ['read', 'search']`. Put instructions in the body. In VS Code,
`target` selects the editor schema. The session determines the harness. [Harness compatibility](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#harness-compatibility)

## Native Copilot CLI

A directly selected agent receives repository instructions by default. Delegates need
`include-custom-instructions: true`. Starting with `--no-custom-instructions` disables them
for both. Delegates cannot call `ask_user`, so return questions to the parent.

`strict-tools-list: true` suppresses extra default tools for delegates only. A directly
selected agent can still receive defaults. [CLI custom agents](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/create-custom-agents-for-cli)

## Porting a definition

- **VS Code SDK conversion.** VS Code omits `include-custom-instructions` and
  `strict-tools-list` during conversion. Pass required guidance
  with the task and enforce limits in the runtime. [Conversion limits](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#copilot-specific-configuration)
- **Tool lists.** The VS Code plugin converter maps empty or omitted `tools` to SDK `null`,
  allowing all session-available tools. On GitHub cloud, `tools: []` disables tools and
  omission enables all available tools.
  [Plugin converter](https://github.com/microsoft/vscode/blob/6d3601f8dcfb657dc04ed428feb35f024fa62bfa/src/vs/platform/agentHost/node/copilot/copilotPluginConverters.ts#L253) · [SDK contract](https://github.com/microsoft/copilot-sdk/blob/76b15b1f138bbefc66085ac9694bd4575f6f314d/nodejs/src/types.ts#L2453-L2456) · [Cloud tool configuration](https://docs.github.com/en/copilot/reference/custom-agents-configuration#tools)
- **VS Code harnesses.** Copilot can preload enabled skills via `skills: ['editorial-style']`.
  The deprecated Local harness supports an `agents` allowlist with the `agent` tool.
  Each of these fields works only in its respective harness. [Agent fields](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference)
- **Skill visibility.** In VS Code, `user-invocable: false` hides a skill from the slash
  menu while keeping automatic selection available. [Skill visibility](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference)

In a neutral workspace, verify the effective tool list after loading the agent. Host defaults
and user settings can change available tools. Check hook payload formats and timeout behavior
on the target runtime before relying on enforcement. Test a permitted action and a harmless
denial. If the target cannot enforce a limit, remove the capability or report the restriction
as unsupported.
