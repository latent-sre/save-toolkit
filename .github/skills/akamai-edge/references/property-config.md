# Property changes and recovery

Follow the [approval and execution boundaries](../SKILL.md). Work from the active version and
identify the proposed version, hostname, CP code, network, owner and source of truth.

## Review the effective change

Check matching criteria, parent conditions, rule order and overrides on an affected request and
a control. Estimate the effect of cache key or TTL changes on offload and origin load. Check
debug access after relevant changes. For managed properties, use the owning configuration workflow.

## Verify staging and production

Have the human verify the activated staging version against the public hostname. Use the
verified staging address to preserve the host, SNI and TLS checks. For example, the human can run
`curl --resolve '<public-host>:443:<staging-ip>' 'https://<public-host>/<safe-path>' -D - -o /dev/null`.
Confirm `X-Akamai-Staging` and share only sanitized results.

Before production, give the release owner the exact diff, affected traffic, staging evidence,
expected behavior, monitoring, abort criteria and recovery path. A local sandbox cannot replace
staging. Track activation through full rollout. Check fresh responses from affected regions and
a control, since old and new versions can coexist during rollout. On a missing receipt, have the owner
read back activation state before deciding whether a retry is safe.

## Recovery

Check the activation's `fallbackInfo` for `canFastFallback`, `fallbackVersion` and
`fastFallbackExpirationTime`. Confirm the previous version is suitable and eligibility is current
before proposing Fast Fallback. Otherwise allow for a full activation of a known-good version.
For a first activation, establish an alternative recovery path before proceeding.

## Cache purge

Specify the network explicitly. Select the narrowest effective URL, cache tag or CP code.
Confirm the origin serves the intended version and can handle refetches before purging.

- **Invalidate** for normal updates. Subsequent requests revalidate. Stale service may remain
  possible during origin failures depending on configuration.
- **Delete** when a stale response would be unacceptable. Plan for the added origin load.

A production purge has no undo. If the outcome is unknown, reconcile it before retrying.
Verify the returned content on the affected route and check origin health. Use [cache status by hop](./edge-triage.md#cache-status-via-debug-headers) as
supporting evidence. A completed purge alone cannot prove the corrected content is served.
