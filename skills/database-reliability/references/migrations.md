# Safe migrations

Use the project's migration workflow. Confirm engine, version, edition, table size, traffic,
and transaction boundaries. Assess production-scale locks, scans, rewrites, free space, log
growth, and replication pressure. Bound individual lock waits and total elapsed time separately.
Verify timeout settings after transaction boundaries or reconnects. Plan cancellation,
cleanup, and safe retries.

## Preserve accepted work

Inventory readers and writers, including older deployments, jobs, and direct clients.
Maintain compatibility throughout rollout and recovery. Require a bounded predicate and
check affected row counts for updates and deletes.

When replacing live data, capture ordered inserts, updates, and deletes before copying,
or fence writes through the switch within an agreed pause. Dual writes require every writer
to participate and a way to reconcile partial failures. Backfill in bounded, restartable
batches. Prevent replay from overwriting newer values or resurrecting deleted rows.

Drain or redirect old-only writers. Reconcile keys and values through their final write
positions before switching reads. Keep subsequent writes visible. Rehearse recovery with
writes accepted after cutover. Retire the old representation in a later deployment after
its last consumer leaves.

Name the recovery owner and show how the tested recovery path preserves accepted writes.
Flag unverified online or recovery assumptions before rollout.

## Check engine-specific hazards

**PostgreSQL**

- `lock_timeout` applies per acquisition. Use `SET LOCAL` inside the migration transaction.
  Restore session settings after nontransactional steps.
- Concurrent index builds and drops must run outside transaction blocks and cannot target
  a partitioned parent. Verify matching partition indexes before building the parent index.
  Check blockers and older snapshots. A failed unique build may still enforce uniqueness.
  Limit cleanup to an eligible invalid index created by this attempt.
- `NOT VALID` still enforces the constraint on new writes. Protect updates to legacy rows
  during backfill. Commit the constraint addition separately from validation.

**SQL Server**

- Verify online eligibility for the operation, edition, types, and maximum row size. Check
  whether the default permits a metadata-only change. Budget for boundary locks, simultaneous
  original and replacement columns, and log growth.
- Confirm wait options for the specific command. Bound waits without killing blockers.
  Confirm transaction cleanup after timeout.
