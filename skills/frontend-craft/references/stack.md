# Stack, design and integration

## Choose or improve the stack

Use the project's manifests and lockfiles. For a new app, compare supported frameworks and
component kits against the workflow, accessibility, team experience, licensing and maintenance.
For refactors, prefer a maintained library when it removes more complexity than it introduces.
Respect dependency approvals. Avoid replacing the stack for a local fix.

For example, if multiple views implement retries and caching differently, compare a shared
client or server-state library with repairing each copy. Check cancellation, request deduplication,
staleness and bundle cost before choosing.

Verify compatibility across the runtime, framework, compiler, plugins, lint rules, tests and
generated clients before an upgrade. Check the actual project references and path aliases in
both TypeScript and the bundler. For Vue, include template checking. Isolate incompatible
code generation tooling when that avoids blocking an otherwise supported upgrade.

## Make the interface coherent

- Give each interaction one owner. Avoid competing focus traps, portals and keyboard handlers.
  Verify CSS layer order when mixing kits.
- Derive semantic tokens for text, surfaces, borders, focus, density and motion. Separate brand,
  chart and status colors. Use consistent units, timezone labels and aligned numeric columns.
  Preserve precision in formatted identifiers and measurements.
- Render API and log values as text. Sanitize required rich content and allow only approved
  link schemes such as `https:`, `http:` and `mailto:`. Mask personal data and keep it
  out of URLs, titles and telemetry.

## Bind the UI to the API

- Use the owning schema and existing client. Verify generated types for nullability,
  pagination and streaming. Follow `api-craft` for contract changes. Preserve opaque cursors,
  encode them for transport and deduplicate appended rows by stable identity.
- Key server data by identity, tenant, resource, filters, ordering and page. Show freshness.
  On logout or tenant change, cancel reads, close streams, isolate caches and prevent late
  responses from restoring old data. Coordinate other tabs.
- Keep validation errors near the field. Preserve edits and offer a safe next step with a
  request ID when available. Keep stack traces and raw error payloads out of the interface.
- After an uncertain write, reconcile state before retrying. Follow the API's replay and
  precondition rules. Reuse an `Idempotency-Key` only for the same unchanged intent.
  On `If-Match` failure, preserve edits while refreshing the current version. Honor
  `Retry-After` within a bounded wait when the contract permits a retry.
- Choose polling, server-sent events or WebSockets from freshness and load. Give reconnection
  one owner, bound retries with jitter and recover missed events. Keep credentials out of URLs
  and follow the project's session, cookie and CSRF protections.
