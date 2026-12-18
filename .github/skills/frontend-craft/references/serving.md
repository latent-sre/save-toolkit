# Production serving and runtime configuration

Follow the deployed server and base path. Verify a production build behind the actual routing
and header configuration. A development proxy or `vite preview` cannot establish those behaviors.

## Configuration

If the same build runs in several environments, validate public runtime settings before
rendering. For example, load same-origin `/config.json` with `cache: "no-store"`, validate the
schema and permitted API destinations, and show an actionable startup error when invalid.
Reject protocol-relative and unexpected cross-origin targets. Never ship secrets in public
configuration, browser bundles or `VITE_*` variables.

## Check the served response

| Request | Expected behavior |
|---|---|
| Root and direct client route | Correct HTML and route after reload. HTML revalidates or uses `no-store`. |
| Versioned asset | Correct bytes and MIME type. Use long immutable caching only for content-addressed assets. |
| Missing JS, CSS, image or font | 404 without SPA fallback or long-lived caching. |
| Unknown API path | API error, never the application shell. |
| Runtime configuration | Fresh JSON with `no-cache` or `no-store`. Verify the active environment. |

Check the effective CSP, framing, content-type, referrer and transport policies on success and
error responses. Verify theme initialization, fonts and assets under CSP. Avoid weakening policy
to fix a build. Handle stale chunks without reload loops or lost input. For cross-origin calls,
confirm the API exposes required response headers such as `X-Request-ID` and `Retry-After`.

## Cloud Foundry static sites

For `staticfile_buildpack`, check the deployable bundle, `Staticfile`, manifest, health check,
routes and runtime configuration generator. Ship built assets. Publish configuration atomically
to the served root. Keep API and asset paths out of the SPA fallback.

For example, with a `dist/` bundle verify `root: dist`, the `location_include` paths
and the generated nginx configuration. Check that `.profile` fails on invalid settings and that
the app serves the generated configuration from its actual document root.

For nginx, inspect header inheritance in nested locations. By default, a local `add_header`
replaces inherited headers. Apply required security headers to error responses with `always`
where appropriate. Keep immutable caching off missing assets. Test direct links and 404s in a local
or authorized test deployment.
