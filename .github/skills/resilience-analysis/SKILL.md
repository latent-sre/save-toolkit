---
name: resilience-analysis
description: >-
  Analyze failure propagation and design service resilience using source, configuration, operational
  evidence, and explicit assumptions. Triggers: 'what happens if this dependency slows down',
  'find resilience weaknesses', 'design a safer recovery path'. Covers capacity under failure,
  partial completion, degraded behavior, recovery, and existing service readiness. Active incidents
  use incident-investigation; change verdicts belong to reviewer.
argument-hint: "[service or design, user outcome, environment, evidence]"
---

# Resilience analysis

Inspect the repository's runtime, data stores, deployment topology, and ownership boundaries before
evaluating resilience. This method grants no execution, design approval, or production-change
authority; proposed experiments and fixes stay proposals until executed by an authorized owner.

## Establish outcome, evidence, and failure paths

Name the critical user or batch outcome, environment, requirements, and accepted SLOs/recovery
targets (keep missing targets `unknown` or explicit owner proposals). Compare **intended**
(design/runbook), **implemented** (effective code/config/tests), and **observed**
(telemetry/rehearsal) behavior bound to exact revision, deployment, and time. Source-only analysis
establishes conditional design risk, never observed production impact or whole-service certification.

1. Follow user and data paths including async work, queues, shared slots/pools, and external calls;
   inspect actual callers and config overrides, not just defaults.
2. Identify credible failure scenarios from the system's design, dependencies, operating conditions,
   and observed behavior. Use the table below as a starting point. Trace each trigger through
   component behavior and propagation to the user or batch outcome. Examine how protections
   limit the effect, how recovery works, and what evidence challenges the proposed mechanism.
3. Separate normal, degraded, overloaded, and recovering behavior. A restart, cleared alert,
   completed backup, or reverted commit does not prove user recovery or data integrity. Use
   `database-reliability` for data/restore mechanics and `root-cause` for observed defects or
   causal analysis (active incidents use `incident-investigation`).

| Scenario | Evidence separating failure from protection |
|---|---|
| Slow dependency | Enforced deadlines, retries, and cancellation release slots/connections; unrelated work retains capacity |
| Overload | Admission and queue limits protect healthy work above completion capacity; after the surge, compare oldest-item age and catch-up time with the service deadline while normal arrivals continue |
| Lost failure domain | Surviving capacity handles demand including cold starts and shared DB/quota/network/control-plane dependencies |
| Partial completion | Trace redelivery across crash points. Verify that deduplication keys cover the operation and replay window, and commit with local effects, or establish equivalent replay safety. For remote effects, check how uncertain outcomes are reconciled |
| Mixed versions | Old/new readers/writers and config overrides preserve compatibility across rollout and rollback |
| Restore | Current-revision schema/procedure compatibility plus a business-transaction check within RPO/RTO; backup existence alone or an old-version restore leaves recoverability as a verification gap |
| Control-plane loss | Serving and recovery paths still obtain config, credentials, and DNS |
| Skewed/missing telemetry | Freshness, sampling, and coverage checks separate missing signal from health |
| Operator procedure | Intended operator rehearses exact target/access steps; ambiguous steps, reversal, and escalation gaps stay explicit |

Distinguish configured limits, usable capacity, actual occupancy, and queued demand. Check
which resources and failure domains are shared. A sum of independent pool limits can exceed
the capacity of a shared dependency. Measure retry volume separately. An active or waiting
retry already counts in its current state. Check whether surviving capacity sustains required work
during failure and recovery. For batch work, check freshness, completeness, duplication,
and deadlines.

## Substantiate findings and readiness

Bind every material finding to target, method, and time, distinguishing directly observed results,
cited records, and unverified assumptions (using the invoking agent's evidence labels when
required):

| Result | Meaning |
|---|---|
| Observed defect | Direct/supplied evidence demonstrates failure under stated conditions |
| Supported design risk | Credible conditional failure path in source/config; frequency may be unknown |
| Verification gap | Important claim lacks evidence (e.g., backup exists without current-revision restore + transaction check) — not an observed defect |
| Improvement opportunity | Supported improvement justified without a defect |

- Inspect controls rather than demanding named patterns: e.g., an enforced shared overall deadline
  that cancels transport and releases connections protects the path without a circuit breaker.
- For **existing-service readiness audits**, check owner/on-call, runtime/health check,
  deploy/rollback path, telemetry arrival, SLI/SLO/alerts with runbooks, dependencies/headroom, and
  dated restore drills. Present-but-undocumented = documentation gap; absent from both = readiness gap.

## Engineer improvements, retry/capacity bounds, and proof

Compare the smallest effective change against alternatives (`principal-engineer` owns shared
contracts; `software-engineer` or the application team implements; `observability-engineer` owns
telemetry/SLO/alert fixes; `scribe` owns runbooks; human owners approve live changes and
experiments under `production-change-gate`). Include when applicable:

- **Retry paths & amplification:** State which return values (`false`/error vs. exception) re-enter
  the loop and which exit; unknown timeout behavior stays explicit until code/tests confirm it.
  Account for multi-hop multiplicative retry amplification across tiers, jittered backoff, and
  retry budgets, plus metastable recovery traps (liveness probes killing overloaded instances,
  cold-cache stampedes, and poison-pill loops without a DLQ).
- **Retry-count basis:** Distinguish `"up to N total calls"` from `"initial call + N retries"`
  unless source resolves it; carry both interpretations beside derived sums and correct helper
  summaries that collapse them.
- **Timing and capacity basis:** Separate measured from assumed inputs. Never multiply per-attempt
  timeouts into a proven elapsed/occupancy bound — and when an enforced overall deadline is
  established, keep that effective overall bound for **caller elapsed latency** instead of
  reopening per-attempt products. For **downstream or pool slot occupancy**, an overall caller
  deadline applies only when cancellation actually propagates and releases the in-flight worker,
  socket, and query; otherwise uncanceled zombie work still occupies slots up to its per-attempt
  timeout. Check whether slow calls or their waiters can occupy the slots healthy work needs.
  Throughput from slots needs actual/explicit mean residence and shared-demand accounting (never
  substitute a max timeout for the mean).

**Verification proposals.** Design the check around the failure mechanism and the guarantee
at risk. Name the target and version, conditions, observable success and failure criteria,
safety limits, stop conditions, and recovery or reconciliation checks. For overload, propose
demand above completion capacity while protected work runs. Verify that protected work
continues and the backlog drains under normal traffic. Never trigger production faults.
Keep checks `proposed` until there is evidence of execution by an authorized owner.
