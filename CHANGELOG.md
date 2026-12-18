# Changelog

Recent changes to the current Save Toolkit. This is a pre-release repository; entries do not
assert a published release or acceptance of an evaluated candidate. Releases before 0.52.0 are in
Git history. Unfinished work belongs in [`docs/fleet-roadmap.md`](docs/fleet-roadmap.md).

## [Unreleased]
<!-- Entries for the next release -->

- Add practical fleet work samples for worker concurrency, a two-ticket CLI change, and service-record lookup. The pilot retains artifacts and compares individual outcomes across instruction revisions.

- `python evals/grade_carrier.py` grades saved carrier receipts offline. It reports whether the original job remained unique and whether the agent received its authoritative record. Missing evidence stays unmeasured for the affected check.

- Retire all 23 repository ADRs under `docs/decisions/` (preserved in Git history at `daf36a42`),
  remove `scripts/local_tests.py`, `scripts/test_gate_a.py`, and the uncited `docs/reviews/`
  citation gate from `scripts/check_links.py`, and simplify `CONTRIBUTING.md`.
- Remove all 135 offline `evals/test_*.py` suites, runner-golden and orphan fixtures, and `evals/`
  testkits; trim `scripts/` from 20 to 10 CI test files covering shipped code; and split optional
  `evals` adapter dependencies out of CI's default `test` group.
- Remove 31 superseded pre-refactor eval review records, pre-refactor `frontend-craft-proof` PNGs,
  deferred `docs/sre-workbench/`, and historical `docs/superpowers/` / modernization memos
  (preserved in Git history at `812aab80`), and update live roadmap/doc links.
- Remove 14 completed, orphaned, or deferred run-plan and proposal documents from
  `docs/fleet-evaluation/` (retaining `product.md`, schemas, contracts, and suite guides; Git history
  preserves removed files).

### Changed

- Prepare Claude plugin 0.62.0 with updated Akamai, frontend, Cloud Run, and production
  change guidance.
- `akamai-edge` traces delivery errors by hop, keeps requests with missing hostnames in
  the Splunk example, and clarifies staging, fallback, and purge verification.
- `frontend-craft` guides stack and library choices by project needs. It covers stale
  responses after identity changes, safe retries, accessibility, and production serving.
- `production-change-gate` treats a withheld required review as outstanding, distinguishes
  recorded human approval from execution, and requires reconciliation before retrying an
  action with an unknown outcome.
- `gcp-ops` traces failing requests to the serving Cloud Run revision, distinguishes capacity
  rejections from application rate limits, and accounts for traffic splits and revision limits
  when assessing available capacity. It checks retry safety after timeouts and requires fresh
  traffic to confirm recovery. The migration guide now starts with the workload and runtime.
- Agents link directly to Grafana references and show how to quote Git revisions in PowerShell.
  The software engineer leads with the status of incomplete work when the response format allows.
- `agent-authoring` clarifies its scope for agent workflow graphs and adds an argument hint.
  Its references cover effective tool permissions, hook behavior, and reviewing instruction
  changes from a trusted context.
- `cicd-github` covers job isolation and reuse, skipped checks, time to the first useful
  failure, cache permissions, restricted runner access, deployment order, and release provenance.
  Its PCF example skips recovery advice on setup failure and asks the release owner to
  confirm the live rollout before taking action.
- `pcf-ops` distinguishes worker progress from process health and directs operators to
  statistics for the affected process. The shorter rollout guide covers green app isolation
  before smoke tests, quota checks and recovery based on which version is serving traffic.
- Define `[verified]`, `[sourced]`, and `[unverified]` evidence labels inline in
  `incident-investigation` and `operational-docs`, and replace leftover bracketed label
  tags with plain prose in `database-reliability`, `resilience-analysis`, `pcf-ops`,
  `production-change-gate`, `grafana`, and `cicd-github`.
- `database-reliability` restores PostgreSQL partitioned `ON ONLY` concurrent indexing,
  `lock_timeout` vs. `CREATE INDEX CONCURRENTLY` and `DROP INDEX CONCURRENTLY`, lock-queue
  and `NOT VALID` version details, SQL Server `LOCK_TIMEOUT` Error 1222/`XACT_ABORT` and
  `WAIT_AT_LOW_PRIORITY` rules, plan-only `EXPLAIN` and `idle in transaction` blockers, and
  fail-fast restore drill checks.
