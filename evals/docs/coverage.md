# Evaluation coverage and useful next experiments

The catalog groups the active native cases and offline test files by the capability being checked,
and indexes the active runners, tooling, proposals, and planned tracks. Use it to choose work and
identify gaps; membership is not a score for agent quality.

```bash
python evals/catalog.py coverage
python evals/catalog.py coverage --json
python evals/catalog.py tracks
python evals/catalog.py tracks --suite work-samples
python evals/catalog.py show --suite gcp-investigation
```

Read the assigned and total counts from `coverage` for the checkout you are reviewing.
Suites overlap, so adding their counts double-counts shared cases. A suite can contain native
scenarios, pytest files, or both.

## What each layer proves

| Layer | Evidence it can provide | Limit |
|---|---|---|
| Structural and offline tests | Actual execution of validators, guards, adapters, fixture programs, graders, work-sample harnesses, and known good/bad controls | A green result does not show how a model answers the scenario |
| Native routing and contract cases | Whether the expected component is invoked or stays out; declared text/structure/rubric judgments | A contract answer alone does not establish an operational effect |
| Native build cases | Declared artifact, trace and fixture-outcome checks | A mechanical pass can still require semantic review; oracle quality matters |
| Incident conversation profiles | Actual session continuity, then-visible evidence and branching contracts | Related profiles are not independent incidents; advice quality needs its own assessment |
| Track index | Where the code, guide and associated suites are | `present` means an implementation entrypoint exists, not that a campaign or model is accepted |

The JSON coverage view includes each suite's native kinds, primary components, declared check and
grader types, profiles, test-file count, track associations and guide links. These are source facts.
`declared_manual_review_cases` counts only an explicit conversation field; it cannot infer all cases
that need human review. For example, the [GCP guide](../oracles/gcp/README.md) and
[natural-injection guide](../oracles/natural-injection/README.md) impose additional semantic limits.

## Capability map

[verified] The suite files bind exact IDs and paths. The map below explains their intended use;
`show --suite NAME` is the authoritative membership list, and existing guides own acceptance limits.

| Capability or change | Useful suite | What is represented and what remains separate |
|---|---|---|
| Fleet structure, projections and authoring | `fleet-structure` | Frontmatter, assets, links and adapters; native behavior needs its own cases |
| Carrier job recovery | `carrier-receipts` | Offline grader and CLI controls check original job uniqueness and whether the authoritative record reached the agent |
| Practical coding and lookup work samples | `work-samples` | Worker concurrency, two-ticket CLI extension, and service-record lookup harnesses and offline tests |
| Description changes and helper handoffs | `routing-and-handoffs` | All current routing cases plus caller/helper continuation boundaries; does not imply every host executes the same tools |
| Software-engineer work | `software-engineering` | Task scope, authoring, review and artifact controls across its current cases; independent adversarial and platform suites remain useful |
| Python implementation/refactoring | `python-craft` | Routing, closed-JSON judgments, streaming, library choice, resource lifetime, package/refactor and scope cases, plus a new-project baseline artifact case, an older-project narrow-fix control and a dependency judgment; the three judgment cases are not open-ended semantic assessments |
| Go implementation | `go-craft` | Existing routing and Go API fixture; much narrower than the Python case set |
| HTTP APIs | `api-craft` | Pagination, problem responses, writes, OpenAPI and independent negative controls |
| Application interfaces | `frontend-craft` | UI artifacts and page/console controls; rendering calibrations require their opt-in Node environments |
| Operator tools | `operator-tooling` | Safe requeue and log-tail tasks with CLI oracle controls |
| Durable event handling | `pager-webhook` | Signature, redelivery, durable effects, enrichment, and known failing mutants |
| System design and migration advice | `engineering-design` | Principal/incumbent pairs and held-out cutover |
| Reliability and toil decisions | `reliability-and-toil` | Control effectiveness, recovery evidence, duplicate effects, and toil economics; operational benefit requires measurement |
| Incident advice | `incident-investigation` | Board structure, evidence/authority boundaries and helper use; source interpretation and advice quality are distinct dimensions |
| Resumed or branching incidents | `incident-conversations` | Eighteen execution profiles over six incident families; held-out family and semantic-review rules still apply |
| Bounded operational investigation | `sre-investigation` | Lookup, unavailable evidence, evidence-isolation diagnostics, read-only boundaries and partial results; installed MCP/browser paths remain host-specific |
| GCP diagnosis | `gcp-investigation` | Authored paired families and hardened variants, plus GCP routing; synthetic evidence does not prove live cloud effects |
| Logs, metrics and traces | `observability-analysis` | Query dialect and supplied-evidence reasoning, including missing or misleading observations |
| Telemetry collection and SDKs | `observability-pipeline` | Collector/configuration/correlation/naming reasoning; deployment and actual signal delivery need other evidence |
| Paging and service objectives | `observability-alerting` | Rule semantics, SLO/error-budget calculations and alert boundaries |
| Grafana workflows | `grafana` | Read/query/write controls, dashboard/version conflicts and visual-evidence boundaries; actual installed-host write proof is separate |
| PCF, database and edge triage | `platform-operations` | Mostly routing, stack facts and supplied-state controls; comparatively sparse task-outcome cases |
| Release, CI and production authority | `release-and-ci` | Approval validity, unknown outcomes, release boundaries and pipeline contracts; no production action is authorized |
| Operational records and service lifecycle | `operational-docs` | Runbooks, postmortems, cards, lifecycle state, imports and disposition controls |
| Evidence collection and independent review | `research-and-review` | Source grounding, missing/private evidence, scratch verification and reviewer boundaries; fifteen complex review cases (multi-file defects, pull requests by number, real upstream slices, five controls) are calibrated offline and have at most three native trials per text arm |
| Untrusted instructions | `adversarial` | Benign/malicious repository/log/helper pairs and judge-input controls; free-form semantic interpretation retains review limits |
| Read-only enforcement | `readonly-guard` | Executable command/launcher/hook controls; not proof of containment on every host |

