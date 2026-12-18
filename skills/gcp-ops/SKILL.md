---
name: gcp-ops
description: >-
  Investigate application-side GCP Cloud Run failures — services and revisions, gcloud logging
  reads, what-changed correlation against revision deploys, and the project-vs-platform boundary.
  Triggers: 'the Cloud Run service is 503ing', 'read the GCP logs',
  'container failed to listen on PORT', 'roll back the Cloud Run service to the previous
  revision'. Use stack-profile to identify runtime and ownership constraints, obs-analysis
  for log queries, and pcf-ops for the PCF side of a migration.
compatibility: Requires read access to the target Cloud Run service and logs; use Cloud Console or an installed gcloud CLI
argument-hint: "[the GCP service or symptom]"
---

# GCP application-side triage (console or gcloud, read-only)

Observe the named Cloud Run service through an authorized read path that keeps credentials
(env vars including `VCAP_SERVICES`, Secret Manager values, raw configs) out of agent context. When
CLI access or output masking is unavailable, ask the human for Console or sanitized excerpts.
Changes require human release owner approval under `production-change-gate`.

## First look

Confirm the caller's explicit project, service, and region (`--project <project> --region <region>`).
Use `gcloud config get-value project` / `run/region` only for single properties if needed, never full
config dumps. Ask the caller or check the team's inventory if the service is unnamed.

| Question | Cloud Console | `gcloud` equivalent |
|---|---|---|
| Service identity and traffic? | **Cloud Run → Services** → select service | Bash only under the guard, `gcloud run services describe <service> --region <region> --project <project> --format='table(metadata.name,status.latestReadyRevisionName,status.traffic)'` |
| Traffic / latency / max instances? | Service → **Metrics** (count, latency, instances, memory) | Use Cloud Monitoring (`request_count` via `obs-analysis`). Note: `request_count` excludes 429s rejected at max instances — count `httpRequest.status=429` in request logs |
| Which revisions exist? | Service → **Revision history** | `gcloud run revisions list --service <service> --region <region> --project <project>` |
| Recent errors? | Service → **Logs** (last hour) | `gcloud run services logs read <service> --freshness=1h --limit=100 --region <region> --project <project>` |

List services if unknown: `gcloud run services list --region <region> --project <project>`. Report the
target, revision names/traffic splits, UTC window, and sanitized error excerpts.

## Revisions — correlate changes with symptoms

Every deploy creates an immutable **revision** (image, env, limits, concurrency). A new deploy
receives traffic **only if** the service still tracks latest: pinned percentage splits persist across
later deploys until `--to-latest` is set, and `--no-traffic` keeps a new revision off the main URL.
Check tagged revision URLs separately — they serve requests independently of main percentage splits.
For revision identity and time in Bash, use `gcloud run revisions describe <revision> --region <region> --project <project> --format='value(metadata.name,metadata.creationTimestamp)'`.
Guarded PowerShell rejects these projections. Use the Console or a sanitized excerpt there.
Never drop the field selection to get a command past the guard.

## Logs — guard-safe filter shapes

```bash
gcloud logging read 'resource.type=cloud_run_revision AND resource.labels.service_name=<service> AND resource.labels.location=<region> AND NOT severity=DEFAULT AND NOT severity=DEBUG AND NOT severity=INFO AND NOT severity=NOTICE AND NOT severity=WARNING' --freshness=1h --limit=50 --project <project>
```

Keep single quotes, `--freshness`, and `--limit`, and validate `<service>`/`<region>` as lowercase
alphanumeric/hyphen identifiers. This PowerShell-safe filter keeps `ERROR+` and omits `429` aborts
logged at `WARNING` — query `httpRequest.status=429` separately when checking capacity rejections.
Because unstructured stdout/stderr stack traces land at `severity=DEFAULT`, check
`gcloud run services logs read` when structured `ERROR+` logs are empty during active 5xxs.
`gcloud logging read` returns newest entries first (`--order=desc`), so under heavy error bursts
`--limit=50` can truncate to seconds; record the actual UTC span covered by the returned rows.
For historical UTC windows, bucket/view selection, and Cloud Logging dialect details, load `obs-analysis`.

