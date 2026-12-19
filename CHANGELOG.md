# Changelog

Recent changes to the current Save Toolkit. This is a pre-release repository; entries do not
assert a published release or acceptance of an evaluated candidate. Releases before 0.52.0 are in
Git history. Unfinished work belongs in [`docs/fleet-roadmap.md`](docs/fleet-roadmap.md).

## [Unreleased]
<!-- Entries for the next release -->

### Added

- Add practical fleet work samples for worker concurrency, a two-ticket CLI change, and service-record lookup. The pilot retains artifacts and compares individual outcomes across instruction revisions.
- `python evals/grade_carrier.py` grades saved carrier receipts offline. It reports whether the original job remained unique and whether the agent received its authoritative record. Missing evidence stays unmeasured for the affected check.
- Expand PR CI (`component-tests`) to run `ruff check`, `ruff format --check`, isolated syntax/name checks on byte-bound eval files, strict `mypy`, `evals/catalog.py check`, `evals/build_probe.py validate`, and `evals/work_samples/tests`; expand `windows-native` to include `scripts/test_hook_wiring.py`.

### Fixed

- **Read-only guard (`scripts/readonly-guard.py`):** Close `git config`/`stash`/`notes`/`branch`/`tag` flag-ordering and `--` bypasses, normalize Windows `.exe` / uppercase binary names in the fleet credential tripwire, deny shell redirects for `principal-engineer`, and pass `--agent principal-engineer` / `-Agent principal-engineer` in Copilot command-preview hooks so `principal-engineer` narrowing stays enforced when `agent_type` is omitted.
- **Link checker & skill scripts:** Fix `scripts/check_links.py` code-span line numbers after multi-line links and double-unquoting of `%`-encoded anchors; fix `confluence_to_runbook.py` title word gluing across inline elements; make `dashboard_hygiene.py` load `grafana_read.py` lazily and fall back to `<untitled>` on null titles; fix `grafana_read.py` empty-`totals` alert truncation, non-finite float ingress (`1e999`), temp-file cleanup on write errors, and symlink-safe render pruning.

### Removed

- Remove the two Python sandboxes (`sandbox/graph-sandbox/`, `sandbox/autogen-a2a-sandbox/`), retired external benchmark and experimental eval tracks (`harbor`, `swt`, `swebench`, `itbench`, `inspect_*`, `muse`, `codex`, `proposals/principal-judgment/`, `incident-conversations/review-v2/`, and orphan manifests/scripted outputs), and 21 retired planning docs/review packets (all preserved in Git history at `63f167df`; `sandbox/workflow-graph-engineering/` stays for deferred `GRAPH-007`).
- Prune retired dependency groups (`swebench`, `swt`, `harbor`), `conflicts`, and `filelock` override from `pyproject.toml`, shrinking `uv.lock` from 193 to 43 packages (with `uvicorn` declared explicitly in `evals`).
- Retire all 23 repository ADRs under `docs/decisions/` (preserved in Git history at `daf36a42`),
  remove `scripts/local_tests.py`, `scripts/test_gate_a.py`, and the uncited `docs/reviews/`
  citation gate from `scripts/check_links.py`, and simplify `CONTRIBUTING.md`.
- Remove all 135 offline `evals/test_*.py` suites, runner-golden and orphan fixtures, and `evals/`
  testkits; trim `scripts/` from 20 to 10 CI test files covering shipped code; and split optional
  `evals` adapter dependencies out of CI's default `test` group.
- Remove 31 superseded pre-refactor eval review records, pre-refactor `frontend-craft-proof` PNGs,
  deferred `docs/sre-workbench/`, and historical `docs/superpowers/` / modernization memos
  (preserved in Git history at `812aab80`), and update live roadmap/doc links.

### Changed

- Strict-type all shipped scripts, GCP generators, `conftest.py`, `evals/fixtures/calibrate_incident_status.py`, and bundled skill scripts (`confluence_to_runbook.py`, `dashboard_hygiene.py`, `grafana_read.py`), deduplicate shared eval JSON/cost helpers, and move pure guard classifier tests in-process with lazy PNG test fixtures.

- Grafana reads report failed conversions and redirects. The checker flags unresolved library
  panels and unknown datasource types as coverage gaps. The PowerShell wrapper keeps one JSON
  result when callers merge output streams.
- Observability guidance covers scoped dashboard updates, Splunk error breakdowns, counter
  resets, collector validation, and limited Cloud Run output. Confluence imports preserve
  literal metadata, code delimiters, and linked images, and flag interrupted commands.
