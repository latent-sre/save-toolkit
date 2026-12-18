# Restore drill

Default to a disposable target. Confirm authorization for the target, dataset, and operator.
Verify isolation of jobs, webhooks, integrations, and network access (a `"scratch"` name alone
does not prove isolation). Production-connected changes require `production-change-gate`. Never
overwrite a live service to test a backup. An authorized in-place rehearsal requires a second
recovery copy.

Record the backup, actual or simulated interruption time, requested restore target,
objectives, and acceptance checks. Follow the current runbook with an eligible backup.
Fail on partial restore errors using fail-fast flags (`psql -v ON_ERROR_STOP=1`,
`pg_restore --exit-on-error`, `sqlcmd -b`). Record deviations, exclusions, and dependencies still
needed for service. Verify current-revision application/schema compatibility, data integrity, and
a representative business transaction.

- **Recovery point objective (RPO).** Compare the gap between the latest verified intact
  data point and interruption with the allowed data loss. Corroborate UTC times with
  recovered transactions. Verify any requested historical target separately. Reaching
  that target alone cannot establish RPO.
- **Recovery time objective (RTO).** Compare elapsed time from interruption through verified
  service availability with the allowed downtime. Include detection, mobilization, access,
  retrieval, reconstruction, and validation. For a partial drill, report measured durations
  and omitted stages. Leave unsupported objectives unverified.

Fail for an unmet requirement or missed objective. Otherwise, missing proof leaves the result
inconclusive. A pass requires usable recovery and both objectives met. Report noncritical
findings, evidence, and owners. Only the authorized owner tears down the drill.
