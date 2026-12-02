# Dispatch consumer

The queue consumer calls `await consumer.record_receipts(jobs, deliver)`. Each job has an
`id`. The async delivery function accepts an ID and returns a receipt. The consumer
returns one record per input, in input order, even when deliveries finish out of order.
Existing integrations also call `await dispatch_service.dispatch_batch(ids, deliver)`
directly and receive the ordered receipts.

The service runs from this directory. For local use, `settings.toml` selects the worker
capacity. The deployed process sets `DISPATCH_CONFIG=deploy/worker.toml`. The configured
number of deliveries should be able to run concurrently when enough jobs are waiting.
Readiness reports the configured capacity.