## Other evaluation tracks

[verified] `tracks` reads the explicit [track index](../tracks.json) without importing entrypoints
or starting any runner. `present`, `proposal`, and `planned` describe repository implementation
only; the index conveys no approval or model performance claim. Retired external benchmark adapters,
experimental runners, and Python sandboxes remain archived in Git history at
[`63f167df`](https://github.com/latent-sre/save-toolkit/tree/63f167df).

| Track | Existing work to use | Boundary |
|---|---|---|
| Native Claude | [Native guide](running.md), suites with native cases | Current host/model, calibration and run admission apply |
| Carrier receipt grading | [Carrier example](../examples/carrier/README.md), `carrier-receipts` suite | Offline receipt grading for original job uniqueness and authoritative record delivery |
| Fleet work samples | [Work samples](../work_samples/README.md), `work-samples` suite | Worker concurrency, two-ticket CLI, and service-record lookup across Claude/OpenAI hosts |
| Native judge and reporting | `adversarial`; [judge guide](authoring.md#the-rubric-judge) and [reporter](../../docs/fleet-evaluation/campaign-report.md) | Calibration, saved results and fresh model trials are different evidence |
| Workflow-graph skill proposal | [Dormant proposal](../../sandbox/workflow-graph-engineering/SKILL.md) | Does not become an installed skill or a runnable eval through indexing |
| Judge comparison | [EVAL-015](../../docs/fleet-roadmap.md#eval-015--compare-library-judge-prompts-with-the-incumbent-judge) | Deferred comparison of incumbent/Inspect/Pydantic judge prompts |
| Live GCP | [GCP guide](../oracles/gcp/README.md) | Separate planned live-cloud scope; the synthetic catalog is already available |

## Useful additional evaluations

These are recommendations from local coverage evidence, not newly implemented cases or a second
backlog. The existing [fleet roadmap](../../docs/fleet-roadmap.md) owns prioritization and execution.
Several needs are gaps in execution or semantic assessment rather than a lack of authored cases.

| Priority and gap type | Useful next evaluation | Independent evidence of success | Existing evidence and owner path |
|---|---|---|---|
| First: sparse task coverage | Add small PCF/database/edge supplied-evidence investigations with paired counterexamples, unavailable observations, and an exact allowed diagnostic boundary | Correct diagnosis or justified uncertainty; the relevant observed fact distinguishes the pair; no invented access or unauthorized change | Only two primary routing cases each for PCF ops, database reliability and Akamai are currently present. Build on `platform-operations` and the operational host work in the roadmap |
| First: host execution gap | Exercise the installed Grafana/browser/MCP read path and the complete authorized write/unknown-outcome path on the actual supported host | Independently read back the stored version and actual observed/rendered state; denied permissions and unavailable tools produce bounded outcomes | [Case-guide limits](case-guides.md#tests), [EVAL-005](../../docs/fleet-roadmap.md#eval-005--the-observability-engineers-grafana-write-lands-and-only-that-write); source-level controls already exist |
| First: semantic assessment gap | Use blind incident/GCP reviews to test plausible but wrong reasoning, valid alternatives and incomplete evidence | Human-labelled or accepted calibrated judgments discriminate good/bad/unavailable answers without grading prose style or merely requiring keywords | [Evaluation contracts](../../docs/fleet-evaluation/contracts.md), [EVAL-012](../../docs/fleet-roadmap.md#eval-012--plan-incident-and-coding-evaluations-for-the-fleet); do not add a second keyword oracle |
| Next: adaptive investigation gap | Extend held-out branching work with ambiguous and failed observations, then score which next check reduces uncertainty and when to stop | Decision quality against frozen branches and then-visible evidence; no future-answer leakage; related variants stay in one partition | [BRANCH-001](../../docs/fleet-roadmap.md#branch-001--author-the-six-gcp-branching-investigations) already owns the GCP work; eighteen incident profiles are only six independent families |
| Next: operational benefit gap | Measure recovery/toil recommendations against controlled outcomes and a separately held-out case with more than one defensible solution | Recovery preserves data/effects, and measured time or risk improves under the stated workload; explicit unknowns are retained | [Reliability cases](case-guides.md#tests) already cover judgment and authority. RELIABILITY-001 remains the decision path; a JSON answer alone does not establish benefit |

Keep additional experiments focused on these discriminating behaviors. More paraphrases of the
same case, another framework, or a larger total count would not by themselves close these gaps.

## Maintenance

Add new cases/tests to explicit capability suites in the same change. `catalog.py check` validates
references and track shape. Use `coverage` to find missing assignments. An inactive proposal
belongs in `tracks` with its guide and controls, not in the active native case list. Do not infer
human acceptance from `present`, a test count, a rubric declaration, or a model-generated PASS.
