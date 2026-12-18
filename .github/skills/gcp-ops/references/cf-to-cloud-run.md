# Cloud Foundry → Cloud Run

Check the [migration guide](https://docs.cloud.google.com/run/docs/migrate/cloud-foundry/migrate-from-cloud-foundry-to-cloud-run)
against the workload. Use `stack-profile` to confirm the target and who owns platform changes.

## Choose the runtime

- **Service.** Stateless HTTP or gRPC requests. The ingress container listens on `$PORT`.
- **Job.** Finite tasks such as migrations. Keep locks and [retry-safe effects](https://docs.cloud.google.com/run/docs/jobs-retries)
  even for a single task.
- **Worker pool.** Continuous pull consumers. If using a service for background processing,
  arrange CPU outside requests and a way to resume work. Only requests trigger scale-up from zero.
- **Dedicated instance.** Evaluate lifecycle requirements when the workload depends on instance
  identity. Verify support in the target environment.

## Check migration assumptions

| Cloud Foundry | Cloud Run decision |
|---|---|
| Buildpacks | Source deploys use a Dockerfile when present. Otherwise test the selected Google buildpack and runtime. |
| Gorouter and route services | Inventory host, path and proxy behavior. Plan [load balancing](https://docs.cloud.google.com/run/docs/mapping-custom-domains#https-load-balancer) where required. |
| Service bindings | Never request `cf env` output. Identify `VCAP_SERVICES` consumers. Plan native configuration and Secret Manager access. |
| Scaling and JVM warm-up | Measure startup and load. Tune instance limits, concurrency and startup CPU boost against latency, cost and downstream capacity. |
| Health checks and sidecars | Define startup dependencies and probes. Liveness failures restart containers. Readiness limits routing, with a session affinity exception. Check CPU availability between requests. |
| Events and rollback | Use audit logs for changes and request or container logs for failures. Check [memory evidence](../SKILL.md#oom-evidence) and [traffic recovery](../SKILL.md#mitigation-you-recommend-never-run-traffic-rollback). |

## Private dependencies

For on-premises access, confirm the VPN or Interconnect route, subnet and egress policy.
[Direct VPC egress](https://docs.cloud.google.com/run/docs/configuring/vpc-direct-vpc) requires a
`/26` or larger subnet. For services, budget at least twice the steady-state instance count
in IPs plus rollout overlap. Size jobs separately for overlapping tasks and IP retention.
Test startup connectivity to the real destination with bounded retries.
