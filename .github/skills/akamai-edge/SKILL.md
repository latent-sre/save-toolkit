---
name: akamai-edge
description: >-
  Investigate Akamai delivery errors, cache behavior, WAF decisions and mPulse performance.
  Prepare property changes and cache purges. Use incident-investigation for active incident
  decisions and obs-analysis for backend queries.
compatibility: Authorized Akamai views, configured telemetry or sanitized operator evidence.
argument-hint: "[hostname, request, symptom, or proposed change]"
---

# Akamai edge operations

Work within the customer's properties and policies. Use only reads permitted for your role.
For example, a Grafana-only browser grant does not cover Akamai Control Center. When access
is unavailable, request sanitized operator evidence. Never request credentials, debug tokens
or raw sensitive headers.

## Trace the request

Identify the hostname, path, network, UTC window and affected population. Compare an affected
request with a healthy one. Establish which stages handled each request, from DNS and TLS
through edge policy and cache to any origin forward. Translate reference numbers promptly.

| Question | Read |
|---|---|
| Which hop served or rejected a request? | [Edge triage](./references/edge-triage.md) |
| Which users or page stages slowed down? | [mPulse](./references/mpulse-rum.md) |
| What will a rule, activation or fallback change? | [Property configuration](./references/property-config.md) |
| What should be invalidated or deleted? | [Cache purge](./references/property-config.md#cache-purge) |

## Keep authority clear

- Triage is read-only. A human runs debug requests and staging probes. Escalate suspected
  provider-wide issues to Akamai support with affected properties, times and evidence.
- Prepare a version diff, verification and recovery plan. A human release owner or approved
  protected automation executes authorized staging and production activations and purges.
  Follow `production-change-gate` for production. An agent never activates or purges.
- Give suspected false positives and sanitized samples to the security policy owner.
  Never relax WAF protections directly.
