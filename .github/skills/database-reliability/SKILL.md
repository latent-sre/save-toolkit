---
name: database-reliability
description: >-
  Diagnose slow queries, connection pool exhaustion, blocking, and replication lag.
  Assess schema and index changes, data migrations, backup restores, and recovery objectives.
argument-hint: "[workload, symptom, proposed change or recovery question]"
---

# Database reliability

Identify the workload, target environment, and decision. Trace the affected request or data
path. Investigate database platform internals only when explicitly in scope.

## Authority and evidence

Use only the role's permitted, protected reads. Production SQL requires DBA authorization,
scoped credentials, bounded load, and sanitized results. Dashboard access grants no SQL
privileges. Never use an application admin role. Without access, request the smallest safe
observation that would settle the question.

Prefer existing evidence or an estimated plan. Collecting an actual plan executes the
statement. Use `production-change-gate` for live changes, including parameter changes and
executing plans of mutating statements, even with rollback. Only the human owner or approved
protected automation executes them. Reconcile uncertain outcomes before retrying.

## Choose the work

Read only the guides that apply. Combine them when the question spans tasks.

- [Diagnosis](references/diagnosis.md) for slow requests, query plans, pool or storage
  pressure, blocking, replication lag, and stale reads.
- [Migrations](references/migrations.md) for schema, index, or data changes.
- [Restore drills](references/restore-drill.md) for backup rehearsals and recovery claims.

Verify consequential engine behavior against the target version, edition, configuration,
and tooling using authorized observations or matching official documentation. Use the role's
approved research path with public details only. If verification is unavailable, explain
which decision depends on the assumption and continue the analysis the evidence supports.

## Return

Lead with the decision, evidence, and material gaps. Distinguish directly observed results, cited
records, and unverified assumptions (using the invoking agent's evidence labels when required).
Name the next check and owner. Route implementation to `software-engineer`, with `api-craft` for
HTTP contracts.
