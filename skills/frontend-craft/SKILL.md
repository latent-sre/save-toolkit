---
name: frontend-craft
description: >-
  Design, build, integrate, refactor and verify web interfaces, including React and Vue
  applications, forms, tables and operator consoles. Use api-craft for backend contracts and grafana for
  Grafana dashboards.
argument-hint: "[interface, user workflow, or problem to improve]"
---

# Frontend craft

Start with the user's task and the outcome they should see. Build a working path through the
real API contract early. Respect the project's framework, design system, router, lockfile and
delivery model. Modernize within scope when the improvement justifies migration and maintenance costs.

## Design the workflow

- For a new app or substantial redesign, establish the audience, most important action,
  information hierarchy, density and visual direction. Use deliberate typography, spacing
  and color. Name actions by their effects. Respect reduced motion.
- Make loading, empty, stale, failed and successful states distinguishable. Preserve input,
  navigation and focus through validation and recovery. Isolate independent panel failures.
- Put shareable, non-sensitive filters, sorting, pagination and tabs in the URL. Choose paging
  or virtualization from measured rendering cost and data volume.
- Make the current identity, role and environment clear where they affect decisions. Explain
  unavailable actions. Enforce authorization on the server. Confirm destructive or bulk actions
  with target, count and environment. Focus Cancel and require target entry for irreversible
  or fleet-wide actions.
- Use semantic controls, accessible names, visible focus and keyboard navigation. Pair status
  color with text or icons. Check AA contrast, reflow at 320 CSS pixels and pointer targets
  of at least 24 × 24 CSS pixels, aiming for 44 × 44 on touch interfaces.

## Read the relevant reference

- [Stack and integration](./references/stack.md) for design tokens, library selection, forms,
  API state, identity changes and retries.
- [Serving](./references/serving.md) for routing, caching, deployment and runtime configuration.

## Verify what changed

Exercise a local control by its accessible name and check the result. For shared components
and theme changes, exercise representative workflows across supported themes, desktop and narrow
screens. Check keyboard focus and run available accessibility checks such as `axe-core` in a real browser.

For routing or delivery changes, test the production build with its actual server configuration.
For a new app, run type, lint, component and production build checks and exercise the primary
workflows end to end. Reuse valid results. Report gaps when a browser or service is unavailable.