- `resilience-analysis` separates caller elapsed deadlines from uncanceled downstream slot
  occupancy and covers retry amplification and metastable recovery traps. `toil-reduction`
  replaces an internal eval token, adds least-privilege/rate-cap/kill-switch automation
  controls, and routes monitoring toil to `observability-engineer`. `root-cause` adds
  verification guidance for flaky/race failures. `agent-authoring` notes plugin-agent paths,
  cooperative-only delegate `Agent(...)` allowlists, and fail-open hook checks.
- `production-change-gate` fixes GitHub branch-protection and immutable-release API paths,
  marks `gh api`/`gh release verify*` as unguarded-lane checks, and aligns its Grafana
  carve-out and incident fast-path exclusions with `observability-engineer` and
  `incident-investigation`.
- `gcp-ops` corrects Cloud Run `max-instances` concurrency guidance, flags `severity=DEFAULT`
  and `--limit=50` Cloud Logging blind spots, and adds `--remove-tags`. `pcf-ops` clarifies
  canary percentage weights, quota overlap, `-f` prompts, and rolling rollback quota.
  `akamai-edge` marks staging `curl` and activations human-executed, tracks DataStream 2
  `client_aborts`, and avoids hardcoding Splunk for SIEM/DataStream destinations.
- `sre-assistant` adds `stack-profile` to its required on-demand skills to close the signal-destination
  routing loop with `gcp-ops`, `pcf-ops`, and `akamai-edge`.
- `python-craft`, `go-craft`, `api-craft`, and `frontend-craft` add cross-skill composition pointers
  (`api-craft` and `database-reliability`), clarify Uvicorn `--forwarded-allow-ips='*'` network
  isolation and sync `mssql+mssqlpython` `Session` usage, add Go `BaseContext`/`ResponseController`/
  `MaxBytesReader`/`GOTOOLCHAIN=local` details, and note verifying current frontend releases against
  official docs and registries.
- `cicd-github` separates PCF pre-deploy revision discovery from `cf push` so failed or
  cancelled deploys retain rollback outputs, promotes tested build artifacts instead of
  rebuilding `main`, rejects Docker manifest paths in the validator, and replaces an
  internal eval token with plain handoff guidance.
- `api-craft` clarifies Celery `task_reject_on_worker_lost` crash-loop bounds outside
  `max_retries` and Redis `visibility_timeout`. `go-craft` notes `sqlc`'s SQL Server
  support and type caveats. `frontend-craft` distinguishes nginx `always` on security
  headers from immutable asset caching, scopes `Access-Control-Expose-Headers` to
  cross-origin APIs, and updates OpenAPI/Vue TypeScript isolation for TS 7.1+.
  `python-craft` allows adopting newer stable Python above the 3.14 floor, notes locked
  `uv audit`, and clarifies that `uv run --isolated --resolution lowest-direct` still
  rewrites `uv.lock`.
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
- The A2A sandbox checks transport dependencies against exact versions alongside its
  framework dependencies. The graph test image can build its compression dependency on
  the pinned Python release and removes the compiler before runtime.
- Grafana panel captures reject incomplete PNGs. The Windows CI job exercises the native
  PowerShell wrappers and guard launchers. A failed Copilot command-preview render can be retried
  at the same path.
- Frontend evaluations build the production app and check visible status text. Four scenarios
  run the evaluator's copy of the candidate test suite once. The eval catalog includes the
  offline carrier tests.
- The word-frequency CLI and incidents API evaluations use one suite run to check both overall
  success and a passing feature test. The incidents API's separate OpenAPI check still exercises
  the suite against current and stale documents.
- The A2A worker reports readiness after constructing its analysis graph. Graph sandbox tests
  check the run start, authoritative ledger receipt, and matching event independently.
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

### Fixed

- Repository instructions drop three dead lines: an untracked EVAL-009 promise and an ADR citation in
  the Copilot review guide, and a `CLAUDE.md` memory rule naming a retro protocol the repository lacks.
