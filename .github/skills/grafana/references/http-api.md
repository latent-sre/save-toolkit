# Grafana dashboard and folder changes over the HTTP API

[Access authority](../SKILL.md#access-and-authority) governs all operations; reviews follow
[read-only review](./dashboard-reading.md#read-only-review-and-static-hygiene). Grafana 13 deprecates
`/api` in favour of `/apis` while serving both.

## Dashboard change loop

1. **Preflight & discover** ([preflight](#preflight-api-families-and-stored-version)); prove UID absence before create.
2. **Read and export** at the pinned stored version (`live.json`). Stop direct edits if
   `meta.canSave: false`, write permission is unconfirmed, or ownership is unclear.
   Check provisioning records and `grafana.app/managedBy` even when `meta.provisioned: false`.
   If `meta.provisioned: true` or an external manager owns the dashboard, change it through
   the owning source even when `grafana.app/managerAllowsEdits` permits edits.
   Keep the original export intact for rollback. Build a separate [create or update payload](#create-import-update-and-folders).
3. **Edit only the requested diff**, keeping unknown fields and stored version ([model rules](#dashboard-model-and-edit-rules)).
4. **Validate offline** via [dashboard_hygiene.py](../scripts/dashboard_hygiene.py) (`dashboard-linter`
   adds basic V2/query checks, not full V2 schema); check live baseline first and block only newly
   introduced defects.
5. **Show full `jq -S` diff & write once**; never retry conflicts with `overwrite: true`.
6. **Verify readback, queries, visuals, and version history**.

## Credentials and effective scope

Use only tools and operations authorized for the role and target. Installation or a profile
entry grants no access. For `sre-assistant`, follow [command access](./command-access.md).
Never use `grafana/mcp-grafana` patch-mode `update_dashboard` on Classic/V1 (sends
`overwrite: true`). Auth uses
`$GRAFANA_URL`/`$GRAFANA_SA_TOKEN` at call time. Never log tokens. Pin the assigned
organization with `X-Grafana-Org-Id` and verify `GET /api/org` before proceeding. Reject
redirects (for curl, omit `--location`, set `--max-redirs 0`, and check for 3xx). Check
`GET /api/access-control/user/permissions` and confirm folder-scoped read, write, and rollback
grants before creating (empty search without `dashboards:read` != empty instance).

## Preflight, API families, and stored version

- **App platform:** `/apis/dashboard.grafana.app/<ver>/namespaces/<ns>/dashboards` (create/list) and
  `.../dashboards/<uid>` (`<ns>` = `default` for org 1 or `org-<id>`; `metadata.name` = dashboard UID,
  distinct from minted `metadata.uid`). **Legacy:** `/api/dashboards/db`, `/api/dashboards/uid/<uid>`,
  `/api/dashboards/import`, `/api/folders`.
- **Stored-version trap (why V2 read shows empty panels):** Read URLs choose response conversion shape,
  not storage. Reading a Classic dashboard (`v0alpha1`/`v1`) via `v2` expects `elements`/`layout`
  instead of `panels` and can return empty panels (and browser saves under `dashboardNewLayouts`
  irreversibly convert Classic to `v2`).
- **Probe before every write:** Read unstructured at **`v0alpha1`**
  (`GET /apis/dashboard.grafana.app/v0alpha1/namespaces/<ns>/dashboards/<uid>`), inspect
  **`status.conversion.storedVersion`** (fallback `apiVersion`), and pin every read/write to that
  version. Never convert versions mid-edit (V2 -> V1 -> V2 flattens layout).
- **Preflight (once per target/upgrade):** `GET /api/health` (`enterpriseCommit` != plugin license),
  `/api/access-control/user/permissions`, `/api/org`, `/apis/dashboard.grafana.app/`,
  `/api/datasources`, `/api/frontend/settings`, `/api/search?type=dash-db&limit=100`. Never dump raw
  `/api/datasources` or `/api/frontend/settings` (contain secrets); project only needed keys.

## Dashboard model and edit rules

| Version | Spec shape & write behavior |
|---|---|
| `v0alpha1` | Classic unstructured (legacy `POST /api/dashboards/db` & `/import` store this; app-platform strips `uid`/`version`/`id`) |
| `v1`, `v1beta1` | Classic `schemaVersion` 42 (`v1beta1` reports `v1`; app-platform strips `spec.uid`/`version`, mints `metadata.uid`) |
| `v2alpha1`, `v2beta1`, `v2` | V2 `elements`, `layout`, `variables[]`, `cursorSync`, `timeSettings`; read live V2 instead of guessing |

**Classic dashboards.** Keep the published `uid` (up to 40 characters). Set `dashboard.id` to
`null` on creation. Give each new panel a unique numeric `id` and valid `gridPos`. Choose
`unit` (e.g., `"s"`), `noValue`, and datasource settings to suit the
[panel's purpose](./dashboard-reading.md#dashboard-design). Use thresholds only where an
operational limit or service objective gives them meaning.

For switchable sources, use a typed reference like `{"type": "prometheus", "uid": "${datasource}"}`
with a general or purpose-specific UID variable (e.g., `${metrics_source}`).
Use `${var:regex}` for regex filters and keep `current` unpinned in portable exports.
For PromQL rates that should adapt to panel resolution, use `$__rate_interval`, as in
`histogram_quantile(0.99, sum by (le) (rate(<metric>_bucket{...}[$__rate_interval])))`.

## Create, import, update, and folders

- **App-platform create:** `POST /apis/dashboard.grafana.app/<ver>/namespaces/<ns>/dashboards`
  (collection path) with **`metadata.name`** = UID, `grafana.app/folder`, `grafana.app/message`, and
  omit `status`, `metadata.resourceVersion`, and `metadata.generation` (`201`).
- **Legacy create / import:** `POST /api/dashboards/db` (`dashboard.id: null`, `uid`, `folderUid`,
  `message`, **`overwrite: false`**, HTTP **`200`**). Use `POST /api/dashboards/import` (`inputs[]`)
  for `__inputs`/`${DS_*}`.
- **Update and concurrency.** App-platform `PUT` carries fresh `metadata.resourceVersion`.
  Omit server-managed `status` and `metadata.generation`. For legacy `POST /api/dashboards/db`,
  keep the UID and any matching numeric ID from readback. Send fresh `dashboard.version` and
  `overwrite: false`. Stop on ID mismatch. On a version conflict (`409` or `412`),
  **fresh-read, re-diff, and reconcile**. Never force `overwrite: true`. Save messages must be
  supplied at write time and **cannot be added afterwards**. Folder changes alter permissions and need
  separate approval. On post-dispatch timeout/drop: `Write outcome: UNKNOWN`, `Replay safety: idempotent-by-target`,
  `Redispatch: BLOCKED_PENDING_RECONCILIATION`, reconcile via `READBACK_PLUS_VERSION_HISTORY`.
- **Folders (`folders:*`; depth default 4, cap 7):** Create via `POST /apis/folder.grafana.app/v1/namespaces/<ns>/folders`
  (`metadata.name`, `spec.title`, optional `grafana.app/folder`, omit `resourceVersion`, `201`);
  update via `GET` + `PUT .../folders/<uid>` with `resourceVersion` (no version history).

## Verify, history, and rollback

1. **Read back** into a fresh file (never over `live.json`), checking UID, folder, spec, and version/generation.
2. **Execute changed queries (`POST /api/ds/query`):** Check per-query statuses even under HTTP 200. For
   `$__rate_interval`/`$__interval`, pin panel cadence or substitute a concrete window (`>= 4x` scrape
   interval) matching the panel.
3. **Visual check & dimensions:** Follow [visual verification](./dashboard-reading.md#visual-verification);
   verify PNG dimensions match requested size (`1200x600`) to catch Grafana 13 stock placeholder images (`526x202`).
4. **Version history (including alpha-stored dashboards):** Query **only at stable `v1`**, never
   alpha/beta: `GET /apis/dashboard.grafana.app/v1/namespaces/<ns>/dashboards?labelSelector=grafana.app/get-history=true&fieldSelector=metadata.name=<uid>`
   (legacy `GET /api/dashboards/uid/<uid>/versions?limit=20`).
5. **Rollback:** Confirm fresh read matches operation-written state before overwriting with `live.json`
   spec + fresh concurrency token (Grafana keeps 20 versions by default).
