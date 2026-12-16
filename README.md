# Save Toolkit

Investigate incidents, tune alerts, and review code with SRE [agents](agents/) and [skills](skills/)
for Claude Code and GitHub Copilot in VS Code.

## Install

### Claude Code

Use **2.1.295 or later** so a failed guard hook can block shell commands.
[Hook failure handling](https://code.claude.com/docs/en/hooks#block-the-action-when-a-hook-fails)

```sh
claude plugin marketplace add latent-sre/save-toolkit
claude plugin install save-toolkit@latent-sre
```

**Pre-release.** Installed copies update only after a version bump. Start a new session after updating.
[Plugin updates](https://code.claude.com/docs/en/plugins/host-marketplace#release-a-new-version)

```sh
claude plugin marketplace update latent-sre
claude plugin update save-toolkit@latent-sre
claude plugin list
```

### VS Code and GitHub Copilot workspace

Open this checkout in VS Code to load its agents and skills. Disable the retired Copilot plugin if installed.

## The fleet

<a id="use-it"></a>

Ask “Checkout is returning 502s. Walk me through triage.” In Claude Code,
`/save-toolkit:incident-investigation INC-4132` starts the advisor.
Invoke `/save-toolkit:adr` manually to draft an architecture decision record.

<a id="limits"></a>

Claude Code guards shell reads for `sre-assistant` and limits `principal-engineer`’s shell
to read-only `git` and `gh`. The standard Copilot profiles omit terminal execution for both.
[Copilot capabilities](docs/copilot-projection.md#capability-choices)

A human or protected automation executes [live changes](skills/production-change-gate/SKILL.md).
The sole agent exception covers [Grafana writes explicitly requested of `observability-engineer`](agents/observability-engineer.md#change-authority).

## Set up

The [stack profile](skills/stack-profile/SKILL.md) starts with the target project. Adapt the optional
[team notes](skills/stack-profile/references/team-context.md) for your environment. The incident advisor reads
[service cards and runbooks](skills/incident-investigation/SKILL.md#establish-context-while-advising-anchor-and-read) from your team’s knowledge repository.

For Grafana reads, set `GRAFANA_URL` (HTTPS origin), `GRAFANA_ORG_ID`, and `GRAFANA_SA_TOKEN`
(Viewer service account token) in your environment or in `~/.config/save-toolkit/grafana.env`.
Use one unquoted `NAME=value` per line. On macOS and Linux, set file mode `600`. Any recognized
Grafana setting in the environment, even an empty one, makes the helper skip the file.
[Grafana command access](skills/grafana/references/command-access.md)

<a id="contribute"></a>

[Contributing](CONTRIBUTING.md) · [Fleet rules](AGENTS.md) · [Roadmap](docs/fleet-roadmap.md)

To report a repeated agent mistake, include the host, installed plugin version or workspace
revision, the request, the expected action, and what happened. For example, “In Claude Code
with Save Toolkit `<version>`, I twice asked for a postmortem with follow-ups. I expected a
draft from the incident notes. Both times the scribe started a knowledge closeout.”
[How to repair an agent or skill](skills/agent-authoring/SKILL.md#repair-the-part-that-failed)