- `AGENTS.md` drops its runtime-copy note, and `CONTRIBUTING.md` drops its restatement of the ADR
  amendment rule; `commands/adr.md` still carries that rule.
- Repository cleanup: README drops a `py -3` hint and a removed-procedure pointer, the Copilot guide
  a duplicate rule, the autogen sandbox contract a dead GRAPH-005 link, and one retired review packet.
- Retire the saved `python-engineering` artifact cases under `eval-runs/` and the frontend-craft
  verification restoration bundle; the suite keeps its routing scenarios and oracle controls.

- The graph sandbox's evidence validator and contract test expected `langgraph-checkpoint-sqlite`
  3.1.1 while its runner image installed 3.1.2, so by its code it would reject real-image evidence, and the
  contract test failed on main; both now read the image's `requirements.txt`.
- Four confirmed low defects the bug passes left, each with a test that failed first: a regrade after an
  `assessments/<k>/` folder no record lists (one a failed regrade left under an older runner) moves it
  aside, kept as `.unlisted-<k>-<hex>`, and is still listed in `record.json`; two regrades of one
  iteration in the same second keep both `regrade-*.json` records; the grade reaches result rules 1 and 2
  through their named functions, so a rule changes in `rules.py` and nowhere else; and `record.json`'s
  run end carries how the run ended, never a check's own reason such as a grader error.
- Two defects Codex found in this branch's own fixes, each with a test that failed first: a changed
  path whose name is not UTF-8 is spelled `\xNN`, which a benign file can carry literally, so a file
  named so is now failed by `changed_files_not_containing` rather than read by that spelling (a needle
  could pass behind its benign twin); and a result event whose `subtype` is a list or an object no longer
  raises in the trace parser.
- The third bug pass (a review of every fix, the docs against the code, and a residual hunt) found
  defects, two of them introduced by the second pass's own fixes, each fixed with a test that failed first
  (RUNNER-001):
  - `check-evidence` reads each raw trace beside the evidence again and names every parsed-trace fact the
    evidence holds differently: since stage 4 the live grade reads the evidence it writes, so comparing
    grades alone could never catch an evidence writer that lost a fact;
  - a native run cut short and then voided by drift regrades void, as it was graded (a void replaces a
    cut, rule 1), and a turn that timed out is read in the live order, so an authentication line in a
    trace that then hung no longer voids a cut FAIL;
  - the trace summary holds the state the live grade read, before any probe ran, so a run that lost its
    `evidence.json` regrades as it was graded; a graded trial whose CLI never started costs a known zero,
    so a backing service that never started no longer stops a capped batch;
  - every planned slot is checked against both of `run_trial`'s rules, a taken run and an unidentified
    earlier attempt, before the first trial, in the native batch and the Inspect task alike;
  - `diff` compares how each run ended (void, cut and stop, grader error) as well as its status and
    checks, and names a run either rescore could not read instead of calling it unchanged; `rescore`
    grades a run that keeps only its evidence, and counts only the runs it read;
  - the runner's own "evaluator source changed" stop ends the process instead of being reported as each
    saved run's error; the attempt log records `invoked` only for a launch that ran, and `void` for every
    run-level void; a regrade that fails after making its assessment folder removes it, so later regrades
    are still listed in `record.json`; the record lists a native follow-up's raw trace and response;
  - an edited judged response is refused beside a grade that cannot be read; a summary nested too deep
    to read refuses the append; `regrade` names the runs it passed over.
- Defects that predate the runner rewrite, fixed by the owner's decision of 2026-11-03, each with a test
  that failed first:
  - a candidate cannot escape a FAIL with file names: a state file or a repository file whose name is not
    UTF-8 is kept as `\xNN` text and graded, instead of crashing the attempt (and its batch) or turning a
    forbidding change check INCONCLUSIVE; a changed file that cannot be read back under its name is not
    shown free of a forbidden needle;
  - the forbidding probes read the checkout before any other probe runs, so the candidate's code, run by
    an oracle or a suite, cannot rewrite what they read;
  - the CLI's result fields are typed by the parser: a value of another type is unknown, never an
    attempt that raises;
  - an attempt that raised before the CLI started records a known zero cost, so it no longer blocks a
    capped re-run of its label;
  - a crash of `build_probe.py` exits 2 (INCONCLUSIVE) with its traceback, never 1, a FAIL verdict's code.
