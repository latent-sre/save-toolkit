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

- `lock_timeout` applies per acquisition. Use `SET LOCAL` inside the migration transaction, and
  restore session settings after nontransactional steps. A waiting `ACCESS EXCLUSIVE` lock
  (`ADD COLUMN`, `SET NOT NULL`, `ALTER COLUMN TYPE`) queues all subsequent reads and writes
  behind it, so pair short `lock_timeout` with retry backoff. `ADD FOREIGN KEY` takes
  `SHARE ROW EXCLUSIVE` on both parent and child tables, blocking writers on both.
- Concurrent index builds and drops must run outside transaction blocks and cannot target a
  partitioned parent directly. For partitioned tables, create an invalid metadata-only parent
  index (`CREATE INDEX ... ON ONLY parent (...)`), build partition indexes with
  `CREATE INDEX CONCURRENTLY`, then attach each with `ALTER INDEX parent_idx ATTACH PARTITION
  part_idx` (a non-concurrent `CREATE INDEX ON parent` without `ONLY` takes `SHARE` locks and
  blocks writes on any unmatched partition).
- `CREATE INDEX CONCURRENTLY` waits for conflicting writes and database-wide older snapshots
  (`backend_xmin` / `xact_start`); do not apply a short seconds-scale `lock_timeout` that aborts
  those waits and leaves an `INVALID` index. A failed unique build may still enforce uniqueness.
  Clean up only an eligible invalid index created by this attempt using `DROP INDEX CONCURRENTLY`
  (plain `DROP INDEX` takes `ACCESS EXCLUSIVE`).
- `NOT VALID` still enforces the constraint on new writes, so an update to an unrelated column on
  a legacy row containing `NULL` fails until backfilled; either backfill first or have update
  paths repair legacy rows. Commit constraint addition separately from `VALIDATE CONSTRAINT`. On
  PostgreSQL 12–17, `SET NOT NULL` does not accept `NOT VALID` (add `CHECK (col IS NOT NULL) NOT
  VALID`, validate, then `SET NOT NULL`); PostgreSQL 18+ supports `NOT NULL ... NOT VALID` directly.

**SQL Server**

- Verify online eligibility for the operation, edition, data types, and maximum possible row size
  (exceeding 8,060 bytes, LOB/CLR types, or non-runtime-constant defaults such as `NEWID()`
  silently fall back to an offline size-of-data rewrite). Budget for boundary locks, simultaneous
  original and replacement columns (~2× table space for online `ALTER COLUMN`), and log growth.
- Confirm wait options per command: `WAIT_AT_LOW_PRIORITY` (with `MAX_DURATION >= 1 MINUTES` and
  `ABORT_AFTER_WAIT = SELF`, never `BLOCKERS`) works for online index rebuild/create on supported
  versions but is rejected by online `ALTER COLUMN`, which must fall back to `SET LOCK_TIMEOUT`
  (risking `Sch-M` lock-queue blocking). Error 1222 (`LOCK_TIMEOUT`) does **not** roll back an
  open explicit transaction even with `SET XACT_ABORT ON` (`@@TRANCOUNT` stays `> 0`), so verify
  explicit `ROLLBACK` cleanup after any timeout.