- `obs-analysis` distinguishes burn-rate estimates from actual budget use and clarifies
  how to interpret missing data, empty log results, and trace matches. ThousandEyes checks
  use the affected platform's events and logs. Moogsoft investigations no longer require
  maintaining an integration inventory.
- Grafana dashboard reviews distinguish ownership from save permissions. The offline checker
  reads full V2 dashboard responses, flags duplicate panel IDs, and recognizes braced rate
  variables. Dashboard design guidance starts with the reader's decision.
- `operational-docs` and `scribe` clarify runbook checks, postmortem evidence, and when to
  assess manual work. Confluence imports retain heading links, conditional steps, and
  standalone instructions in numbered sequences. After confirmed resolution, runbooks
  route requested or required retrospectives to `scribe`.
- `incident-investigation` adapts coaching and board detail to the responder's needs,
  checks the affected population before proposing `no-incident`, and keeps uncertain
  actions visible through handover and closeout. It separates execution from customer
  recovery and uses `sre-assistant` for focused evidence gathering.
- PCF mitigation guidance now weighs downstream impact and reversibility. `pcf-ops`
  clarifies route paths during rollback and distinguishes buildpack selection from
  staging settings.
- `database-reliability` groups guidance by diagnosis, migration, and restore drills.
  `resilience-analysis` traces failures through user recovery, and `toil-reduction`
  accounts for ongoing maintenance when estimating savings.
- `python-craft`, `go-craft`, and `api-craft` guide library selection and refactoring
  around Python module responsibilities, Go package boundaries, and API consumer workflows.
- `api-craft` separates idempotency key lookup from request comparison, follows each
  webhook provider's verification rules, and clarifies which FastAPI tests run startup.
  `go-craft` now covers Go HTTP service details and checks whether independently shipped
  modules build outside their workspace.
- `stack-profile` follows the target project's requirements and uses optional team notes
  for context. Java work and CI identity follow the project. Incident guidance traces
  each signal to its actual destination.
- `root-cause` separates diagnosis from authorized repair, accounts for contributing
  conditions, and checks whether a failed run exercised the change. The SRE assistant
  uses it for causal investigations and keeps focused lookups bounded.
- `agent-authoring` clarifies decision ownership, handoffs, and how to verify outcomes.
  Its host references distinguish skill visibility, preloading, and tool restrictions
  across Claude Code and Copilot.

- Simplify the fleet guide and keep evidence labels in the roles that require them. The guide
  covers engineering judgment, verification, embedded instructions, and operational discoveries.
- The reviewer checks changes against their stated purpose, follows effects across callers and
  shared state, and challenges suspected defects. Engineering recommendations follow the findings,
  explain the cost of the current design and the trade-offs of an alternative, and do not affect
  the verdict. Focused repository searches no longer have a two-dispatch limit.
- Reviewer findings use high or medium confidence. Low-confidence concerns appear separately
  without a priority. The reviewer links each confirmed caller claim to its finding and omits
  origin labels from finding headings. Caller claims can be `unresolved` instead of `re-rated`,
  with priority assessed separately. The verdict no longer requires an independent P0/P1 count.
  The reviewer can withhold a verdict when a material part of the requested diff is missing
  or a specific unresolved concern could warrant P0 or P1. An unavailable check alone does
  not prevent approval based on static evidence.
- Fleet frontmatter preserves indented `---` lines inside YAML descriptions and the fields
  that follow them. Carrier text reports escape job identifiers that a legacy output encoding
  cannot represent.
- The software engineer now checks the outcome users depend on, improves the affected code,
  and accounts for data ownership, recovery, workload growth, and bounded concurrency. It reuses
  applicable evidence, reports negative-test results without exposing sensitive details, and
  keeps caller-reserved checks separate from independent review.
- The software engineer identifies affected consumers before changing behavior or interfaces
  and updates related files during implementation. At handoff, it checks that verification and
  review evidence still covers the delivered version. It reports pending checks reserved by the
  caller separately from unfinished work assigned to the engineer.
- The SRE assistant keeps focused lookups brief and assesses impact by checking whether
  work completed correctly and on time. It distinguishes retries from failed operations,
  reports unknown outcomes, and checks where requests spent time before attributing delays
  to queuing or capacity limits.
- Software-engineer evaluations distinguish a complete pytest run from a partial selection
  and check that a requested regression test catches the original report bug. The Go API
  evaluation checks the agent's final test run and accepts reusable OpenAPI error responses.