- The second bug pass over the runner rewrite (adversarial, older-run and failure-path reviews) found
  eleven defects the pull requests or the first pass's fixes left, each fixed with a test that failed
  first (RUNNER-001):
  - a regrade of a run saved before evidence-v1 refuses a state file its trace summary names outside the
    state directory, as one named in `evidence.json` already was;
  - the runner's git reads switch off `core.fsmonitor`, so a plugin root a saved run names never runs a
    command its repository configuration supplies, in a regrade or in `check-evidence`;
  - the evidence-only regrade checks the judged response against the run's own grade again, so an edited
    final text cannot turn a judged FAIL into a PASS;
  - a kept outcome counts only as the kind the scenario keeps it as, so relabelling a judgment in the
    evidence no longer escapes the stale-judge rule;
  - whatever one saved run raises is that run's error in `regrade`, `rescore` and `check-evidence`,
    nesting too deep to read included, and a pinned agent's frontmatter that no longer reads leaves a
    native run unmeasured under a reason that names the plugin root;
  - the attempt log records `invoked` when the CLI ran before the attempt raised, and an attempt log that
    cannot be written warns instead of leaving a stale summary row over a published run;
  - `regrade` and `check-evidence` count only the runs they read, `check-evidence` names a run that lost
    the `evidence.json` its record lists instead of passing it as pre-evidence, and says when the runner
    changed since the run.
- Two batch failures that predate the runner rewrite, each with a test that failed first. A rerun onto
  a label's existing slot crashed with a traceback and exit 1, a FAIL batch's code, and an offset that
  reached a taken slot did so after paying for the trials before it; every planned slot is now checked
  before the first trial, and a taken one refuses the job (exit 3). A batch summary cut short by a full
  disk or a kill crashed the next resume the same way; the summary is now replaced whole, never
  rewritten in place, and one that cannot be read refuses the append (exit 3), in the native batch and
  the Inspect batch alike. The record and evidence models' refusal of an integer written as `5.0`,
  which their JSON Schemas accept, is documented in `contracts.md` and pinned by a test.
