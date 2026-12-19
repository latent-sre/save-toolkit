---
name: api-craft
description: >-
  Design, build or change HTTP APIs, webhook receivers, and HTTP clients. Covers consumer
  contracts, integrations, failure behavior, and durable work accepted by an API. Triggers:
  'add an endpoint', 'build an API', 'wrap X behind an API', 'integrate an upstream API'.
  Not for standalone workers, schedulers or persistence changes (software-engineer),
  UI work (frontend-craft), or schema migrations, query plans, pool tuning, and live database
  operations (database-reliability).
argument-hint: "[the HTTP API or integration to build or change]"
---

# API craft

Model resources around consumer needs. Keep storage details private. Walk a common workflow
from discovery to completion. Remove unnecessary calls, align conventions, and clarify what
each response guarantees. If clients coordinate calls to enforce one rule, consider a single
server operation. Keep client-only integrations in their existing entrypoint.

Redesign endpoint boundaries or replace duplicated integration code when the benefits
justify migration. Consider framework features, maintained SDKs, and generated clients.
Preserve validation, deadlines, and retry guarantees. Follow project manifests and lockfiles.
Verify compatible releases against official docs for new APIs and upgrades.

## HTTP API & OpenAPI contracts

- **Evolution.** Preserve consumer, error, pagination, version, and identity contracts unless
  changes are authorized. When consumers cannot migrate together, expand → migrate → contract.
  Verify client retirement before removal. A `Sunset` header alone is insufficient.
- **OpenAPI.** Edit the owning spec or handlers and models. Regenerate committed schemas
  in CI and fail on drift. Run existing contract checks. Verify unique operation IDs and
  generated clients' handling of required fields, nullability, and streamed item types.
- **Response & boundary hygiene:** Exclude internal fields and exception traces from responses; carry
  correlation/trace IDs (trusting inbound IDs only per ingress policy); bound collections and enforce
  deterministic cursor tie-breakers. Desktop-only tools bind loopback and reject untrusted `Host` headers.
- **Identity & DB:** Reuse the service's existing authentication/SSO mechanism, enforce object/tenant authorization on every
  route/replay, fail closed, and send auth changes to independent review. Apply CSRF and deliberate
  CORS checks for browser clients. Keep DB queries parameterized and transactions short — never hold a
  transaction open across an outbound network call.

## Idempotent writes & concurrency

- Choose native idempotence, client-chosen IDs, preconditions (`If-Match`), or keyed replay.
- **Keyed replay.** Look up `Idempotency-Key` within the documented caller, tenant, and
  operation scope. Compare the stored and incoming normalized request fingerprints before
  replay. Reject mismatches. Account for target and API version in the scope or fingerprint.
  Follow the API's conflict contract and bound waits for in-flight requests. Keep secrets
  and cookies out of replay records. Enforce business uniqueness beyond key expiry.
- **Atomic local commits:** Claim the unique key and commit mutation + receipt together under DB isolation
  (in-process locks and check-then-insert fail across instances). Protect read-modify-write separately
  against stale writers, and test both sides of commit as well as crash/restart recovery.
- **Remote effects:** Cannot share a local DB transaction. Retry only within provider-documented
  idempotency windows; otherwise an interrupted call stays `UNKNOWN` until authoritative readback or
  operator reconciliation.

## Webhooks & durable background work

- **Webhooks.** Verify the signature over the exact content the provider signs. Enforce its
  freshness and replay rules before acceptance. Deduplicate authenticated deliveries in
  persistent storage by source and stable event or delivery ID. Test invalid signatures,
  tampering, redelivery and, where required, missing or stale signed timestamps.
- **Accepted background work:** Persist pending work atomically with the state creating the obligation
  and resume it on startup/runtime (never `BackgroundTasks` or in-memory threads). Use transactional
  queues or an outbox (marking sent only after durable broker acceptance).
- **Queue consumers:** Commit event-ID deduplication and local effects together before acking. In Celery,
  `task_acks_late=True` alone acknowledges worker-process death; redelivery requires
  `task_reject_on_worker_lost=True` and `worker_prefetch_multiplier=1` (so dying workers do not hoard
  tasks). Crash-requeued tasks do not increment Celery's `max_retries`, so bound poison crash loops
  externally with broker delivery-limit dead-lettering or a persisted attempt counter (never reset IDs
  to recycle poison messages). On Redis brokers, redelivery waits for `visibility_timeout`, which also
  duplicates tasks running longer than that timeout. On shutdown,
  stop intake, drain within deadline, and fence stale lease owners at the write boundary.

## Consuming upstream APIs

- Validate untrusted upstream payloads into owned models (bound response size and isolate untrusted
  content as data for LLM consumers).
- **Origin & redirect binding:** Validate redirect/pagination targets against allowed origins and never
  forward credentials, cookies, or signed headers cross-origin. Enforce connection-time egress checks
  on user-supplied URLs.
- **Deadlines & retries:** Enforce one monotonic budget across pool wait, connect, read, and retry
  sleeps, and one retry owner across SDK/transport layers. Retry only transient failures of repeat-safe
  calls, honor `Retry-After` (seconds or HTTP date) within the remaining budget, release responses before
  sleeping, and bound concurrency/backpressure per upstream.

## Implementation guidance

For FastAPI services, read [FastAPI and SQLAlchemy](./references/fastapi.md).
For Go servers, see “Go HTTP services” in `go-craft`.
