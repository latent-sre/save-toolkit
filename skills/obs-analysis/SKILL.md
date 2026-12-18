---
name: obs-analysis
description: >-
  Query and interpret logs, metrics, and traces (SPL, LogQL, Cloud Logging, PromQL, Cloud
  Monitoring, TraceQL, Cloud Trace); design symptom-based alerts, SLIs/SLOs, multi-window
  error-budget burn rates, Splunk saved-search alerts, Moogsoft correlation, and ThousandEyes
  synthetics; and instrument or debug OTel SDKs and Alloy/collector telemetry pipelines.
  Triggers: 'search the logs', 'write a metric query', 'define an SLO',
  'logs are not reaching Loki'. Use
  incident-investigation for active incident decisions and grafana for Grafana dashboard, rule,
  silence, and datasource operations.
argument-hint: "[service, signal, query, SLO/alert, or telemetry pipeline]"
---

# Telemetry & observability — signal queries, alerting/SLOs, and pipelines

Load only the reference needed for the task. Answer standalone signal, SLO, or pipeline questions
directly from supplied evidence without starting unrelated design or investigation workflows.

Prepare live changes under `production-change-gate`. Only `observability-engineer` may execute
explicitly requested changes within the `grafana` exception.

| Need | Reference |
|---|---|
| Signal population, baselines, request correlation, missing data | [Signal methods](./references/signal-methods.md) |
| Log queries | [Splunk SPL](./references/spl.md), [Loki LogQL](./references/logql.md), [Cloud Logging](./references/gcp-logging.md) |
| Metric queries, Mimir limits, scheduled-job alerts | [PromQL & Cloud Monitoring](./references/promql.md) |
| Trace queries | [Tempo TraceQL](./references/traceql.md), [Cloud Trace](./references/gcp-trace.md) |
| Span semantics, attributes, instrumentation, sampling, naming | [OpenTelemetry SDK](./references/otel.md) |
| Collector wiring, Google Telemetry API, WAL, drops, canaries | [Grafana Alloy](./references/alloy.md) |
| SLI/SLO error budgets and multi-window burn-rate alerting | [Burn-rate method](./references/burn-rate.md) |
| Saved searches, cron windows, throttling, actions | [Splunk alerting](./references/splunk-alerting.md) |
| Alert storms, deduplication, Situations | [Moogsoft Onprem](./references/moogsoft.md) |
| Synthetic checks and DNS/BGP/path evidence | [ThousandEyes](./references/thousandeyes.md) |

## 1. Signal querying and interpretation

- **Scope and windows:** Bind queries to service/environment/population, backend/tenant/index, and
  absolute UTC windows. Compare deploys across equal windows around the platform's actual
  deploy/traffic-change timestamp. Record the interval buffered logs cover and query the
  configured log backend for missing history.
- **Encoding and redaction:** Validate copied identifiers against their documented shape and
  preserve trace IDs verbatim. Never concatenate raw values: use dialect literal escaping, and for
  regex matchers apply literal-regex escaping before query-string encoding. Redact secrets,
  tokens, user/session identifiers, sensitive headers/bodies, and SQL literals; prefer
  access-controlled links plus minimal excerpts.

## 2. Alerting, SLIs/SLOs, and scheduled-work freshness

- **Paging bar:** Draft and test with a draft runbook. Before enabling new paging, confirm an
  owner, an actionable summary, and a working link to a human-approved runbook. For existing
  pages, report live state and documentation gaps separately.
  Keep request-ratio and time-based error budgets in their own units (never convert a
  request-ratio budget into downtime minutes), and separate consumed-budget status from current
  alert firing state. Load `grafana` for Grafana rule, silence, or contact-point implementation.
- **Scheduled-work freshness:** Track the last success of each required job and target. Set the
  alert age threshold to `max_freshness_age - (detection + delivery + recovery + scrape/eval/for_lag)`.
  Confirm normal completion plus jitter fits below it. Detect missing telemetry separately
  from stale timestamps by matching full target identities against an independent inventory.
  See [PromQL examples](./references/promql.md#scheduled-work-freshness).
- **Grafana-managed alerts:** Distinguish a disappearing series
  (`MissingSeries`), a successful evaluation returning no data (`No Data`), and a failed
  evaluation (`Error`). Check the rule's configured handling before interpreting alert state
  or recovery.
- **Verification:** Validate syntax (`promtool check rules` / `promtool test rules` for
  Prometheus-format rules — agent-runnable in `observability-engineer` only, setting `TMPDIR`/`TMP`
  for `promtool test`'s temporary TSDB; `sre-assistant` routes both to a human), force the
  condition on a safe non-production target/receiver to observe fire, delivery, and resolve, and
  verify the runbook link exists.

## 3. Telemetry pipelines — where a missing signal gets lost

If a backend query finds the signal but a panel does not, check `grafana` (datasource, variables,
time window) before changing the pipeline. Confirmed platform-managed feeds stay with the platform
owner. Otherwise isolate which boundary dropped the canary:

1. **App never emits:** exercise one request locally and check SDK diagnostics or console exporter.
2. **SDK never exports:** check endpoint, protocol, resource attributes, credentials, and export
   drop counters/logs (`otel.sdk.*` self-metrics are Development).
3. **Collector or exporter drops:** compare [per-stage counters](./references/alloy.md#backpressure-and-data-loss)
   and validate the deployed config before editing.
4. **Backend rejection or misrouting:** query the destination for the canary's service and trace
   ID within the test window.

Route pipeline-config changes to `observability-engineer` and app instrumentation changes to
`software-engineer`.
