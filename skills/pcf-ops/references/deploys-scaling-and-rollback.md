# Deploys, scaling, and rollback

Prepare commands for the human release owner under `production-change-gate`. Use the incident
fast path only for covered actions approved by the incident commander or authorized change
approver. Cancellation requires the full gate. Verify version-sensitive behavior in nonproduction.

## Determine serving impact and whether staging occurs

| Proposed action | What changes |
|---|---|
| `cf scale <app> [--process <type>] -i <n>` | Changes instance count without restarting survivors or staging. Check downstream capacity and quota. |
| `cf scale <app> -m/-k/-l [-f]` | Stops and starts the whole app, even with `--process`. No staging. Prompts without `-f`. Log rate (`-l`) needs CLI v8.4+ and CAPI v3.112+. |
| `cf restart-app-instance <app> <i> --process <type>` | Restarts one instance. Confirm the zero-based index and remaining capacity. |
| `cf restart <app>` | Reloads runtime settings. An unstaged latest package triggers staging and requires full release checks. Confirm package state first. |
| `cf restage <app>` | Rebuilds the droplet for changes consumed during staging. Correct buildpack selection in the manifest or push configuration. |
| `cf push` with a new package | Stages a droplet, even with rolling deployment or resize flags. Apply full release checks. |

Ordinary restart and restage stop all instances. Rolling mode replaces web instances in batches,
then restarts non-web processes together. Check worker interruption and quota for
`--max-in-flight` extra instances (default one).

An active or paused deployment can block web scaling. Check its state first. Manual scaling can unbind
App Autoscaler. Record the policy, verify the binding afterward and assign restoration if needed.
Treat Apps Manager memory, disk and log-rate changes as outage risks at next start.

## Choose a rollout

Check compatibility across versions, shared data and background work. If overlap is unsafe,
isolate the workloads or plan an approved outage to drain traffic and stop the old version
before starting the new one.

- **Rolling.** Use `--strategy rolling` when versions can coexist within one app.
- **Blue-green.** Before pushing green, confirm its distinct app name and exclude production
  routes from its manifest and existing mappings. Verify `--no-route` behavior in nonproduction
  before relying on it. Isolate worker side effects separately. Confirm only the test route
  reaches green, then smoke-test it. Map the production route and verify green serves real
  requests before unmapping blue. Keep blue available through soak.
- **Canary.** Experimental. Requires CLI v8.8+ and CAPI v3.173+. With CAPI v3.189+,
  `--strategy canary --instance-steps 5,10,20` specifies percentage weights. Check telemetry at
  each pause before proposing `cf continue-deployment` or `cf cancel-deployment`. Budget for steady state, one extra
  paused instance and `max_in_flight` overlap. Confirm peak quota in nonproduction.

## Recover from the observed state

- **Routes.** Before production mapping, isolate green. While both serve, unmap green. If blue
  was unmapped, remap it and verify service before removing green. Preserve domain, hostname
  and `--path`. After blue is deleted, restore the previous artifact and configuration.
- **Revision.** `cf rollback <app> --version <n> [-f]` prompts without `-f` and defaults to rolling.
  Hold rollback until the droplet is confirmed available and quota covers `--max-in-flight`
  extra instances (default one).
  Rollback creates a higher revision restoring the droplet, environment, commands and sidecars.
  Restore routes, bindings and scale separately if needed.
- **Cancellation.** Confirm the active deployment belongs to this release. Cancellation resets
  the droplet and can restore the failing version during rollback. Environment and binding
  changes persist. Downtime is possible.

Plan separately for migrations (`database-reliability`) and external effects. Lead with
`draft — unapproved`, `ready`, `blocked` or `unverified`. Include the target, artifact and manifest
digests, approval record, human-run steps, hold points, verification, abort thresholds,
phase-specific recovery and unresolved assumptions.