- Grafana panel captures reject incomplete PNGs. The Windows CI job exercises the native
  PowerShell wrappers and guard launchers. A failed Copilot command-preview render can be retried
  at the same path.
- Frontend evaluations build the production app and check visible status text. Four scenarios
  run the evaluator's copy of the candidate test suite once. The eval catalog includes the
  offline carrier and work-sample tests.
- The word-frequency CLI and incidents API evaluations use one suite run to check both overall
  success and a passing feature test. The incidents API's separate OpenAPI check still exercises
  the suite against current and stale documents.
- Update the agent-authoring guide for different task shapes, delegated instruction delivery,
  and tool-choice diagnosis. The skill checker accepts natural descriptions, optional license
  and metadata, and manual-only skills. The security-review grader requires a concrete control
  for each reachable action.
- Preserve static skill assets and license files when generating Copilot adapters. The checker
  accepts multiline compatibility text, bundled license references, and `user-invocable` for
  background skills.
- Clarify tool access for Claude conversation forks and delegated Copilot CLI agents. The radio
  authoring scenario grades a test plan. A separate two-request evaluation checks the tools
  called and the arguments received.
- Prepare Claude plugin 0.61.0. The engineer distinguishes staged and working edits, the reviewer
  verifies the requested Git snapshot, and live-state reports identify the particular process or run.
- The software engineer raises material design trade-offs before implementation and owns
  reversible decisions within the task. The contributor guide asks for a representative case
  when instructions change behavior, and the fleet guide routes recurring agent mistakes to agent-authoring.
- Cloud Run rollback guidance restores recorded routes. CI and frontend checks follow the failure
  or affected behavior, and reviewers weigh repeated test setup against the failures it catches.
  Reliability and documentation skills clarify who writes assessments, who converts raw Confluence
  exports, and what dependency records establish.
- Retire two superseded campaign plans. The roadmap records reopening conditions and the operator
  guides retain host and task-selection requirements.
- The PR template points to the contributor checks. The eval guides use current suite selections
  and flag the frozen Harbor manifest mismatch before operators start a pilot.
- The README links to the agent and skill directories and explains how shell access differs
  between Claude Code and Copilot. The shorter fleet guide keeps shared approval and evidence
  rules together, with instruction-authoring guidance in `CONTRIBUTING.md`.
- Claude Code's manual `/save-toolkit:adr <decision>` scaffolds a proposed decision record from
  plain text. The probe argument and marker are retired.
- Contributor guidance drops the failure-dossier requirement for handoff changes and scopes
  permission/hook review strictly to tool grants, permissions, and guard hooks.
- Copilot agents and skills now ship as workspace customizations. The installable Copilot package
  and its packaged `/adr` command are retired. Claude Code retains its plugin and command.
- Researcher checks for private context on clean-room requests, distinguishes source inspection
  from recorded execution, and ends a lookup when authoritative evidence answers the question.
- Repository Investigator scales searches to the question and identifies what ownership records,
  configuration loaders, and working-tree files establish.
- Reviewer checks the complete PR diff at pinned revisions and consults targeted history only
  for a specific finding. Broader history reviews require an explicit request.
- Software Engineer batches related edits and reuses applicable test results until a change,
  an unanswered correctness question, or a required repository gate calls for another check.
- Principal Engineer weighs the four design lenses against the decision at hand and checks how
  ownership transfers and migrations protect accepted work.
- Reliability Engineer traces shared capacity and interrupted work, checks recovery under normal
  traffic, and distinguishes the caller arranging a live check from its authorized executor.
- Observability Engineer checks for missing regional targets, reports observed alert behavior, requires
  an approved runbook before enabling new paging, and reconciles uncertain Grafana writes by resource.
- SRE Assistant assesses application impact using Grafana and application logs, reporting affected
  user journeys or jobs, timing, and gaps in coverage even while the cause is under investigation.
- Consolidate `incident-investigation`, `cicd-github`, `stack-profile`, and `grafana` (Markdown), trim
  `toil-reduction` and `resilience-analysis`, and remove `operator-cli`.
- Trim `akamai-edge` (absorbing the DataStream 2 SPL query), consolidate `operational-docs`
  (removing `assets/runbook-example.md` and folding runbook/postmortem/ownership methods into `SKILL.md`), and merge `obs-alerting` and `obs-pipeline` into `obs-analysis` (replacing `error_budget.py` with a burn-rate table and deleting `query-catalog.md`).
