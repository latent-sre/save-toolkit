# Signal patterns, symptom comparisons, and systemic analysis

Interpret evidence strictly within target, population, coverage, and window bounds. Correlation or
post-change improvement alone never proves causation, and an exhaustion mechanism never excludes the
upstream demand, dependency, or change that drove it.

## Symptom comparisons

Choose evidence that helps distinguish the plausible causes of the reported symptom. Use available
telemetry, application records, platform events, and operational documentation within confirmed access.

| Symptom | Useful first comparison | Decision impact |
|---|---|---|
| "Users cannot log in" | Compare failed and successful attempts through page load, sign-in, MFA, callback, and protected action. | Check where they diverge, including session handling, permissions, and application errors. Never collect passwords, tokens, or cookies. |
| "It fails sometimes" | Compare failure/success over the same interval by cohort, route, region, version, or request ID | Cohort differences lead; uniform rates keep shared paths open. Green aggregates never clear a minority |
| "Requests are slow" | Separate pre-work wait, processing, and downstream time against normal baseline | Total duration alone hides where delay sits; inspect a sample breakdown before sizing |
| "Monitor/Situation says down" | Compare affected and healthy requests inside and outside the network for the same journey and time window. Verify the Situation's scope and onset. | Examine network path, routing, authentication, application behavior, and monitor configuration. Locate the failure before assigning cause. A failed probe alone cannot justify a restart. |
| "Data is old or wrong" | Trace one safe record through source, processing, publication, and serving. Compare values, versions, and timestamps with time zones. | Check source freshness and find the first divergence. Aggregate counts cannot establish one record's outcome. |
| "Job never finished" | Compare due time/zone, dispatch/start/progress events, and delivery/recipient readback | Matching readback at 08:20 after 08:00 finish proves receipt, not delivery latency/path (ask provider-acceptance + delivery events with zones); reconcile before any rerun |

## Dependency and signal patterns

- **Downstream and network timing.** Evaluate downstream performance using representative
  affected and healthy requests. Establish what the measurements capture, including call
  frequency, execution time, waiting, retries, timeouts, and overlapping work. Compare
  errors and latency by downstream target and affected region, route, or account. Account
  for unmeasured intervals and incomplete observations before ruling out a dependency.
- **429s, resets & TLS:** For `429`, identify which layer enforces the limit and compare caller request + retry volume against the limit's window. For connection refused/reset, compare multiple callers in the same window with proxy/listener records. For TLS/mTLS errors, compare presented hostname/chain with caller trust store and client certs even when traffic is flat. Confirm payload correctness separately from `200 OK` + fast latency (stale quotes/prices/positions return `200`).
- **Timing, hot instances & restarts:** Latency rising before errors fits waiting followed by timeouts — compare change exposure time against onset (earlier onset excludes a later change as initiator, not as an amplifier; pre-existing leaks do not prove rollback won't help via amplification/state recycle). A single hot instance points to routing skew, sticky sessions, or poison input as well as local faults; uniform instance failures leave shared dependencies and uniform code/config defects open. Restart time != deployed revision identity.
- **Pools, capacity & CPU:** `"Waiting to acquire a connection"` proves an acquisition wait at that instant — compare configured maximum, created, active/borrowed, idle/eligible, and waiting counts (`borrowed / maximum` = limit use; `maximum - borrowed` = unused configured capacity, NOT ready connections; waiting below max leaves creation/validation/lock/downstream-lease duration open). Capacity is a limit, never occupancy; match units/populations/windows before deriving ratios (`LB seconds` vs `app milliseconds` can reflect in-process queueing; `unreturned` count at one snapshot can still be in-flight requests). Low aggregate CPU with high latency leaves pool waits, hot instances, single-thread stalls, and per-core CPU throttling open.
- **Snapshots and telemetry coverage.** Repeated snapshots cannot establish uninterrupted
  duration. Distinguish sample time from the aggregation window and completion from start.
  An observed failure places onset at or before that observation. An empty result or old
  last-event timestamp can reflect inactivity, no matching events, delayed ingestion,
  incomplete telemetry, or an incorrect query. Establish expected activity, query scope,
  freshness, and coverage before drawing conclusions. A fresh zero covers only what the
  metric captures. Verify job completion and downstream effects through operation receipts.

## Systemic analysis (cascades, shared fate, and persistence)

Sketch affected callers, dependencies, queues, and shared failure domains (pool, partition, tenant,
cell, zone, DB, identity, network path) and compare with an unaffected cohort:

| Candidate mechanism | Discriminating check |
|---|---|
| Cascading timeouts | Did downstream latency rise before caller pool occupancy and caller timeouts on the same requests? |
| Retry amplification / herd | Compare total attempts per original request and retry burst timing vs successful work (are retries keeping the dependency down?) |
| Saturation collapse | Compare arrival rate, queue age, service time, and limits across onset |
| Poison item / stuck partition | Compare repeated failing item IDs, partition offset lag, and oldest-item age against healthy partitions |
| Control-loop feedback | Align autoscaler, health-check restart, or failover events with load/error spikes (controllers can amplify harm) |
| Shared dependency / domain | Trace common downstreams/quotas/paths across co-failing services (simultaneous alerts alone do not prove shared cause) |
| Self-sustaining degradation | First confirm trigger removal (did rollback/flag-off land and dependency load drop?), then check remaining backlog, retries, or cold caches |

Interrupt the mechanism (suppress retries, isolate poison partitions) while warning of destructive side
effects (dropping queued work loses data). Confirm recovery across affected partitions and cohorts over the full window, not just an improved aggregate mean.
