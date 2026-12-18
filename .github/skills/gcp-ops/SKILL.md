---
name: gcp-ops
description: >-
  Investigate Cloud Run service failures, correlate errors with revisions, and prepare traffic
  rollback plans. Use for startup failures, 429s, 5xxs and Cloud Run logs. Use obs-analysis for
  log queries and pcf-ops for the Cloud Foundry side of a migration.
compatibility: Authorized Cloud Console or gcloud access, or sanitized evidence from an operator.
argument-hint: "[the GCP service or symptom]"
---

# Cloud Run triage

Use read-only observations. Prepare changes for the human release owner under `production-change-gate`.
Keep raw configuration, environment variables and secrets out of the session. If access
or output masking is unavailable, ask for sanitized evidence.

## First look

Confirm project, region and service. Use `stack-profile` to resolve ownership or conflicting
targets. Read only individual CLI defaults with `gcloud config get-value project` or
`gcloud config get-value run/region`.

| Question | Cloud Console | Read or check |
|---|---|---|
| Service identity and traffic? | **Cloud Run → Services** → select service | Bash only under the guard, `gcloud run services describe <service> --region <region> --project <project> --format='table(metadata.name,status.latestReadyRevisionName,status.traffic)'` |
| Traffic and capacity? | Service → **Metrics** | Compare request count, latency, instances and memory. `request_count` excludes requests rejected before reaching a container. |
| Which revisions exist? | Service → **Revision history** | `gcloud run revisions list --service <service> --region <region> --project <project>` |
| Recent logs? | Service → **Logs** | `gcloud run services logs read <service> --freshness=1h --limit=100 --region <region> --project <project>` |

List services if unknown: `gcloud run services list --region <region> --project <project>`. Report the
target, revision names/traffic splits, UTC window, and sanitized error excerpts.

## Revisions — correlate changes with symptoms

Match the failing host, path and UTC window to `resource.labels.revision_name` in request logs.
Compare error rates across revisions that served traffic. Check tagged URLs separately.
Pinned splits or `--no-traffic` can keep a new revision off the main URL.

For revision identity and time in Bash, use `gcloud run revisions describe <revision> --region <region> --project <project> --format='value(metadata.name,metadata.creationTimestamp)'`.
Guarded PowerShell rejects these projections. Use the Console or a sanitized excerpt there.
Never drop the field selection to get a command past the guard.

## Check log coverage

```bash
gcloud logging read 'resource.type=cloud_run_revision AND resource.labels.service_name=<service> AND resource.labels.location=<region> AND NOT severity=DEFAULT AND NOT severity=DEBUG AND NOT severity=INFO AND NOT severity=NOTICE AND NOT severity=WARNING' --freshness=1h --limit=50 --project <project>
```

Use single quotes, bounded time and row limits, and lowercase service and region names
containing only letters, digits and hyphens. Report the actual UTC span. Fifty rows may
cover seconds. This filter omits `WARNING` and `DEFAULT`. Check 429s separately and inspect
service logs for unstructured errors. Use `obs-analysis` for historical windows and log views.

## Diagnose failures

Compare request, container and system logs for the same window. Use the message to distinguish
platform failures from application responses.

| Signal | What to check |
|---|---|
| Startup failure or 500 with instance startup error | Check the ingress listener on `0.0.0.0:$PORT`. Inspect startup logs for exit, probe or secret access failures. |
| 429 or 500 with no available instance | Check bursts, startup time and long requests. Match `httpRequest.status=429` to Cloud Run’s rejection message. Separate application rate limits. |
| 503 with a malformed response or lost connection | Check for [memory termination](#oom-evidence), failed liveness probes or a framework timeout. Investigate network or connection limits when failures cluster by destination or load. |
| 503 at the instance limit | Compare the affected revision’s instance count with its effective maximum. Check CPU, memory, latency and concurrency. |
| 504 | Find which deadline expired. Work may continue after the response. Check whether it completed and whether retrying could duplicate effects. |

Check the scaling mode. Under autoscaling, use the traffic split to determine each revision’s
share of the service maximum. A lower revision limit caps it further. Check regional quota and
downstream capacity before proposing more instances. Raise concurrency only with headroom and
safe parallelism. Lower it when contention drives latency.

For simultaneous failures across services, check shared dependencies, quota and billing.
Escalate with the affected targets, UTC window and evidence.

### OOM evidence

Look for “using too much memory and was terminated” in Cloud Run logs. Compare memory usage
with the affected container’s limit on the failing revision. Check that revision in the Console
or request a sanitized excerpt. Writes to the default writable filesystem count toward memory.

## Mitigation you recommend (never run): traffic rollback

Match the failing `httpRequest.requestUrl` to its serving revision. Compare current routing with
the recorded healthy route. Confirm capacity and compatibility with callers and current data.
If the prior target or allocation is unknown, obtain the routing record before proposing a change.

- **Service URL.** Prepare `gcloud run services update-traffic <service> --to-revisions <recorded-allocation> --region <region> --project <project>`.
  Supply all `REVISION=PERCENT` entries totaling 100. Partial updates redistribute traffic.
  Check which revision would receive a recorded `LATEST` share now. If unhealthy, propose
  pinning the recorded healthy revision for that share.
  Use `--to-latest` only to restore a recorded all-latest policy with a healthy target.
- **Tagged URL only.** Preserve service percentages. Restore the tag with `--update-tags <tag>=<revision>`
  or, with caller agreement, retire a new tag with `--remove-tags <tag>`.
- **Load balancer.** Give the routing owner the affected host or path rule and recorded target.

The human release owner executes the approved [traffic change](https://docs.cloud.google.com/sdk/gcloud/reference/run/services/update-traffic)
under `production-change-gate`. Allow for propagation. Verify new requests on the affected URL
reach the intended revision and compare error rates, 429s and latency with the prior baseline.
Without fresh traffic, report recovery as unconfirmed.

## Cloud Foundry → Cloud Run mapping

Read [references/cf-to-cloud-run.md](./references/cf-to-cloud-run.md) before translating PCF habits
into GCP designs or triage.
