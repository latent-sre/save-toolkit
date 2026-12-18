# Dashboard design, reading, review, and visual verification

For live reads, resolve the UID with bounded search and inspect the stored model and queries.
Exports grant no write authority. See [model rules](./http-api.md#dashboard-model-and-edit-rules)
and the [change loop](./http-api.md#dashboard-change-loop).

## Reading and interpreting panels

- Fix **absolute time window**, **timezone**, and **template variables** before interpreting any
  panel (panel time overrides narrow or shift the dashboard window).
- Panel colors, thresholds, or titles (`"healthy"`) prove neither that an alert rule exists nor that
  users are healthy; from a stored model without live query data, mark health **unverified/unknown**.
- `grafana_read.py dashboard --uid <uid> --panel <id>` isolates a Classic or V2 panel (`coverage: configuration_only`); resolve library panels and saved views against the live dashboard. Inspect per-query errors even under HTTP 200 (`obs-analysis` owns rate, percentile, and missing-data logic; the SRE helper queries only Prometheus and Loki).

## Dashboard design

Design-only requests need no live access or change workflow. Use `stack-profile` to identify
data sources and `obs-analysis` for query and SLO semantics. `observability-engineer` implements.

Put the evidence for the reader's main decision first. Order supporting panels by the questions
that follow and omit redundant ones. Choose visualizations that reveal the relevant trends,
comparisons, distributions, or exceptions. Label relevant units and thresholds. Make abnormal
conditions clear even without color. For triage, show who is affected, how severely, and how impact
changes over time. Preserve the time range and relevant filters in links to supporting evidence.

- Distinguish no traffic, zero, missing telemetry, and query failure; never fill an error ratio or
  numerator with `or vector(0)` or null-to-zero. For scrape presence, use
  `count(up{job="<job>"} == 1) or on() vector(0)` after confirming labels (native OTLP push has no
  `up`; Collector/Alloy Prometheus scrape forwarded over OTLP does).
- Preserve unrelated panels and published UIDs; leave Classic/V1 `timezone` unset (V2
  `timeSettings.timezone` defaults to `"browser"`, pick with the owner). Datasource variables switch
  only interchangeable same-type sources; Splunk (`grafana-splunk-datasource`) is Enterprise-only and
  needs confirmed edition, installed plugins (`GET /api/plugins`), and license entitlement. Load
  [alerting](./alerting.md) when design reaches Grafana routing/provisioning.

## Sharing, access, and editor changes

- **Access.** Check effective grants and inherited folder permissions. Recheck after a move.
- **Snapshots & library panels:** **Snapshots** embed queried data outside dashboard permissions
  (data-egress risk: scrub and set expiry, or share an access-controlled live link with window,
  `var-<name>`, and timezone). Inventory all consumers before editing a shared **library panel**.
- **Ownership.** `meta.canSave` reports permission. Check provisioning records and manager metadata
  independently. Change or restore managed dashboards through their owning source, even when writable.

## Read-only review and static hygiene

`sre-assistant` uses only the [read helper](./command-access.md) for terminal access.
For raw HTTP preflight or `dashboard_hygiene.py`, request sanitized results and report gaps.

1. For live reviews, run [preflight](./http-api.md#preflight-api-families-and-stored-version).
   Keep reviews read-only (`Apply repairs now: NO`). Never create snapshots, restore,
   or request write grants.
2. **Offline hygiene.** Use a dashboard export or save the full `grafana_read.py dashboard`
   response (omit `--panel`) as `dashboard.json`. Run the stdlib-only [checker](../scripts/dashboard_hygiene.py)
   with `grafana_read.py` beside it for V2 mapping.
   `python "<absolute-installed-path>/dashboard_hygiene.py" dashboard.json --format json`
   exits `0` for no review-required findings, `1` for review required, or `2` for uncheckable input.
   Resolve library panels and unknown datasource types before judging query coverage.
   Fixed datasource UIDs flag portability concerns. Verify metric types before acting on a `_total` suffix.
3. **Sample queries & visuals:** Exercise bounded `POST /api/ds/query` checks with real variables
   and classify defects, portability/advisory notes, and unverified heuristics by count.

## Visual verification

Query results, `rendererAvailable`, HTTP 200 PNG bytes, and **inspected images** are separate claims:
API or PNG success without viewing the rendered image leaves visuals **`UNVERIFIED`**.

| Access | Next step |
|---|---|
| Authorized browser session | `rendererAvailable=false` never blocks browser screenshots (`BROWSER_AVAILABLE`). Open URL on assigned HTTPS origin, freeze UTC window/variables, use only unsaved view controls (no `filename` arg in Playwright, never enter creds, never follow cross-origin links, never click save/silence/delete). |
| Server renderer available | **Grafana 13 removed the legacy renderer plugin** — use only the **standalone rendering service** (`STANDALONE_SERVICE`) with `renderer_token` JWT. SRE agent uses helper [`render`](./command-access.md#gcx-and-bundled-read-helper-rules); other agents use same-origin `GET /render/d-solo/<uid>/<slug>` (carry `orgId`, `tz`, `var-<name>`, absolute window, `scale=1`, `1200x600`, 45 s timeout, 8 MiB max, header auth). Wait/check dims: hit of `concurrent_render_request_limit` returns a **stock HTTP 200 placeholder PNG** (e.g., `526x202`) — reject dimension mismatches, login pages, or mismatched query/image windows or environments (`env=staging` image != `env=production` queries -> matched evidence `NO`). |
| Unusable / screenshot-only | Explain visible cues marking unverified window/vars/freshness; mark presentation `[unverified]`. |
