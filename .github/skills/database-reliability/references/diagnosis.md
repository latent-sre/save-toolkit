# Diagnose the workload

Establish the affected workload and time window. For slow requests, compare latency or
throughput under similar traffic, parameters, data volumes, and concurrency. Separate
client delays, pool acquisition, database waits, and execution before proposing a fix.

- **Connections.** Compare borrowers, usable idle connections, waiters, hold times, and
  database limits at the affected pool. Check for leaks and long transactions before resizing.
- **Blocking.** Follow the wait chain to the session and transaction holding the resource.
  Both sleeping SQL Server sessions (`sys.dm_exec_sessions` / `sys.dm_tran_locks`) and PostgreSQL
  `idle in transaction` sessions (`pg_stat_activity` / `pg_blocking_pids` / `pg_locks`) can hold
  locks and pin snapshots without an active request. Check transaction age, locks, and last
  request metadata. Request sanitized evidence without SQL literals or credentials. Never
  terminate a blocker as part of diagnosis.
- **Replication.** Check read routing and consistency requirements. Compare transmission,
  durable storage, and replay progress over time. Check for missing telemetry. PostgreSQL
  `replay_lag` can be `NULL` on an idle, caught-up replica. Verify a known commit through the
  application and separately assess which acknowledged writes would survive promotion.
- **Resource pressure.** Correlate waits with storage, I/O, temporary space, and spills.
  Check whether recent changes reached the affected requests.

Report impact, plausible causes, and the next check that would distinguish them. Route SLO
and alert changes to `observability-engineer`.

## Execution plans

For plan-only inspection, use PostgreSQL `EXPLAIN` (without `ANALYZE`) or SQL Server
`SET SHOWPLAN_XML ON`. PostgreSQL `EXPLAIN ANALYZE` and SQL Server `SET STATISTICS XML ON`
**execute** the statement. Before executing a plan on a write statement, check permissions,
production row locks and WAL/log overhead even under rollback, and side effects that survive
rollback (sequences/`nextval`, external/autonomous calls, `dblink`, `COPY TO PROGRAM`). Prefer
an authorized isolated copy for execution.

For SQL Server `SHOWPLAN_XML`, verify `SHOWPLAN` permission on every referenced database, use
one session, and separate batches for setup, query, and cleanup. Confirm plan-only mode before
submitting the query—if setup fails or runs on a different pooled connection, the batch executes.
Restore settings before session reuse.

Compare estimated and actual rows on the same basis, accounting for loops (PostgreSQL
`EXPLAIN ANALYZE` reports `rows` as a per-loop average; SQL Server reports `ActualRows` as a
total across `ActualExecutions` while inner `EstimateRows` is per execution). Trace join choices,
repeated work, and spills. A scan alone does not justify an index. Compare fixes under
representative load, including effects on writes, storage, and competing queries. Report
the plan type and distinguish measured results from projections.