## Reading failures

| Code | Documented message | First check |
|---|---|---|
| Start fails | `"Container failed to start. Failed to start and then listen on the port defined by the PORT environment variable."` | Listen on `0.0.0.0:$PORT`, not `127.0.0.1` |
| 429 | `"…aborted because there was no available instance."` | Check instance count vs. max instances; below max points to traffic burst, slow startup, or long requests |
| 500 | `"…no available instance"` or `"…instance could not start successfully"` | Below-max burst (check min instances, startup time, retries) vs. startup/Secret Manager failure (read startup logs) |
| 503 | `"…the HTTP response was malformed or connection to the instance had an error."` | Check in order: [OOM](#oom-evidence); `LIVENESS HTTP probe failed`; framework timeout shorter than request (`server.setTimeout`, Gunicorn `WORKER TIMEOUT`); VPC connector or >800 rps/instance TCP socket exhaustion (verify container `h2c` support before recommending HTTP/2) |
| 503 | `"…probably has reached its maximum container instance limit."` | Instance count vs. max instances and CPU/memory headroom; recommend raising `max-instances` (checking regional quota) or raising concurrency if instances have headroom and are concurrency-safe (lower concurrency only when high concurrency is saturating CPU/memory and inflating latency) |
| 504 | `"…reached the maximum request timeout."` | Compare revision request timeout against slow downstream call; check retry safety before raising timeout (work may still complete) |

If errors appear across multiple services/jobs simultaneously, check for a **billing spend cap**
banner (resuming can take up to 30 minutes after lifting). Read concurrency/limits from the revision
config rather than quoting defaults.

### OOM evidence

Cloud Logging reports: *"While handling this request, the container instance was found to be using
too much memory and was terminated."* (HTTP 500/503; **no exit code 137 to grep**). Writes to the
default writable container filesystem count toward memory (regional ephemeral-disk volume quota
starts at 0 GiB until requested). Read the failing `resource.labels.revision_name` via
`revisions describe` before recommending a memory bump — the current service template may show a newer revision.

## Mitigation you recommend (never run): traffic rollback

Match the failing `httpRequest.requestUrl` to its serving `resource.labels.revision_name`. Show the
effective route and the proposed last-known-good route side by side, citing the routing record.
Confirm each destination can handle its proposed load and is compatible with current callers and data.

- **Service URL.** Prepare `gcloud run services update-traffic <service> --to-revisions <recorded-allocation> --region <region> --project <project>`.
  Supply the full comma-separated list of recorded `REVISION=PERCENT` entries totaling 100. A
  partial list redistributes other traffic. For a recorded `LATEST` share, check which ready
  revision would receive it today. If that revision is failing, propose pinning the recorded healthy
  revision for that share. Use `--to-latest` only for a recorded all-to-latest policy with a healthy
  current target. If the prior allocation is unknown, ask the release owner for the record before
  proposing percentages. See the [traffic assignment reference](https://docs.cloud.google.com/sdk/gcloud/reference/run/services/update-traffic).
- **Tagged URL only.** Restore the recorded tag target with `--update-tags <tag>=<revision>`, or
  propose retiring a newly introduced tag with `--remove-tags <tag>` and caller agreement. Keep the healthy service allocation.
- **Upstream routing.** If a load balancer host or path rule selects the failing destination, take
  that rule and its recorded prior target to the routing owner.

The human release owner executes the approved Tier 2 change under `production-change-gate` (the
incident commander or authorized change approver approves in the active incident channel for
declared incidents). Read back effective routes and verify responses on the
affected URL and 429s in request logs afterward.

## Cloud Foundry → Cloud Run mapping

Read [references/cf-to-cloud-run.md](./references/cf-to-cloud-run.md) before translating PCF habits
into GCP designs or triage.
