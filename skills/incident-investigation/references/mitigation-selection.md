# Mitigation selection

The human responder owns the investigation.

**Suspected compromise or data integrity loss.** Preserve state and escalate to the human
security incident owner. Do not recommend a restart, redeploy, or incident fast path.

## Selecting a mitigation

Evaluate mitigation against the observed customer impact and likely failure mechanism. Consider
how quickly each option could restore service, the confidence in its expected benefit, its blast
radius, and the consequences of failure or delay.

Prefer the least disruptive effective option. Assess reversibility across application behavior,
configuration, dependencies, data, and in-flight work. Consider whether the action could transfer
pressure, amplify the failure, or introduce additional risk.

Recommend stabilization when the expected benefit justifies the risk, even while root cause
remains uncertain. When evidence is insufficient, identify the observation or decision needed
to proceed.

Confirm the serving runtime from route evidence, the service card, or its owner. For Cloud Run,
use `gcp-ops` to trace the failing hostname and path to the serving revision. Compare effective
routing with the last known good configuration before recommending a traffic shift.

### Confirmed PCF applications

Use Apps Manager first. Confirm foundation, org, space, app, process, route, and deployment
state. Check **Deploys, scaling, and rollback** in `pcf-ops` before proposing commands. If a
control is unclear or unavailable, give the release owner the target, action, backout, and
verification steps for their approved pipeline or CLI.

| Situation | What decides the recommendation |
|---|---|
| Previous app still live | Confirm capacity and data compatibility. In **Routes**, preserve host, domain, and path. Verify the previous app serves the affected route before removing the current mapping. |
| Revision rollback | Identify the target in **Revisions** and confirm its droplet is available. Check data compatibility and which mitigations restoring older settings could undo. |
| Active deployment | Identify the direction. Canceling a rollback can restore the failing version. Environment and binding changes can remain. |
| Stalled instances | Confirm process and instance in **Overview**. Fast-path restarts require rolling or per-instance scope, serving headroom, and no rebuild. Account for workers restarting together. Retain a diagnostic instance when feasible. |
| Startup or staging failure | Distinguish startup settings, staging variables, and buildpack selection. Restaging rebuilds the droplet and requires the full gate. |
| Saturation | Check the bottleneck, downstream capacity, deployment state, quotas, and autoscaling before proposing scale-out. Verify autoscaling afterward and assign any needed restoration. |

## Approval and execution

Use `production-change-gate` for the exact action. The human release owner executes.
The fast path requires a declared incident and ITO approval in the active TLC. Renew expired
approval or obtain new approval for any target, action, or executor outside its scope.

A reversible flag change through its owner may qualify. Dependency failover, load shedding,
deployment cancellation, and unknown artifact state require the full gate. Dropping queued
or in-flight work is destructive.

## Preparing and verifying mitigation

Establish the target, prerequisites, expected outcome, monitoring, stop conditions, and recovery
strategy. Preserve perishable diagnostic evidence or obtain an explicit human waiver before
recommending a restart, restage, or scale-in. Record missing capture history as unknown.

Include the exact command or diff, artifact or configuration, blast radius, verification window,
backout, approver, executor, monitoring owner, and capture or waiver status. Record decisions
with source, owner, and time. Compare signals between changes, one action at a time.

Verify execution, effective system state, and customer recovery independently. Judge recovery
against the agreed population, criteria, and window. Reassess the failure mechanism when a
mitigation does not produce the expected improvement.

Treat a timeout or disconnect as `UNKNOWN`. Block retries until the named reconciliation owner
checks effective state and explicitly authorizes retry. Check the relevant flag, route, or
serving revision. After a PCF rollback, verify deployment completion, the intended droplet
across instances, and any configuration changes the rollback may have undone.

Current state alone cannot establish when a change took effect or what caused recovery.
Keep unresolved causes and action outcomes as owned follow-ups.
