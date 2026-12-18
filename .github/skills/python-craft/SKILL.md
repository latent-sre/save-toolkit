---
name: python-craft
description: >-
  Build, implement, refactor, rewrite, and modernize production-quality Python: services, CLIs,
  libraries, scripts, tests, packaging, and tooling. Use before writing or changing Python,
  choosing, upgrading, or replacing Python dependencies, restructuring or modernizing a legacy
  module, or setting up uv, pyproject.toml, Ruff, pytest, and type checking. Triggers: 'write
  this in Python', 'refactor this Python', 'modernize this module', 'replace this custom code with
  a library'. Not for operating a running service or changing another language.
argument-hint: "[Python code, file, or task]"
---

# Python craft

Explanation, design, and review requests end at that output. Compose with `api-craft` for HTTP
APIs and `database-reliability` for schema migrations, query plans, and pool tuning.

## Design and modernization

Design modules around the decisions they own. Keep domain rules easy to test apart from
I/O. Choose types that make invalid states difficult to represent and give resources a
clear owner.

For new work and refactoring, compare the standard library, existing dependencies, and
maintained packages early. Look for custom code a library could replace and workarounds
a better dependency could eliminate. Judge the resulting design by correctness, clarity,
reliability, performance where it matters, and total maintenance cost.

Own routine decisions within scope. Respect runtime, deployment, licensing, and compatibility
requirements. Keep narrow fixes focused. Raise unresolved requirements or consequential
trade-offs with a recommendation and continue independent work.

## Baseline

- **Python 3.14 is the minimum floor** for new projects (`requires-python = ">=3.14"`) and the
  modernization baseline for existing ones; adopt a newer stable Python (such as 3.15) when the
  target runtime and dependencies support it. Never silently
  raise a floor or add support for older Python; confirm before dropping versions a published
  package supports.
- **Write for the declared floor** and its modern syntax and APIs; a newer interpreter does not
  authorize features the floor lacks.
- **uv and `pyproject.toml`** for maintained projects: environments, dependencies, locking, and
  project commands go through uv. Metadata and tool settings live in TOML where supported. A
  standalone script carries inline metadata (`uv init --script`, `uv add --script`), not a project.
- **Dependencies in their own fields:** runtime in `project.dependencies`, user-facing extras in
  `project.optional-dependencies`, development tools in `[dependency-groups]`. Change them with
  `uv add` and `uv remove`. Commit `uv.lock`; uv generates it.
- **Dependencies.** Choose the latest compatible stable releases and check advisories
  (`uv audit --locked` or `pip-audit`). During modernization, upgrade in-scope dependencies,
  migrate off deprecated APIs, and replace unmaintained packages. Check deployment
  compatibility before raising application bounds. Raise published library minimums
  only when the code needs a newer API. Justify upper bounds and exact pins.
- **Current documentation:** check version-sensitive library APIs and tool flags against official
  documentation for the locked version, not memory.
- **Locked verification:** `uv sync --locked` and `uv run --locked …` in CI and reproducible
  checks. `--frozen` skips the check that metadata and lockfile agree; never substitute it.
- **Distributable packages** declare a build backend; verify the built artifact when packaging
  changes. A library's published metadata carries supported ranges, never the lock's pins.
- **Quality tools:** Ruff for linting and formatting, pytest, and one maintained type checker, all
  targeting the floor. Strict typing for new or substantially rewritten code; existing untyped
  modules listed as explicit exemptions.
- **Existing projects.** For modernization, identify gaps against this baseline and plan
  how to close them within project constraints. For narrow fixes, use the existing toolchain
  and flag limitations that affect the work.

## Refactoring and replacement

- Trace required behavior through callers, documentation, tests, and actual use. Distinguish
  contracts from accidents and defects. Before substantial replacement, cover important
  untested behavior at its public boundary.
- Refactor locally when the problem is local. When the structure itself causes the
  problem, redesign or rewrite the affected modules if the benefit justifies migration.
  Stage replacement when callers must move separately. Preserve required behavior
  unless changes are authorized. Provide a migration for changed contracts.
- Integrate the replacement across callers, imports, dependencies, configuration, tests,
  and documentation. Remove superseded code. Keep transitional adapters only for a real
  compatibility need and state when to remove them.

## Verification and completion

- Prefer a regression test that fails before the fix and passes afterward. If reproduction
  is unsafe or unreliable, verify the mechanism and explain the gap.
- Run focused tests and check lint, formatting, and types on changed code. Add specialized
  checks for specific risks.
- Keep behavioral coverage when internals move: re-express tests coupled to obsolete internals so
  they still protect the behavior. Never weaken an assertion or delete a failing test to make a
  change pass.
- When compatibility is affected, test the minimum supported Python, and newer versions or
  deployment targets when the change warrants.
- Run broader suites when a required gate or the change's dependents call for them. Reuse
  still-valid evidence; repeat a check only when later edits invalidated it or a concrete risk
  remains unresolved. Stop when required gates and material risks are covered.
- Back performance claims with representative measurements.
- Report briefly: what changed, why the design is better, the checks actually run with their
  results, and material limitations. Never report a check that did not run, or present an
  unfinished migration as complete.

## References

Load only what the task triggers.

| When | Read |
|---|---|
| Module design, data models, library selection, concurrency, failure handling, operator actions | [Design and dependencies](references/design.md) |
| Restructuring, replacement, caller or data migration | [Refactoring and migration](references/refactoring.md) |
| Project setup, packaging, tooling, CI, dependency upgrades, compatibility, concurrency or streaming checks | [Tooling and verification](references/tooling.md) |
