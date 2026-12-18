# Trace an edge request

Follow the [read and credential boundaries](../SKILL.md). Record the edge network, hostname,
path, time and request identifier without sensitive query parameters.

## Correlate the request

- Use **Translate Error String** in Edge Diagnostics with the reference (including `#`) or
  Global Request Number. Request forward logs when available. Translate promptly because
  edge logs can expire within hours. For blocked requests, check the AppSec error translator.
- **Get Error Statistics** separates client-facing responses from forwards. Its short sample
  can miss low-volume failures. Compare sustained traffic and error rates over the same window.
- For access denials, match the request to the policy, rule and applied action in Web Security
  Analytics or the configured SIEM. Custom denials can use status codes other than 403.
  A rule match alone establishes neither a block nor a false positive.

## Cache status via debug headers

Have a human use the property's approved debugging method. Enhanced Debug uses a time-limited
token. Request only the needed cache fields. If debug headers are missing, check
`Akamai-Debug-Status` before interpreting the response. Use `Akamai-GRN` for correlation.

Read `X-Cache` at the child and `X-Cache-Remote` at the parent when present. Check
`Akamai-Cache-Status` for both hops. A child miss and a parent hit can serve the request
without reaching origin. Confirm a forward through breadcrumbs, forward logs or origin logs.

| Status at this hop | Interpretation |
|---|---|
| `TCP_HIT`, `TCP_MEM_HIT` | Disk or memory hit |
| `TCP_MISS` | No usable copy here |
| `TCP_REFRESH_HIT` | Revalidated cached copy |
| `TCP_REFRESH_MISS` | Received a replacement from upstream |
| `TCP_REFRESH_FAIL_HIT` | Refresh failed and a stale copy was served |
| `TCP_IMS_HIT` | Conditional request satisfied from fresh cache |
| `TCP_NEGATIVE_HIT` | Cached error response |

## DataStream 2

Confirm destination, fields, sampling and delivery lag. Use `stack-profile` for an unknown
destination and `obs-analysis` for the backend query. Compare client geography (`country`)
with serving edge (`serverCountry`). `turnAroundTimeMSec` includes edge and upstream work.
Check `errorCode`, `cacheStatus` and `breadcrumbs` before assigning cause.

For Splunk, verify the client population before grouping. When midgress is present, confirm
`isMidgress` coverage and select `0` to exclude internal traffic. Remove that predicate only
for a confirmed client-only stream without the field. Keep missing hosts visible and check
coverage before adding dimensions. Status zero means the client connection ended before a
response. Count it separately and avoid inferring who disconnected.

```spl
index=<datastream_index> sourcetype=<datastream_sourcetype> earliest=<start_epoch> latest=<end_epoch> isMidgress=0
| bin _time span=5m
| eval reqHost=coalesce(reqHost, "(missing)")
| eval status=if(match(statusCode, "^(0|[1-5][0-9]{2})$"), tonumber(statusCode), null()),
       cache=if(match(cacheStatus, "^[01]$"), tonumber(cacheStatus), null())
| stats count AS requests, count(status) AS status_known, count(cache) AS cache_known,
        count(eval(status=0)) AS client_aborts,
        count(eval(status>=500)) AS errors_5xx, count(eval(cache=0)) AS not_in_cache by _time, reqHost
| eval pct_status_known=round(100*status_known/requests, 2), pct_cache_known=round(100*cache_known/requests, 2),
       pct_5xx=if(status_known=requests, round(100*errors_5xx/requests, 2), null()),
       pct_not_in_cache=if(cache_known=requests, round(100*not_in_cache/requests, 2), null())
```

Rates use all client requests in the bucket. Suppress a rate when its field is incomplete.
Report missing host volume separately. Compare origin load with **Traffic by Hostname** and
origin requests. A cache miss percentage alone cannot establish origin traffic.