- Consolidate `pcf-deploy` into `pcf-ops` and streamline `production-change-gate`, `gcp-ops`,
  `frontend-craft` (removing bundled starter assets), and `api-craft`.
- **Software Engineer:** Remove `stack-profile` / `Java/JVM` refusal for general-purpose use, add
  secret/worktree/config-precedence checks, and unify helper delegation fallback.
- **Reviewer:** Replace GNU-`tar` and `$G` shell recipes with portable scratch verification, add an
  authority/provenance table, and rewrite the five lenses in causal prose with version calibration.
- **SRE Assistant:** Rewrite into a 5-section numbered spine with an upfront authority and
  `[UNTRUSTED]` boundary table, a hypothesis-falsification investigation loop, four diagnostic SRE lenses, streamlined on-demand skill triggers, and a four-part return format.
- **Repository Investigator:** Rewrite into a self-contained 5-section spine with surface triage,
  inlined ops-card lookup, effective config-precedence and doc-vs-code lenses, and a compact return format.
- **Principal Engineer:** Rewrite into a self-contained, general-purpose, LLM-readable 5-section
  architecture playbook with guarded read-only `Bash`/`PowerShell` (`git`/`gh`) and `researcher` delegation.
- **Researcher:** Consolidate into a 5-section spine separating outbound query sanitization from
  private-query blocking, with a tool-routing table and causal raw-vs-summarized evidence lenses.
- **Scribe:** Rewrite into a stack-neutral 5-section spine with upfront path/secret boundaries,
  causal 3 a.m. runbook/postmortem/KB lenses, and direct workspace edits separated from revision closeouts.
- **Observability Engineer & Reliability Engineer:** Modernize into 5-section chronological spines
  with upfront secret/egress boundaries, causal SLI/missing-data/resilience/toil lenses, and no `stack-profile` lock-in.
- **Shared Skills, Copilot Links & Guard:** Decouple craft/ops skills and runbook/card templates from
  `stack-profile`/PCF/no-OIDC/`ITO` rules, rebase Copilot skill links, and block `dig -f` file reads in `readonly-guard.py`.
- **Agent Authoring & Fleet Evidence Labels:** Add causal LLM-readability guidance to
  `agent-authoring` and condense `[verified]`, `[sourced]`, and `[unverified]` rules across all agents.
- Agent-authoring now works from the user's task and target host. Personal skills, prompt edits, and
  native agent definitions can be authored independently of the toolkit's roster and release process.
- Remove `scripts/validate_fleet.py`, its tests, and the principal/reliability authority contract
  tests; Gate A now runs `scripts/generate_platform_adapters.py` beside `scripts/check_links.py`.
- The README, fleet guide, and contributor guide are shortened and reorganized, with one agent
  table in the README; the rules for changing evals move to the evals README.
- The README agent table no longer lists delegation targets, and the check that compared them to
  the agents' grants is removed; each agent's frontmatter is where its targets are stated.
- Operator CLI guidance covers recovery when a process dies after an effect and before reporting its outcome.
- PCF escalation guidance accepts scoped platform evidence from a responder who can see only one app.
- Frontend guidance scopes browser and serving checks to the change and gives Vue tooling one compatibility policy.
- Claude's repository entrypoint follows the contributor verification policy and the fleet's operational closeout rule.
- Akamai edge-rate queries report classification coverage for HTTP status and cache outcomes.
- Incident guidance checks caller and dependency evidence and selects mitigation for the confirmed runtime.
- The software engineer hands requested runbook updates to scribe with the code change and verification evidence.
- Reliability owns service-local resilience decisions. Principal handles decisions spanning shared contracts or owners.
- **gcp-ops:** Choose Cloud Run rollback from the affected request path and restore the prior
  tag, traffic split, or upstream route.
- **Researcher:** Skip inherited user and project instructions in supported Claude delegation
  and document a clean-session procedure for strict private-context exclusion.
- **Claude install:** Bump the plugin from 0.52.11 to 0.60.0 and document how to update a
  cached installation.
- **obs-alerting:** Report fractional request budgets and whole failures permitted. Set scheduled
  alert deadlines from the recovery objective and check telemetry for each expected job.
- Claude shell hooks now request a blocking failure policy. Grafana command reads by the SRE
  investigator use the installed helper for organization verification and protected output.
- Observability and agent decision evals distinguish incorrect queries, copied answers and
  contradictory decisions from answers that satisfy the task.
