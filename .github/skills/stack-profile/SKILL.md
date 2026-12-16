---
name: stack-profile
description: >-
  Use when identifying a project's stack, choosing a runtime or infrastructure, resolving
  conflicting environment information, or finding where a service sends logs, metrics or traces.
argument-hint: "[the project, environment, or technology decision]"
---

# Stack profile

Start with the decision and the target project, service, and environment. Use the evidence
that can settle that decision. A question about one service rarely needs a full inventory.

## Establish what applies

- Check the project's requirements and ownership records. Follow the relevant path from
  manifests and lockfiles through build and deployment configuration. When actual behavior
  matters, check the deployed revision or runtime evidence through an authorized source.
- Distinguish what runs today, what the project requires, and what someone has proposed.
  If sources disagree, check their scope and freshness. Explain any remaining uncertainty
  that could change the recommendation.
- Use the [team notes](references/team-context.md) when the caller or trusted project guidance
  identifies them as relevant. A shared technology alone does not establish that connection.
  Project requirements and evidence take precedence over team defaults. Stay within the
  permissions granted for the task and role.

## Make the decision

**Existing project.** Work within its supported stack and conventions. When a change is
warranted, explain the benefit, affected consumers, migration cost, and who would operate it.

**New workload.** Compare viable choices against workload requirements, security constraints,
the team's ability to maintain them, and operating cost. Recommend a fit and name the
trade-off most likely to change the choice.

**Observability.** Find the signal for the affected service and environment. Check the service
record, exporter or log routing, and dashboard data source as needed. Confirm coverage for
the requested time window before interpreting missing results. If the destination is unclear,
identify the next check that would locate it. Use `obs-analysis` for the query language.
