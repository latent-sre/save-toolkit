---
name: production-change-gate
description: >-
  Assess merge readiness, release readiness or authorization for a specific production action.
  Apply the declared-incident fast path when eligible. Use reviewer for independent code review
  and incident-investigation for mitigation decisions.
argument-hint: "[change, release artifact, or production action]"
---

# Production change gate

Answer the requested question. Bind evidence to the current target and candidate. Reuse prior
decisions while their inputs still match. Reassess affected checks when the candidate, environment,
action or executor changes. Return `BLOCKED` when required evidence is missing.

Agents evaluate and record. Only an authorized human grants approval. A human release owner or
separately approved protected automation executes live changes. The sole exception covers writes a human
explicitly requests within the invoked `observability-engineer` agent’s authority under
`grafana`. Deletions of dashboards, folders or rules, permission-changing moves, recording rules,
group replacements, datasources, shared notification configuration and managed resources stay gated.

## 1. Merge readiness (`gate: merge` · `PASS | BLOCKED`)

| Check | Evidence required |
|---|---|
| Candidate | Required reviews and hosted checks must pass for the current PR head or applicable provider merge ref. A required review marked `WITHHELD` remains outstanding. Local results cannot replace hosted checks. |
| Behavior | Verify changed behavior and material failure paths. Bug fixes must show the regression failing before and passing after. When replay is unsafe or unreliable, use a controlled before-and-after check of the failure mechanism. Block if the evidence cannot establish the repair. |
| Findings | Fix or refute current P0/P1 findings with evidence. Keep secrets out of code, fixtures, logs and artifacts. P2/P3 findings alone never block merge. |
| Compatibility | Preserve schema, API and UI state through the transition. Expand before contracting across mixed versions. Verify keyboard and WCAG behavior for UI changes or record a waiver. |
| Scope and operations | Split work if it cannot be reviewed reliably. Confirm needed runbook, postmortem, dashboard, alert and SLO updates with `scribe` or `observability-engineer`, or record why none apply. |

For GitHub, check active branch rules and classic protection. An authorized human or role permitted
to query GitHub can use `gh api repos/{owner}/{repo}/rules/branches/{branch}` and
`gh api repos/{owner}/{repo}/branches/{branch}/protection`. Check `enforce_admins` and bypasses.
A 404 with insufficient access leaves protection unknown. Guarded agents request the evidence.

## 2. Release readiness (`gate: release` · `PASS | BLOCKED`)

Use [Release readiness](./references/release-readiness.md) for source, artifact, migration,
consumer retirement, flags, recovery and monitoring evidence. A release pass grants no live access.

## 3. Production authorization (`gate: production` · `APPROVED | BLOCKED`)

| Tier | Effect | Who may proceed |
|---|---|---|
| 0 | Read, check health or validate without live effects | Agent within permitted reads, or human. Verify dry-run behavior first. |
| 1 | Prepare documentation, configuration or an unapplied plan | Agent within assigned scope |
| 2 | Reversible live change | Approved human release owner or protected automation after explicit human approval |
| 3 | Destructive or access-path change, including data deletion, storage, backups, identity, DNS, firewall, VPN, proxy or remote access | Tier 2 controls plus a proven backup or recovery path preserving required data |

For live actions, record `APPROVED` only when all applicable controls hold:

- **Readiness.** A new artifact requires exact-commit independent review, green checks,
  `gate: release` PASS and a named approver. For rollback, verify the live artifact’s records.
  For other changes, attach the exact command or diff.
- **Approval.** Verify that an authorized human approved this target, exact command or diff,
  executor and UTC expiry. Confirm any required change record. The executor must recheck these
  and the candidate digest immediately before execution. Re-enter the gate on change or expiry.
- **Execution.** Confirm a least-privilege executor or a protected environment with reviewers,
  self-review blocked, admin bypass disabled and branch or tag restrictions.
- **Impact.** Bound affected services, routes, environments, traffic share and worst credible
  failure. Use `pcf-ops` to establish whether a Cloud Foundry operation stages a new droplet.
- **Recovery and monitoring.** Show commands and rollback or an evidenced recovery plan for
  irreversible effects. Check freezes and peak windows, notify stakeholders and name a human
  to monitor success signals and abort thresholds.

## 4. Incident fast path

Only a declared incident permits this substitute for the full production checklist.

- **Eligible.** Covered reversible Tier 0–2 mitigations include traffic shifts to healthy
  revisions, horizontal scaling, feature flags and rolling or per-instance restarts with
  serving headroom and no rebuild. An already-live artifact can be restored if still available,
  including a retained PCF droplet.
- **Full gate.** New artifacts, rebuilds, restaging, unknown package state, dependency failover,
  load shedding, deployment cancellation, full-service stop/start, vertical resize and all Tier 3
  actions. Suspected compromise or data-integrity loss rules out the fast path. Preserve evidence
  and escalate to the human security owner.
- **Controls.** The incident commander or authorized change approver approves the exact command
  or bounded action in the active channel through a stated UTC expiry or incident end. Honor
  the incident procedure's named approver and channel. Record impact, backout, verification
  window, stop criteria, monitoring owner and perishable diagnostic capture or explicit waiver.
  Reconcile deferred records after resolution and hand the timeline to `scribe`.

## 5. Verdict and execution outcome

Return the requested verdict with `Target`, `Candidate commit / artifact`, `Evidence`,
`Blocking items / Waivers` and `Backout / Watching / Abort if`. For production include
`Tier`, `Actor`, `Approved by / Valid until`, `Execution-time binding` and `Production execution boundary`.

After Tier 2/3 dispatch, record `executed | not executed | UNKNOWN`, actor, UTC time and receipt ID.
A timeout or missing response is `UNKNOWN`. Block retries until a named reconciliation owner
reads back effective state and explicitly authorizes retry. Verify customer recovery separately.
