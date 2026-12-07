# Copilot projection

When you open the checkout in VS Code, Copilot discovers the generated agents and skills from
`.github/`. To check discovery, use a profile without a cached Save Toolkit installation and
inspect the source path of a discovered agent or skill. See the [generator](../scripts/generate_platform_adapters.py)
and [Copilot frontmatter reference](../skills/agent-authoring/references/copilot-frontmatter.md).

## Adapter behavior

- The generated tool list sets defaults. Users can override them and the tool picker can rewrite
  them. Check effective permissions on the host before relying on a restriction.
- A skill marked `disable-model-invocation` keeps that setting in the workspace.
- The generator maps `agents/` to `.github/agents/` and `skills/` to `.github/skills/`.
  Agent resource links resolve from the generated workspace agent to the matching workspace skill.
- Agent headers omit Local-only `agents`, `handoffs`, `argument-hint`, and `advancedOptions`.
  The workspace skills retain their argument hints.
- Canonical Claude delegation grants are still validated. Non-`execute` profiles
  (`sre-assistant`, `principal-engineer`, `reliability-engineer`) omit unscoped `agent`
  delegation so they cannot escalate to execute-capable lanes while COPILOT-HARNESS-001
  remains open; execute-capable delegating lanes (`software-engineer`, `observability-engineer`,
  `reviewer`) retain `agent`, which enables delegation without enforcing the canonical child list.
- Empty mapped agent tool lists fail generation before existing output is replaced. VS Code's
  converter interprets empty or missing lists as all session-configured tools. This guard catches
  complete mapping loss; nonempty lists still need checks for missing integrations and host defaults.

## Body budgets

The SRE assistant has an owner-selected working budget of 25,000 characters in its generated
Copilot body, enforced by the generator for both standard and command-preview profiles. This
repository budget leaves headroom below the provider ceiling; other agents retain the 30,000 limit.

## SRE assistant execution

`sre-assistant` deliberately receives **no** `execute` in the standard projection. Its Claude profile
uses a session-wide Bash/PowerShell guard; acceptance of the VS Code agent-scoped equivalent has
not been established, so the default retains tool absence.

The standard projection also withholds individual terminal tools. A separately exported VS Code
command preview grants only `execute/runInTerminal` and `execute/getTerminalOutput`, sets
`target: vscode`, and adds agent-scoped hooks with Windows/POSIX launchers. It is not an accepted
replacement without a human decision on its best-effort guard and installed-host evidence. On the
Copilot runtime, a `preToolUse` timeout (15 seconds in this profile) falls through to normal
permissions instead of denying the call.
The preview's explicit `--copilot` guard mode uses agent-hook scoping, not Claude's `agent_type`.

## Capability choices

| Lane | Current Copilot capability and reason |
|---|---|
| `software-engineer` | Read/search/edit/execute, delegation, and todo; already able to build and test with the host's shell |
| `observability-engineer` | The same capability groups; already able to query Grafana through commands without a Grafana MCP, under its existing change authority |
| `reviewer` | Read/search/edit/execute, delegation intended for the local evidence helper, and todo; runs checks only in a scratch copy, and outside contributions only in isolated CI |
| `sre-assistant` | Read/search, and selected native/MCP browser viewing interactions under read-only session controls; omits `execute` and unscoped `agent` delegation until per-parent child allowlists exist; the command preview adds only terminal execution/output for reviewed reads |
| `repository-investigator`, `scribe` | File investigation or document edits; shell execution is outside their assignments |
| `reliability-engineer` | Read/search/edit; omits `execute` and unscoped `agent` delegation until per-parent child allowlists exist, because design documents are its only writes and live evidence comes through the caller or `sre-assistant` |
| `principal-engineer` | Read/search/edit; its Claude profile holds guarded read-only Bash/PowerShell (`git`/`gh` history and consumer checks) and `researcher` delegation, while Copilot omits `execute` and unscoped `agent` delegation until per-parent child allowlists exist |
| `researcher` | Public web access; no local files or shell. Adding exact Context7/GitHits tools needs the target host's registered tool IDs, not wildcard MCP grants. On Copilot cloud agent `web` does not apply, so researcher has no working tool there; route cited research through VS Code or Claude |

The helper assignments above describe intended routing. Copilot does not enforce those target
sets through the generated frontmatter.

Do not broaden `execute` or use `tools: ["*"]` merely to fix a missing interpreter, credential,
or hook path. A separate Claude PowerShell
grant is not needed to run PowerShell through Copilot. Tool presence permits execution, not
production changes or access beyond the human's assignment.

## Browser grants

Browser investigation grants are exclusive to the SRE lane. The generator derives documented
qualified native VS Code references (`browser/openBrowserPage`, `browser/navigatePage`,
`browser/readPage`, `browser/screenshotPage`, `browser/clickElement`, `browser/hoverElement`,
and `browser/typeInPage`) from the corresponding exact canonical Playwright capabilities,
pending installed-host verification. There is no wildcard, dialog, upload or page-code grant.
MCP still needs a registered server; native VS Code opens an isolated page, or uses a page the human
explicitly shares, with that tab's sign-in.
Neither frontmatter nor a viewing-only prompt enforces read-only account rights, secret masking,
origin confinement or image delivery. The
[Grafana dashboard-reading reference](../skills/grafana/references/dashboard-reading.md) owns those
prerequisites.
