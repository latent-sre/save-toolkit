# Gorouter errors

Use `X-Cf-RouterError` from an approved capture or operator. Never probe untrusted routes.
Correlate the affected host, path, UTC window and request ID with router and app logs.

| Header | Typical response | Check |
|---|---|---|
| `unknown_route` | 404 | Exact route mapping. A missing targeted instance can return 400. |
| `no_endpoints` | 503 | Route exists. Check healthy, registered backends. |
| `endpoint_failure` | 502 | Backend selected. Confirm whether the request reached the app. |
| `Connection Limit Reached` | 503 | Backend connections and saturation |
| `route_service_unsupported` | 502 or 503 for WebSocket upgrade | Route service configuration |
| `empty_host` | 400 | Host header and upstream load balancer |
| `invalid_cf_app_instance_header`, `invalid_cf_process_instance_header` | 400 | Instance selection headers |
| `max-request-size-exceeded` | 431 | Request line and header size |

For `endpoint_failure`, check TLS handshake (525), hostname (503), certificate verification
(526) or client certificate rejection (496). A router-log 499 indicates client cancellation
before response headers.

For intermittent failures on reused connections, compare the app server’s idle timeout with
Gorouter’s effective backend timeout. A shorter app timeout can close a socket during reuse.
Confirm the mismatch before proposing changes.

For `ExpiredOrNotYetValidCertFailure`, ask the platform team to check certificate validity
and clock alignment between Gorouter and the Diego cell.
