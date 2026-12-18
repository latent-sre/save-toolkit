---
name: toil-reduction
description: >-
  Analyze recurring operational work and design measurable elimination, simplification, self-service
  or automation improvements. Triggers: 'reduce these repeated manual interventions', 'which toil
  should we automate', 'is this automation worth maintaining'. Uses frequency, effort, interruption,
  rework and maintenance evidence. Implementation belongs to software-engineer or the application
  owner; active incidents use incident-investigation.
argument-hint: "[recurring task or workflow, baseline window, effort and outcome evidence]"
---

# Toil reduction

Reduce recurring work without transferring its maintenance burden or failure risk to another team.
Use repository manifests and service docs for stack and ownership facts.
`reliability-engineer` can write a requested Markdown reliability or
toil assessment or design at the caller's designated document path. Otherwise return it in
conversation. Route operational runbooks, postmortems and knowledge records to `scribe`, and
noisy-alert or monitoring toil to `observability-engineer`. `software-engineer` or the owning team
implements the design. Use `production-change-gate` to prepare live changes for execution by the
human release owner or protected automation.

## Resolve decision-changing gaps

Start with the available evidence. Check records for missing facts that could change the
recommendation or estimated benefit. When working directly with a human, group focused
questions where useful and accept ranges or unknowns. Delegated agents return unresolved
questions to their caller. Continue independent analysis and make uncertainty explicit.

Use the following questions as needed.

| Aspect | Question bank |
|---|---|
| Task & trigger | Action done, trigger, service/env, and completion definition |
| Frequency & pattern | Count per full cycle (trend/seasonality) and volume driver |
| Effort & interruption | Hands-on minutes, elapsed/wait time, and on-call/off-hours impact |
| People & skill | Current bearers, approvers/handoffs, judgment required, future maintainer |
| Variability & exceptions | Run uniformity vs exceptions, decisions, and escalations |
| Risk & reversibility | Impact of mistake/delay, detection, rollback, and access/compliance bounds |
| Quality & rework | Failure/bounce-back rate, verification, and user/downstream impact |
| Why it recurs | Underlying driver (defect, process, growth, missing tooling/docs) and prior attempts |
| Boundaries & appetite | What stays manual, safe self-service, and who owns the tradeoff |

## Find the mechanism and count distinct work

Trace **trigger -> manual steps -> judgment/access -> result -> reason it recurs** across a
representative natural-cycle window (monthly/release/seasonal; otherwise mark baseline partial).
Name teams, service/env, dates, and coverage gaps.

Classify each activity. Separate repetitive operational toil from work the owner accepts,
administrative overhead, and work that creates lasting value. Identify what can be eliminated,
simplified, delegated, or automated while preserving essential judgment and controls.

- **One occurrence = one distinct intervention:** Duplicate records for the same event (ticket +
  page + runbook row for one restart) count **once**; report total human effort per window.
- **Unknown baseline:** Never invent numbers from vague claims ("happens often"); keep baseline and
  break-even `unknown` (`null`), reject unsubstantiated payback claims, and return a qualitative
  opportunity recommending baseline measurement first with a concrete measurement plan.
- Repeated restarts masking a defect route to `root-cause` and `resilience-analysis` rather than
  symptom automation; measured restart toil bounds avoidable restart time.

## Compare options and economics

Weigh **elimination, cause correction, simplification, bounded self-service, automation, and explicit
acceptance** (name the owner, accepted residual effort per window, and revisit trigger).
Human reliability policy outranks external toil percentages.

Measure human effort across all teams separately from elapsed time. Count each person's
handling, interruptions, approvals, exceptions, and rework once, including concurrent work.
Use consistent person-time units. Include implementation, testing, migration, and adoption
in one-time effort. Include residual handling and ongoing maintenance wherever they land.

```text
baseline effort = occurrences per window * effort per occurrence
net effort saved per window = baseline - residual handling - ongoing maintenance
break-even windows = one-time effort / positive net effort saved per window
```

- If `net effort saved <= 0` (zero/negative), there is **no positive time-saving break-even**
  (`null`); favor simplification/acceptance unless an independently evidenced safety benefit
  justifies a human tradeoff.
- Label projections `estimated`. Check them against comparable improvements and use ranges
  for uncertain inputs. When routine runs and exception runs have different effort, do not scale
  `residual handling` proportionally by occurrence count—automating fast routine runs can leave
  most human effort in exceptions. Account for expected volume growth when comparing cumulative
  effort over the expected lifetime of the change, and state which assumptions could reverse the
  recommendation.

## Design, verify, and return

Automation designs specify trigger, exact target, least-privilege execution credentials,
rate/concurrency and blast-radius caps, kill switch or pause control, idempotency,
partial/`unknown` outcome handling, retry bounds, logging/alerts, human reversal, and manual
fallback; verify before/after effort, errors, residual interventions, and user outcomes under
comparable demand.

Honor the caller's format and the invoking agent's reporting requirements. For a closed
schema, use only the allowed fields. After any required header, lead with the recommendation
and supporting evidence. For a focused question, include only what affects the decision
and its material uncertainties.

Use this template as needed for a full assessment. `Owner` identifies who implements the
change or accepts the residual work.

```text
Baseline: <distinct interventions & total effort per window; sources & coverage gaps>
Options: <elimination, cause fix, simplification, self-service, automation, acceptance — verdict & why>
Calculation: <baseline, residual, maintenance, net saving, break-even (or none), assumptions/ranges>
Classification: <which activities are toil, accepted work, enduring-value work, or overhead and why>
Recommendation: <bounded change, mechanism, alternatives>
Owner: <implementation owner; acceptance owner & revisit trigger when accepting>
Verification: <before/after comparison under comparable demand; unmeasured items>
Uncertainty: <material unknowns and what settles them>
```