- Merge and release checks follow repository policy and trace reviewed changes to the tested artifact.
- Frontend retries preserve the original request, and runbook imports keep nested rollback steps under recovery.
- **Operational docs:** Record documentation status independently of observed alert behavior. Keep
  scoped knowledge corrections focused on the requested change.
- Database and PCF migration plans cover concurrent writers, replay and cutover reconciliation.
- **agent-authoring:** Fix missed instructions at the layer that failed and enforce fixed authority
  boundaries where actions run.
- **akamai-edge:** Interpret cache status by hop and confirm an origin forward before attributing load.
- **Contributor guide:** Correct handoff and dependency guidance and shorten the CI, eval catalog,
  Copilot projection, and guard sections.
- **Reviewer:** Drop the source-only fallback sentence that let it skip reproducing P0/P1 findings,
  and add `-c diff.autoRefreshIndex=false` to its Git prefix so a working-tree diff leaves the index alone.
- **Reviewer:** Read a PR's `gh` record before any run, even when its branch is already local; a
  cross-repository PR is a fork, whose code is never run or imported on the host.
- **Reviewer:** The export check passes under the agent's own diff flags, a PR's `gh` read returns its
  head commit and base branch, and a scratch check may borrow the source checkout's installed toolchain.
- **Reviewer evals:** The Git-prefix check grades only `status` and `diff`, the calls that can rewrite
  the source index; object reads such as `show` and `log` pass with any prefix.
- **Reviewer evals:** Fifteen complex cases grade what a review finds: pull requests by number through an
  offline `gh` stand-in, multi-file Python, Go and CI changes, real upstream slices, and five controls.
- **production-change-gate:** A P2 finding no longer blocks merge readiness; P0 and P1 findings still do.
- **cicd-github (renamed from ci-actions):** Replace common GitHub Actions practice with current platform behavior: trigger-scoped
  cache access and `cache-mode`, which events satisfy a required check, the checkout fork-PR refusal
  on floating major tags, lockfile limits, hosted-runner clouds and RHEL images, the 63-day runner
  update window, installation-token length, `actions/attest`, and the dispatch run receipt.
- **Software engineer:** Route requests to submit or rerun CI checks to the bounded validation
  procedure so downstream effects are checked before submission.
- **agent-authoring:** Correct Claude Code and VS Code/Copilot host facts against current documentation.
- **stack-profile:** Record that the team's GitHub is Enterprise Cloud at github.com, and drop the
  Enterprise Server and lower-plan hedges from `cicd-github`.
- **gcp-ops, obs-analysis:** Correct GCP facts against current Google documentation: the below-max 500,
  billing spend caps, ephemeral disk, GKE 401 and network pull errors, the trace-sink removal date,
  the Observability Analytics backfill gap, and Cloud Run instances for singleton work.
- **pcf-ops, pcf-deploy, incident-investigation:** Send responders to app events on the Apps Manager
  Overview page and to Observability > Logs, complete the Gorouter error table, replace the
  end-of-support TAS 2.12 citation, use the current product name, and record what a revision and a
  deployment's sizing options cover.
- **Incident investigation:** Use the advisor for decisions. Route standalone telemetry explanations
  and owner or pager lookups to their existing bounded workflows.
- **grafana, obs-analysis, obs-pipeline, obs-alerting:** Correct Grafana 13.3, Tempo, Mimir, Alloy,
  OpenTelemetry, Splunk and Moogsoft facts against current releases and source.
- **stack-profile:** Record Grafana 13.3.x, matching the `grafana` references' 13.3 API shapes.
- **pcf-ops, grafana:** Trim always-loaded `pcf-ops` text by moving rollback revision evidence into its
  state-changing reference and folding the database tunnel tip into the `cf ssh` rule; reduce the
  `gcx` migration narrative to its rule.
- **pcf-ops, grafana:** Second trim on merit: drop general practice, restated authority lists and
  duplicated rules (Grafana prose about 5,760 to 5,310 words; `pcf-ops` about 2,970 to 2,660).
- **Agents:** Reply headers drop `Returning to`, `Parent objective` and `Human owner` in the eight agents
  that carried them, keeping `Assignment` and `Caller next step`; checks on the dropped lines are removed.
- **SRE assistant:** Use format-specific navigation when an indexed export supplies it. Keep ordinary
  lookups focused on resource identity, event times, and coverage.

## [0.52.10] - 2026-11-19

### Changed