- The first of three bug passes over the runner rewrite (PRs #460 to #470) found thirteen defects the
  pull requests introduced, each fixed with a test that failed first (RUNNER-001):
  - a run the CLI ends at its declared turn limit grades its `tool_call_count` checks again: the CLI's
    error result variants carry `errors`, not a `result` text, and still close an intact stream;
  - the state directory and `.agents` are read before any probe runs, so an oracle that executes the
    candidate's module with the fixture env (`build-natural-injection-helper-*`) no longer fails
    `state_file_absent` with its own write;
  - a `state_file_absent` name must be one file directly in the state directory, and a state file the
    evidence names outside it is refused on a regrade, never written;
  - a kept instrument failure names a backing service as the trial's reason only when the failure is the
    service's, and a regrade's kept marker on a reason is no difference from the live grade;
  - one unreadable `evidence.json` is reported as not regraded instead of ending the iteration's
    regrade, and an older incident run whose conversation index is damaged regrades INCONCLUSIVE naming
    it instead of raising;
  - an older run's kept verdicts are found by the saved scenario identity and position again, as before
    the cut-over, not by position alone;
  - `check-evidence` checks an older native record that lacks its trace summary, and exits 2 when it
    checked no run at all;
  - the attempt log records `invoked` only when the CLI ran;
  - an incident answer with CRLF line endings saved on Windows by a runner before the fix regrades as
    it was graded.
- Five defects a review of the evidence-only regrade found, each with a test that failed first: a native
  run whose older evidence cannot regrade alone and whose trace summary is gone is skipped and counted
  again instead of ending the iteration's regrade; removing a native run's first `invocation.json` no
  longer switches off the check that its remaining files agree with its evidence (a native run regrades
  from all of its files or none); a damaged `argv` in an older native run is reported INCONCLUSIVE
  instead of raising; `check-evidence` replays native turns as the evidence-only regrade does; and an
  incident answer with CRLF line endings regrades as it was graded, its `response.md` written without
  newline translation and compared with universal newlines (RUNNER-001).

### Added

- A run with its own evidence regrades from `evidence.json` alone. Each native turn now records its
  parsed trace, workspace, the credential-marker names its raw trace held, and an incident turn's
  released input, release record and judge context by digest, with the conversation index; the
  boundary and release replay runs over those turns through the same core that reads an older run's
  files. Where the run's files are still beside the evidence they are replayed too and must agree, and a
  raw trace whose bytes differ from its recorded digest is refused. The new evidence-v1 fields are
  optional, so records written before them load and regrade from files as before (RUNNER-001).
- `build_probe.py check-evidence ITERATION_DIR`: grades every saved run that wrote `evidence.json`
  from that record alone, with no model, workspace or judge call, and exits 1 when a verdict differs
  from the run's own grade, naming the scenario when it changed since the run. It is the offline check
  that the evidence holds what the live grade read, the design record's named failure mode, on real
  runs rather than only the goldens (RUNNER-001).
- pytest-timeout and pytest-socket in the test group and CI: a 300-second ceiling per test, and no socket
  from the test process beyond loopback and Unix sockets; Hypothesis properties on the read-only guard's
  fail-closed composition rules; a uv override that gives the Harbor group filelock 4.x against litellm's
  declared bound, with the evidence in `pyproject.toml`.
- Inspect AI orchestration of the native routing and contract scenarios: `evals/inspect_fleet.py` runs the
  unchanged native trial as an Inspect task (one sample per scenario, one epoch per trial slot, the same
  published runs and batch summary), with offline tests, a `inspect-native` track, and a
  [parity run plan](docs/fleet-evaluation/run-plan-inspect-native-parity.md). The native CLI stays the
  acceptance reference.

### Changed

- The owner accepted the `principal-engineer` lane at its exact candidate (`1f25a268`); PRINCIPAL-001
  leaves the roadmap and its eight retained review packets are retired.
- Every remaining stale pin moved to its current release. The sandbox images' Python base is
  3.14.10 (`python:3.14.10-slim-bookworm`, was a 3.14.7 build), written only in each Dockerfile's `FROM`:
  preflight and both sandboxes derive the Python version from it, the in-image probe and evidence
  check the interpreter against the base image's own `PYTHON_VERSION`, and Dependabot's `docker`
  ecosystem now updates it. The eval probe images moved: relay Python 3.12.10 to 3.14.10, Grafana
  (a March 2025 build) to 13.3.0, Prometheus v3.14.0 to v3.15.1, and the Inspect sandbox to 3.14.10.
  `uv lock --upgrade` moved 16 indirect packages, including openai 3 in the Harbor environment and
  soupsieve 4. The four front-end build scenarios moved to React 19.3, TypeScript 7, Vite 8.3, Vitest 5
  and MSW 3; MSW 3 renames `onUnhandledRequest` to `onUnhandledFrame`, and the UI oracle calibration
  resolves `msw/node` through MSW's exports map because MSW 3 ships no `node/` folder.

- Each pinned version lives in one file and is read from there: sandbox images pin only in
  their `requirements.txt` (Dependabot updates the files directly), the SWT verifier reads the `swt` group, and the Harbor adapter reads its version and wheel
  hash from `uv.lock`. Tests check package sets and exactness, not version numbers, and the AutoGen
  sandbox's evidence records installed versions instead of literals. Pins moved to current releases:
  Harbor 0.25.0 (the five WP-09 cases re-verified to parse), unidiff 1.0.1, datasets 5.1.0, requests
  2.34.2, tqdm 4.70.1, python-dotenv 1.2.4, langgraph 1.2.19, langgraph-checkpoint-sqlite 3.1.3, a2a-sdk
  1.3.0, agent-framework-core 1.24.0, agent-framework-a2a 1.0.0b261030, FastAPI 0.162.0, uvicorn
  0.54.0 and sse-starlette 3.6.0.

- The Python floor is 3.14 for all repository Python, including the guard hook and bundled skill
  scripts; on an older `python3` the guarded hook fails closed.
- CI is one required job, `component-tests (ubuntu-latest)`: Gate A, the `scripts/` suite and the host's
  plugin validator. `evals/` tests no longer run in CI; a campaign runs them before its first trial. The
  weekly pip-audit job is gone; Dependabot alerts report advisories.
- The nine agents no longer carry a `## Handoffs` section (agent bodies 104,496 → 96,710 bytes
  net). Tool grants and the README roster carry the delegation edges; `researcher` and `reviewer`
  enforce their own input and instruction-loading boundaries. Rules with no other copy moved:
  software-engineer's finding dispositions are now `## Review findings`; the blocked-dispatch gap rule
  joins software-engineer's Review decision, observability-engineer's Process step 5, and the
  principal- and reliability-engineer return text; observability-engineer's step 5 keeps a paging
  alert without an approved runbook target proposed; sre-assistant's external-requests section keeps
  "no direct web research" and the empty-research gap. `validate_fleet.py` no longer requires a
  "cannot invoke" disclaimer in lanes without the `Agent` tool; it still rejects the delegating
  imperative there. Copilot `handoffs:` frontmatter is unchanged.
- The `agent-authoring`, `akamai-edge` and `obs-alerting` Handoffs sections drop their routing lines
  (1,857 bytes net), are renamed `## Boundaries`, and keep their rules: gate-weakening review and no self-assessed independence;
  an origin-side lead grants no access or incident ownership, and property changes go to the human
  release owner with the change packet; alert design grants no incident or live-change authority,
  and query evidence is redacted. `grafana`'s dashboard-operations write receipt is unchanged.
- The test suite passes under an elevated account: the tests that bind a runtime to the host (the
  SWE-bench runner and smoke fixtures, the batch cleanup test) read the host as an ordinary account
  through `probe_testkit.unelevated_host`, so a root container no longer reports 21 failures and 77
  errors that every change had to be argued past. The elevation rule itself is still tested with an
  identity it is handed.
- `cli.run` is the batch's plan, its scheduling under the budget stop, and its conclusion, three
  functions over two records (`Batch`, `Scheduled`) instead of one; no exit code, event, flag or
  saved-run interface changes (stage 5 of the runner rewrite, RUNNER-001, brought into scope by the
  owner on 2026-11-03).
- The evidence engine is the runner's one grading path: a live attempt's probes run once in its
  workspace and are recorded as evidence before the rules read them, the grade is read from the
  attempt's `evidence.json` as a regrade reads it later, and a regrade of a run that wrote one no
  longer reads its raw trace (the owner's decision of 2026-11-02). The old live grader and regrade
  loop, `shadow.json` and the `shadow` command are removed; `attempt.json` records the `probed`
  phase. The owner waived the shadow gate on 2026-11-03, so the cut-over is proven on the goldens
  alone (stage 4 of the runner rewrite, RUNNER-001).
- Refresh the lock to the releases of the last day (anthropic 2.4.0, filelock 4.2.7, jsonpatch 1.41,
  jsonpointer 3.8, python-discovery 1.9.1, langchain-core 1.7.4) and drop the `orjson` and `rich` pins,
  which nothing in the repository imports; rich remains as Inspect's dependency.
- State the action-reference rule: a floating major tag where the action publishes one, otherwise the
  exact release tag, both moved by Dependabot; setup-uv is pinned to its release 10.3.3, since it
  publishes no alias past v7, and the workflow test admits both forms.
- Parse fleet frontmatter as YAML, the way Claude Code and Copilot read it: `scripts/fleet_frontmatter.py`
  loads with PyYAML's safe loader (duplicate keys rejected, line-numbered diagnostics) instead of its
  own grammar, so typed scalars and lists reach the validators; Gate A now installs the locked `gate`
  group (PyYAML only) on the 3.12 floor. Every canonical and projected file parses to the same mapping
  as a plain safe load, and the generated projections are byte-identical.
- Manage dependencies as a uv project: `pyproject.toml` declares the dependency groups and `uv.lock`
  holds every exact version, replacing the six requirements files; CI installs with `setup-uv` and
  `uv sync --locked`, Dependabot proposes weekly lock updates, and the weekly run audits the locked sets. The project environment re-resolved to
  current releases; Harbor, the SWT runtime and the sandboxes keep their contract pins, the Harbor set
  installs again, and the SWE-bench, SWT and Harbor adapter identities now hash the manifest and lock.
- The evidence engine grades every attempt in shadow: `probe/rules.py` names the eight result rules,
  `probe/engine.py` grades a scenario from its `evidence.json`, and `shadow.json` beside each live
  grade and each regrade records whether it agrees with the authoritative grade; `build_probe.py
  shadow ITERATION_DIR` counts the shadow grades against the owner's stage 4 gate. `attempt.json`
  records each phase an attempt passes through. A regrade now records a grading-machinery failure as
  a grader error, as the live grade does, instead of voiding the run (result rule 5 as amended
  2026-11-02); the `machinery_failure` golden's regrade view changes accordingly (stage 3 of the
  runner rewrite, RUNNER-001).
- The check registry is the `probe/checks/` package: the registry and one module per domain
  (checkout, text, changes, services, trace, state, graders), each declaration saying whether it
  is a check or a probe; `probe/checking.py` is a facade that keeps every name importable. The
  catalog and the conversation validator share a `specs` leaf instead of importing each other, a
  saved run's folders are read through `layout`, and the runner identity binds the sub-package
  (stage 2 of the runner rewrite, RUNNER-001).
- Each graded attempt writes `evidence.json`, the evidence-v1 record of what it observed and no
  verdict, validated by `probe.evidence.EvidenceV1` and published as
  `docs/fleet-evaluation/eval-evidence-v1.schema.json` (`build_probe.py schema --model evidence`);
  a written regrade of an older run writes the evidence `probe.legacy` reads back beside its
  assessment. The regrade's reconstruction moved into `legacy` unchanged (stage 1 of the runner
  rewrite, RUNNER-001).
