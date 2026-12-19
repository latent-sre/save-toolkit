---
name: pcf-ops
description: >-
  Investigate application failures on Cloud Foundry (PCF/TAS), including crashes, routing errors,
  and failed deployments. Plan human-executed deploys, scaling, cutovers, and rollback.
  Use production-change-gate for approval decisions.
compatibility: Authorized Apps Manager or cf CLI v8 access, or sanitized operator evidence.
argument-hint: "[app, symptom, or deployment plan]"
---

# PCF application operations

Diagnose the application and prepare changes for a human release owner. Never change live state
or operate foundation internals. Follow `production-change-gate` for approval.

## Locate the failure

Confirm foundation, org, space, and app. Identify the affected route or workload, process type,
instances, and UTC window. Compare failing and healthy instances. Check when a revision or
configuration change reached the affected process before attributing a failure to it.

Use only authorized read paths. With shell access, `sre-assistant` may run only the five `cf`
forms below. Mask usernames. If access or output protection is unavailable, ask for sanitized
evidence.

| Apps Manager | CLI | Look for |
|---|---|---|
| Foundation and org/space picker | `cf target` | Target mismatch |
| Overview | `cf app <app>` | Running vs. desired instances by process, CPU and memory |
| Overview events | `cf events <app>` | Crash, restart, restage or scale near onset |
| Application → Revisions | `cf revisions <app>` | Revision history only. Confirm droplet retention separately. |
| Observability → Logs | `cf logs <app> --recent` | Errors by process and instance. Avoid live streams. |

Recent logs are capped. Record the actual time range. For gaps, locate the configured backend
with `stack-profile` and query it with `obs-analysis`.

## Human-only observations

- `cf app <app> --guid` returns the app GUID. For a snapshot of the affected process, use
  `cf curl /v3/apps/<guid>/processes/<type>/stats`. Use historical metrics for trends.
- Check route mappings and service plans in Apps Manager or with `cf routes`, `cf services`
  and `cf service <name>`. Share only sanitized details.
- Never run or request `cf env`, `cf service-key`, `CF_TRACE`, `cf revision` or expanded
  revision details. Treat `cf ssh` and port forwarding as privileged remote access.
  Give the release owner the target, purpose and exit plan under `production-change-gate`.

## Follow the evidence

- [Crashes and health checks](./references/application-crashes-and-health-checks.md) for startup, OOM, stalled workers, Spring Boot or JVM sizing.
- [Router errors](./references/router-errors.md) for failed requests, backend connections or certificate errors.
- [Deploys, scaling, and rollback](./references/deploys-scaling-and-rollback.md) before proposing changes.

Escalate credible platform signals such as simultaneous failures across unrelated apps or
instance loss during cell evacuation. Give the platform team the target, affected routes and
instances, UTC timeline, relevant changes, evidence and open questions.
