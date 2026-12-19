# Release readiness (`gate: release`)

Verify the exact candidate. The human release owner decides whether to ship.
[Production authorization](../SKILL.md) is a separate decision.

| Requirement | Evidence |
|---|---|
| Source | Attach `gate: merge` PASS and the reviewed head. For a different build commit or merge-queue ref, trace every delta, including base updates and conflict resolutions, to review and checks. |
| Artifact | Bind the revision and build inputs to the shipping digest. Confirm the same immutable bytes passed lower-environment checks. A digest alone cannot establish test success. |
| Migrations | Expand before dependent code. Keep supported readers and writers compatible throughout rollout. Confirm old consumers have retired before contraction. Test remaining and recovery versions. |
| Recovery | Verify rollback or an alternative that preserves accepted writes and required data. Document irreversible effects. Confirm platform assumptions on the target foundation. |
| Flags | Give risky changes safe defaults and a tested toggle path. |
| Operations | Define success, failure and abort signals. Confirm paging and runbook links with `observability-engineer`. Notify on-call and stakeholders of the release window. |

## Artifact evidence

Use the provenance prepared under `cicd-github`. Guarded agents must obtain GitHub API and
release-verification results from an authorized human or permitted role.

- **GitHub Releases.** Check `gh api repos/{owner}/{repo}/releases/tags/{tag}` for
  `"immutable": true`. For new releases check `gh api repos/{owner}/{repo}/immutable-releases`
  for `"enabled": true`. Verify the repository, tag, commit and asset digest with
  `gh release verify {tag}` and `gh release verify-asset {tag} {file}`. Exclude generated source
  archives. When tag rules are required, inspect `gh api repos/{owner}/{repo}/rulesets` and
  `gh api repos/{owner}/{repo}/rulesets/{id}` for active tag rules, update and deletion controls,
  and bypass actors. Missing permissions can hide bypasses.
- **Other channels.** Verify the promoted bytes against the tested digest or a deletion-protected
  immutable version bound to those bytes. When a platform stages new executable bytes, distinguish verified
  inputs from the actual deployed artifact and flag missing evidence.