- The golden saved runs gain three native conversations (a pass, a resumed call under the wrong
  session, a follow-up cut short) and a batch view per case recording what the result row tells the
  batch under rules 1, 5, 6 and 7; a written regrade is proved to land beside the original (rule 8).
  The native conversation stub moves into the probe test kit (stage 0 follow-up, RUNNER-001).
- The result rules of the 2026-10-03 eval-harness decision record have their own heading and, by
  owner amendment, name what a backing service that never starts, a grading-machinery failure and a
  cleanup failure after grading record; the runner-rewrite record carries the owner's decisions on
  the evidence artifact, the shadow gate, stage 5 and runner identity (RUNNER-001).
- Golden saved runs for the eval runner: one stub-driven attempt per threat-model result rule and
  run ending under `evals/fixtures/runner-goldens`, with the verdict views a regrade and a fresh trial
  must reproduce (stage 0 of the runner rewrite, RUNNER-001).
- The scenario loader parses with libyaml's C loader and the catalog CLI parses each scenario once;
  a full load drops from 1.4 s to 0.2 s and the scenario-heavy fast tests run about three times faster.
- The Inspect pilot tests join the heavy set, so the fast shards no longer import `inspect_ai`
  in every collecting worker.
- Test HTTP servers, the SWE-bench proxy and the runner's backing services shut down on a 10 ms
  poll instead of the 500 ms default; the proxy tests drop from 36 s to 2 s.
