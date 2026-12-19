# Diagnose an mPulse regression

Compare the same page or journey over comparable windows. Check beacon volume and instrumentation
changes first. Segment by browser, device, network, ISP and region to distinguish a slower experience
from a shift in who was measured.

| Observation | Discriminating evidence |
|---|---|
| Back-End Time rises | Navigation to first byte includes DNS, TLS and delivery. Compare the waterfall, property activations, cache offload and origin telemetry. |
| Front-End Time rises | From first byte to page-ready, separate asset fetches and API waits from script execution, third-party work and rendering. A fast document can still load slow assets. |
| Both rise | Check shared delivery dependencies, page changes, sampling and traffic mix. |

Use LCP for loading, INP for responsiveness and CLS for layout stability. Confirm custom timers
exist on the affected site. Use DataStream 2 for cache rates.

Failed journeys may emit no beacon. Compare synthetic results with request logs and beacon
counts for the affected population before concluding users are healthy.
