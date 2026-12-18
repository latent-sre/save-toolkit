# Crashes and health checks

## Distinguish failure modes

- **Exit 137** suggests SIGKILL. Look for `(out of memory)` in `app.crash` or process logs.
  Its absence does not rule out OOM. Compare memory usage with the affected instance’s quota
  before the crash. A replacement’s current usage cannot rule out an earlier memory spike.
- **Startup failure.** Check that web processes listen on the assigned `$PORT` on a reachable
  interface. Compare startup time with the previous droplet and investigate warm-up, migrations
  or classpath changes. `cf push -t` sets the startup window. `--invocation-timeout` limits
  one probe. Check foundation limits before proposing a change.
- **Stalled worker.** A `process` check can pass while work stalls. When work is queued, track
  completions and the age of the oldest pending item.

## Interpret probes

A `port` check tests TCP connectivity. An `http` check expects HTTP 200 on the configured path.
A `process` check tests liveness of the process itself. Check the deployed configuration.

Failed liveness checks trigger restarts. Failed readiness checks withdraw an instance from routing
without restarting it. Configure readiness in the manifest. `cf set-health-check` changes liveness.
A dependency outage can cause a restart loop if liveness depends on it.

For Spring Boot, verify the main listener even when the management port is healthy. For interrupted
requests, compare `spring.lifecycle.timeout-per-shutdown-phase` with the platform stop grace period.

## JVM memory

Check the deployed buildpack and JRE against the compiled application. Inspect `JBP_CONFIG_OPEN_JDK_JRE`
for the classic buildpack and `BP_JAVA_VERSION` where supported.

At startup, the Java buildpack memory calculator budgets heap, metaspace, thread stacks,
code cache and direct memory against `$MEMORY_LIMIT`. Compare loaded classes and thread estimates
with the actual workload. Check whether a pinned `-Xmx` leaves room for non-heap memory.
Identify the source of pressure before recommending a larger container.