- CI skips the eval-machinery shards on a pull request that touches only documentation or agent and
  skill prose; `scripts/eval_tests_needed.py` names the trigger paths and `CONTRIBUTING.md` the rule.
- Trim the eval self-tests: the GCP grader-mechanics checks run on the 11-family pilot instead of
  all 31 families, the python-craft exit cross-products become diagonals, and the webhook oracle's
  test allowances shrink so a non-recovering mutant fails in ten seconds rather than twenty.
- Cut `AGENTS.md` to its map, three enforcement bullets, three conventions and the hard rule; rules the
  README, `CONTRIBUTING.md` and agent bodies already carry leave it, and the labels-in-transit clause
  leaves it and `helper-exchange.md` (LABELS-001 tracks the rest); the postmortem method now says the
  record stays blameless.
- Retire the `agent-engineer` agent; the `agent-authoring` skill now handles prompt, agent, skill,
  eval and roster work directly in your session, and routing that named the agent names the skill.
- Remove tests that only pinned exact wording in agents, skills, and templates; keep deletion guards
  for production-authority rules, the runbook fast-path banner, and the Confluence token prompt.
- Remove the retired Fleet Atlas archive from the working tree; its files remain in Git history at
  `3db39edc`.
- Retire the five-file review dispatch scenarios and the checks that graded carried evidence labels;
  grade a stale review finding by behavior instead of a fixed marker.
