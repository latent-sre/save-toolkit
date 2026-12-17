# Diagnose the workload

Establish the affected workload and time window. For slow requests, compare latency or
throughput under similar traffic, parameters, data volumes, and concurrency. Separate
client delays, pool acquisition, database waits, and execution before proposing a fix.

- **Connections.** Compare borrowers, usable idle connections, waiters, hold times, and
  database limits at the affected pool. Check for leaks and long transactions before resizing.
- **Blocking.** Follow the wait chain to the session and transaction holding the resource.
  A sleeping SQL Server session can hold locks without an active request. Check transaction
  age, locks, and last request metadata. Request sanitized evidence without SQL literals
  or credentials. Never terminate a blocker as part of diagnosis.
- **Replication.** Check read routing and consistency requirements. Compare transmission,
  durable storage, and replay progress over time. Check for missing telemetry. PostgreSQL
  `replay_lag` can be `NULL` on an idle, caught-up replica. Verify a known commit through the
  application and separately assess which acknowledged writes would survive promotion.
- **Resource pressure.** Correlate waits with storage, I/O, temporary space, and spills.
  Check whether recent changes reached the affected requests.

Report impact, plausible causes, and the next check that would distinguish them. Route SLO
and alert changes to `observability-engineer`.

## Execution plans

PostgreSQL `EXPLAIN ANALYZE` executes the statement. With SQL Server `SET STATISTICS XML ON`,
subsequent statements run. Check permissions and side effects, including triggers, sequences,
and remote writes that may survive rollback. Prefer an authorized isolated copy for execution.

For SQL Server `SHOWPLAN_XML`, use one session and separate batches for setup, query, and
cleanup. Confirm plan-only mode before submitting the query. Stop if session continuity or
setup is uncertain. Restore settings before session reuse.

Compare estimated and actual rows on the same basis, accounting for loops. Trace join choices,
repeated work, and spills. A scan alone does not justify an index. Compare fixes under
representative load, including effects on writes, storage, and competing queries. Report
the plan type and distinguish measured results from projections.
