# Changelog

Save Toolkit is in pre-release. An entry alone does not confirm publication or candidate
acceptance. See the [roadmap](docs/fleet-roadmap.md) for unfinished work.

## [Unreleased]
<!-- Entries for the next release -->

### Upgrade notes

- **Claude Code.** Use 2.1.295 or later so a failed guard hook can block shell commands.
  Start a new session after [updating the plugin](README.md#claude-code) to **0.62.0**.
  Use `/save-toolkit:adr <decision>` to draft a proposed decision record.
- **GitHub Copilot.** Disable the retired plugin and open this checkout in VS Code to load
  workspace agents and skills. The packaged Copilot `/adr` command was removed.
- **Skill names.** Use `cicd-github` for `ci-actions`, `pcf-ops` for `pcf-deploy`, and
  `obs-analysis` for `obs-alerting` and `obs-pipeline`. The `operator-cli` skill, frontend
  starter files and `error_budget.py` were removed. See `obs-analysis` for burn rates.
- **Project settings.** `stack-profile` follows the project's language and identity choices,
  including Java and GitHub OIDC. [Team notes](skills/stack-profile/references/team-context.md)
  are optional.

### Code and design

- `software-engineer` checks affected consumers and weighs data ownership, recovery and
  workload growth when refactoring. It reuses results that still cover the delivered code
  and lists checks reserved by the caller separately.
- `reviewer` checks the requested Git snapshot and traces defects across callers and shared
  state. It reviews forks statically. For trusted changes, it selects exact filenames,
  avoids automatic checkout downloads and checks that tests use the isolated copy's code
  and fixtures. Design recommendations follow the findings and do not affect the verdict.
- Review findings use high or medium confidence. Low-confidence concerns have no priority.
  Caller claims can be `unresolved`. Finding headings omit origin labels, and verdicts no
  longer require a separate P0/P1 count.
- Static review can support approval even when a check cannot run. The reviewer can withhold
  a verdict if a material part of the diff is missing or evidence points to an unresolved
  concern that would warrant P0 or P1 if confirmed.
- `reliability-engineer` assesses recovery within a service. `principal-engineer` handles
  decisions that span owners or shared contracts and checks how migrations protect accepted work.
- `repository-investigator` traces configuration and ownership to their sources. `researcher`
  checks for private context and distinguishes reading source code from observing execution.
- `python-craft`, `go-craft` and `api-craft` guide library choices and refactoring around
  module boundaries and consumer workflows. They cover standalone Go module builds,
  idempotency keys, webhook verification and startup behavior in FastAPI tests.
- `frontend-craft` covers stack selection, stale responses after identity changes, safe
  retries, accessibility and production serving.
- `cicd-github` explains skipped checks, cache permissions and runner isolation. It recommends
  promoting the tested artifact and recording the rollback revision before `cf push`.

### Incident response and production changes

- `incident-investigation` adapts coaching to the responder, checks who was affected before
  ruling out an incident and tracks uncertain actions through handover. `sre-assistant`
  distinguishes retries, late work and unknown outcomes when assessing impact.
- `root-cause` separates diagnosis from authorized repair and checks whether a failed run
  exercised the fix, including for intermittent failures.
- `production-change-gate` treats a required review marked `WITHHELD` as outstanding.
  P0/P1 findings must be fixed or refuted. P2/P3 findings alone do not block a merge.
  Record human approval and execution separately. Reconcile unknown outcomes before retrying.
- `gcp-ops` traces Cloud Run failures to the serving revision, distinguishes capacity
  rejections from application rate limits and checks recovery against fresh traffic.
  Rollback follows the affected tag, traffic split or upstream route.
- `pcf-ops` checks worker progress separately from process health. Rollout guidance covers
  isolation, quota overlap and recovery based on which version serves traffic.
- `akamai-edge` traces errors and cache outcomes by hop, counts requests with missing hostnames
  and leaves activation and purges to the release owner or approved automation.
- `database-reliability` covers PostgreSQL and SQL Server lock waits, concurrent writes during
  migrations, cutover reconciliation and restore drills. `resilience-analysis` accounts for
  downstream work that continues after caller timeouts. `toil-reduction` includes maintenance
  costs and controls for stopping automation.

### Observability and documentation

- `obs-analysis` distinguishes burn-rate estimates from budget consumed and explains gaps
  in logs, metrics and traces. Examples account for counter resets and missing error labels.
- The `grafana` helper reports redirects and conversion errors and rejects incomplete images.
  The PowerShell wrapper returns one JSON result even when output streams are merged.
  The dashboard checker reads full V2 responses, flags duplicate panel IDs and reports
  unresolved library panels and unknown datasource types as gaps in coverage.
- `observability-engineer` checks regional coverage and requires an approved runbook before
  enabling new paging. [Grafana writes](agents/observability-engineer.md#change-authority)
  require an explicit human request. After a timeout, the agent checks the outcome before retrying.
- `scribe` and `operational-docs` clarify runbook verification, postmortem evidence and
  knowledge updates. Confluence imports preserve nested steps, heading links, linked images,
  literal metadata and code delimiters, and flag interrupted commands.

### Contributor tools

- PR CI runs Ruff, strict Mypy, eval catalog and scenario validation, work-sample tests, and
  Windows hook-wiring tests. Shipped scripts and skill helpers have strict type annotations;
  shared eval helpers are deduplicated and guard classifier tests run in-process.
- The read-only guard closes Git flag-order and `--` write bypasses, normalizes Windows binary
  names, denies principal-engineer redirects, and scopes Copilot command previews to that agent.
  Link checking, Confluence title spacing, Grafana dashboard loading and Grafana input and file
  handling also have fixes.
- Removed two Python sandboxes, retired eval tracks and planning documents (preserved at
  `63f167df`). Removed their dependency groups and the `filelock` override; `uvicorn` is
  declared in the optional `evals` group.
- `agent-authoring` covers standalone agents, skills and workflows. It distinguishes host
  permissions from written instructions and traces recurring mistakes to the layer at fault.
  The [contributor guide](CONTRIBUTING.md) asks for a realistic example when behavior changes.
- Copilot generation preserves bundled assets and licenses. Frontmatter parsing retains
  indented `---` lines in descriptions. The read-only guard blocks `dig -f` file reads.
- Gate A checks links and generated adapters. Windows CI exercises native PowerShell wrappers
  and guard launchers. Optional evaluation adapters use `uv sync --locked --group evals`.
- [Work samples](evals/work_samples/README.md) cover concurrency, a two-stage CLI change and
  service ownership. The [offline carrier grader](evals/examples/carrier/README.md) checks
  whether a recovered job stayed unique and the agent received its authoritative record.
- Evaluation updates check which tests actually ran, exercise production frontend builds
  and compare reviewer findings across multi-file changes and clean controls.
- Removed `scripts/validate_fleet.py`, `scripts/local_tests.py`, the offline evaluation test
  suites and obsolete fixtures. Git retains the retired repository ADRs at `daf36a42` and
  superseded review records and plans at `812aab80`.

## [0.52.10] - 2026-11-19

### Changed

- Consolidated Grafana references for dashboard reads, API calls and alerting.
  `dashboard_hygiene.py` runs with the Python standard library alone.
- Updated the stack profile and observability guidance to use PCF App Metrics for PCF.
  Reworked `python-craft` around Python 3.14 and `uv`.
- `reviewer` added verified snapshots of uncommitted changes and `WITHHELD` for blocked
  reviews. `software-engineer` clarified when earlier checks still apply.
- Copilot adapters reject empty tool lists and omit unsupported local frontmatter.
- Deferred FRONTEND-003, EVAL-012, EVAL-016, WORKBENCH-001 and RELEASE-001.
  Removed Cloud Foundry work from SRE-CF-001.

### Removed

- Retired the `grafana_workflow.py` pipeline, its helpers and dependencies. Removed
  Wavefront and WQL guidance.
- Folded `python-engineering` into `python-craft` and `service-lifecycle` into
  `resilience-analysis` and `production-change-gate`.

## [0.52.0] - 2026-11-04

### Changed

- Raised the Python minimum to 3.14 for repository tools, guard hooks and skill scripts.
  Replaced six requirements files with `pyproject.toml` and `uv.lock`. Use `uv sync --locked`.
- Fleet frontmatter uses safe YAML loading with duplicate-key checks and line numbers.
  Agents kept their tool grants and role boundaries as repeated handoff text was removed.
- `agent-authoring` replaced the `agent-engineer` agent. `operational-docs` combined
  `operational-learning`, `runbook` and `postmortem`.
- Grafana dashboard checks return 0 for advisory-only results, 1 for findings requiring
  review and 2 for input they cannot check.
- CI focused on Gate A, shipped scripts and plugin validation. Evaluation tests moved to
  campaign preparation. Dependabot took over dependency alerts.

### Evaluation and verification

- RUNNER-001 unified live grading and regrading around `evidence.json`. Older runs can still
  use saved files. The shadow gate was waived, so the transition relied on saved fixtures.
- `build_probe.py check-evidence ITERATION_DIR` replays saved evidence offline, checks it
  against available traces and reports changed verdicts. Inspect AI added a native scenario
  runner. The [parity plan](https://github.com/latent-sre/save-toolkit/blob/63f167df/docs/fleet-evaluation/run-plan-inspect-native-parity.md) kept the
  native CLI as the acceptance reference.
- Batch runs check every planned slot before starting and replace summaries atomically.
  Regrades preserve earlier assessments, report unreadable runs and reject altered responses.
  Fixed Windows line endings, non-UTF-8 paths and incorrect cost reporting for failed launches.
- Sandbox checks read versions from the image requirements. Test fixtures handle elevated
  hosts and Windows tool availability. EVAL-012 recorded Windows and Docker verification gaps.
- PRINCIPAL-001 was accepted for candidate `1f25a268` only. Retired the carried-label checks
  under LABELS-001. Closed SKILLS-001, SKILLS-002, SKILLS-003, FLEET-AUDIT-20261023 and
  HANDOFF-002. Git retains the audit records at `b55b5bbc`.
- Removed stale EVAL-009 and GRAPH-005 references and retired INCIDENT-QUALITY-001 review
  packets. Git retains the retired Fleet Atlas at `3db39edc` and completed review packets
  at `562a654b`.

---

For the full notes on both dated versions, run `git show e8f85b30:CHANGELOG.md`.
Earlier versions are in Git history.
