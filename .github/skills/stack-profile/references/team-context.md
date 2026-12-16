# Team context

Confirm which of these leads apply to the target service before relying on them.

- **Hosting.** For on-premises PCF/TAS applications, start with Apps Manager. The application
  team handles the app and its routes. The platform team handles foundation components such
  as Diego and Gorouter. For Akamai, distinguish property and WAF configuration from the
  provider's network.
- **Cloud planning.** The team's migration plan names GCP and considers Cloud Run for PCF
  workloads. It excludes self-managed Kubernetes and leaves GKE unapproved. Check the
  project's runtime decision and ownership split with the responsible team.
- **Signals.** PCF applications may send logs to Splunk or Loki and metrics to PCF App Metrics
  or Mimir. Grafana panels can identify the data source. Check for Tempo instrumentation
  before assuming trace coverage. Confirm the destination of each Akamai DataStream feed.
- **Coordination.** ITO coordinates the incident bridge and paging. Check the service record
  for the responsible owner and which change record governs the target (Remedy or Jira).