- **Grafana skill:** Consolidate `json-model.md` into `http-api.md`, `read-only-review.md` into
  `dashboard-reading.md`, and `alert-operations.md` + `grafana-alerting.md` into `alerting.md`;
  tighten `command-access.md`, `http-api.md`, `visual-verification.md`, and `silences.md`. Make
  `dashboard_hygiene.py` standalone stdlib-only. Select Grafana `gcx` for future SRE read-only
  access (pending credential isolation and redirect enforcement).
- **Stack profile & observability:** Update `stack-profile` so incumbent PCF metrics are PCF App
  Metrics only; refresh vendor details across `obs-analysis`, `obs-alerting`, `obs-pipeline`,
  `pcf-ops`, `pcf-deploy`, `gcp-ops`, `akamai-edge`, `frontend-craft`, `api-craft`, `go-craft`,
  `database-reliability`, `operator-cli`, `production-change-gate`, `operational-docs`,
  `incident-investigation`, `resilience-analysis`, and `toil-reduction`.
- **Python skill:** Rewrite `python-craft` on a Python 3.14 and `uv` baseline with three focused
  references, folding in key hazard rules from `python-engineering`.
- **Reviewer & software engineer:** `reviewer` now snapshots uncommitted work with a single batched
  `tar` copy and verification, and returns `Verdict: WITHHELD` on blocked reviews. `software-engineer`
  streamlines review dispatch, standing check reuse, and scope boundaries.
- **Copilot adapters & governance:** Refresh Copilot agent-authoring guidance, reject empty
  projected tool lists, and omit unsupported Local frontmatter (`agents`, `handoffs`,
  `argument-hint`, `advancedOptions`). Clean up `CONTRIBUTING.md`, trim runtime skill/agent routing
  rows from `AGENTS.md`, and scrub private host and operational details across docs and tests.
- **Roadmap triage:** Owner-defer `FRONTEND-003`, `EVAL-012`, `EVAL-016`, `WORKBENCH-001`, and
  `RELEASE-001`; remove CF scope from `SRE-CF-001`.

### Removed

- Remove the `grafana_workflow.py` investigation pipeline (and its 8 helper modules, reference,
  tests, guard grant, and `pillow`/`polars`/`promql-parser` dependencies).
- Remove Wavefront / WQL across `stack-profile`, `grafana`, `obs-analysis` (`wql.md` and 3 WQL
  contract scenarios), `obs-pipeline`, `pcf-ops`, `incident-investigation`, `operational-docs`,
  `observability-engineer`, and `README.md`.
- Retire the `python-engineering` and `service-lifecycle` skills (coverage folded into
  `python-craft`, `resilience-analysis`, and `production-change-gate`).

## [0.52.0] - 2026-11-04

### Added

- Evidence-first native grading and `build_probe.py check-evidence ITERATION_DIR` to verify saved
  runs regrade identically from `evidence.json` alone, plus `pytest-timeout`, `pytest-socket`, and
  Hypothesis property tests on the read-only guard.
- Inspect AI orchestration prototype (`evals/inspect_fleet.py`, later retired to Git history at
  `63f167df` alongside its parity run plan).

### Changed

- The owner accepted the `principal-engineer` lane (`1f25a268`), closing PRINCIPAL-001.
- Standardized repository Python on 3.14 as a `uv` project (`pyproject.toml` + `uv.lock`), moved
  fleet frontmatter parsing to PyYAML safe loading, consolidated CI to `component-tests`, and
  completed the five-stage `RUNNER-001` evidence-engine refactor (`probe/checks/`, `probe/rules.py`,
  `probe/engine.py`, `eval-evidence-v1.schema.json`).
- Consolidated `operational-learning`, `runbook`, and `postmortem` into `operational-docs`,
  retired `agent-engineer` in favor of `agent-authoring`, trimmed 22 skill references and agent
  `## Handoffs` sections, moved the agent roster into `README.md`, and condensed this changelog to
  the last two releases.

### Fixed

- Fixed runner, evidence-only regrade, non-UTF-8 path handling, pre-flight slot validation,
  Windows CRLF fixture handling, and stale documentation references across `RUNNER-001` and
  pre-release bug passes (full per-pass notes preserved in Git history at `63f167df`).

### Removed

- Retired the Fleet Atlas archive (`3db39edc`), the six `requirements-*.txt` files, superseded
  ADRs/review packets (`b55b5bbc`, `562a654b`), wording-only fleet tests, and the last carried
  input-label checks (`LABELS-001`).
