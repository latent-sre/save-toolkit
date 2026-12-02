# Authoring for VS Code Copilot

Put workspace agents in `.github/agents/<name>.agent.md`. Use frontmatter for the description
and tool groups such as `tools: ['read', 'search']`. Put instructions in the body. In VS Code,
`target` selects the editor schema. The session determines the harness. [Harness compatibility](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#harness-compatibility)

**Native Copilot CLI.** A directly selected agent gets repository instructions by default.
Delegates need `include-custom-instructions: true` to receive them. Set `strict-tools-list: true`
to restrict a delegate to its listed groups. Otherwise the CLI can add default tools. [CLI custom agents](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/create-custom-agents-for-cli)

## Porting a definition

**VS Code SDK conversion.** VS Code drops both fields. Pass needed guidance or a readable reference
with the task and enforce limits in the runtime. For plugin agents, empty or omitted `tools`
becomes SDK `null`, granting all session-available tools. On GitHub cloud, `tools: []` disables
tools and omission enables all available tools. [Conversion limits](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference#copilot-specific-configuration) · [Plugin converter](https://github.com/microsoft/vscode/blob/6d3601f8dcfb657dc04ed428feb35f024fa62bfa/src/vs/platform/agentHost/node/copilot/copilotPluginConverters.ts#L253) · [SDK contract](https://github.com/microsoft/copilot-sdk/blob/76b15b1f138bbefc66085ac9694bd4575f6f314d/nodejs/src/types.ts#L2453-L2456) · [Cloud tool configuration](https://docs.github.com/en/copilot/reference/custom-agents-configuration#tools)

**VS Code harnesses.** Local supports an `agents` allowlist with the `agent` tool. The Copilot
harness lacks this allowlist and supports preloading enabled skills via `skills: ['editorial-style']`.
Local does not support preloading via this field. In VS Code, `user-invocable: false` hides a
background skill from the slash menu while keeping automatic selection available. [Agent fields](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference) · [Skill visibility](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference)

Check installed resources in a neutral workspace. Verify required limits with a permitted
action and a harmless denial. If the target cannot enforce a limit, remove the capability
or report the restriction as unsupported.