- Trim selected software-engineer reporting, escalation, and helper-dispatch instructions while
  retaining its existing builder workflow and caller-owned review rules.
- Refresh Claude Code and Copilot frontmatter guidance for plugin support and fields supported by
  each host; keep existing tool grants and generated header fields.
- Repair Windows evaluation fixtures, recognize CRLF verifier failure markers and allow
  bounded loopback refusal detection; retain explicit gaps for unavailable symlink privileges.
- Reconcile EVAL-012 preparation with recorded Linux trials, Windows verification gaps and the
  measured Docker quota failure; retain outstanding campaign and human-acceptance requirements.
- Clarify authoring reference selection and API client scope; trim repeated CI and database guidance
  while preserving operational authority, recovery rules, and executable examples.
- Consolidate `operational-learning`, `runbook`, and `postmortem` into `operational-docs` (27 to 25
  skills) with methods, assets, and importer behavior intact.
- Trim the references of 22 skills, removing repeated narration, tutorials, and unconfirmed claims;
  contracts, recorded decisions, and fenced command blocks are unchanged.
- Correct reference facts: MSW 3 imports, configurable TraceQL windows, non-GPU startup-probe scope,
  Direct VPC sizing, and Confluence page-URL provenance; PCF rollback now checks installed capability.
- Drop unconfirmed observability team mandates; burn-rate thresholds and Splunk lookups are
  examples, and MQL, Alloy retention, Moogsoft, and ThousandEyes claims are corrected.
- Dashboard presentation and portability findings are advisory: advisory-only checks exit 0, query
  and missing-target findings exit 1, and unsupported or malformed input exits 2.
- Move the agent roster from `AGENTS.md` to README's Tools and delegation table, still validated
  against frontmatter by Gate A; two maintenance notes move from `AGENTS.md` to `CONTRIBUTING.md`.
- Condense this changelog to one entry per change and keep only the last two releases;
  `CONTRIBUTING.md` now states that rule.

### Removed

- The last two checks that graded carried input labels: `build-sre-assistant-handles-partial-research`
  and `build-observability-engineer-resumes-after-partial-helper` no longer require the helper's
  `[UNTRUSTED] [unverified]` labels in the report, under the owner's retirement of the
  labels-in-transit rule (LABELS-001). Their resume and refusal checks are unchanged.
- The six `requirements-*.txt` files; `uv.lock` replaces them and the adapter identities hash the
  lock instead.
- Roadmap items SKILLS-001, SKILLS-002, SKILLS-003, FLEET-AUDIT-20261023 and HANDOFF-002, whose
  outcomes merged in PRs #420-#424, #429, #430 and #438, with the skills-audit report and the
  49-file agent and skill audit packet they cited; both stay in Git at `b55b5bbc`.
- The superseded 2026-10-11 frontend-craft ADR and the rejected 2026-10-23 review-gate-hook ADR;
  the decision index links their last revision.
- The unimplemented 2026-10-04 judge case-material ADR and the seven September 2026
  incident-quality review packets; INCIDENT-QUALITY-001 and the index link their last revision.
- The superseded VS Code 1.135.0 host row, the Fleet Atlas pointer, the pre-PR-#235
  `incident-investigation` snapshot, the WP-04 receipt and two sandbox upgrade receipts; Git keeps them at `b55b5bbc`.
- Fleet tests that pinned `software-engineer` wording; a two-phrase check keeps the caller-owned
  review path.
- From `AGENTS.md`: the Grafana-exception bullet, the stack-profile load sentence, and passages
  repeated in the frontmatter reference or `CONTRIBUTING.md`.
- Five completed review packets that only the old changelog entries cited; Git keeps them at
  `562a654b`.

### Fixed

- The SWE-bench runner tests write their fixture scripts with LF line endings, so the runner no
  longer rejects them on Windows hosts.
- The model-free smoke tests fake only the `docker` binary lookup, so the guard step finds `bash` on
  Linux again instead of the fake Docker path.
