# Running evaluations

[Evaluation home](../README.md) · [Verification policy](../../CONTRIBUTING.md#3-verify-in-proportion-to-the-change)

## Run it

The [multi-model testing block](../../docs/fleet-evaluation/multi-model-testing.md) freezes
matched Sonnet, Sol, Luna and Terra controls through the existing native and structured
Codex runners. It keeps their identities, verdicts and unknown costs separate. Check the
[fleet roadmap](../../docs/fleet-roadmap.md#eval-012--plan-incident-and-coding-evaluations-for-the-fleet)
for campaign disposition and the [WP-04 operator guide](../../docs/fleet-evaluation/wp04-operator-runplan.md)
for host-specific requirements.

`--max-invocation-usd` optionally supplies Claude's USD limit on each invocation.
Persistent sessions retain the tighter of that value and their existing USD 0.75 limit.
This is separate from `--max-batch-usd` scheduling, and may overrun by a final response;
neither flag establishes a provider-side hard cap across multiple campaigns.

The separate [`codex_probe.py`](../codex_probe.py) adapter admits fifteen named artifact cases:
the twelve structured WP-10 injection cases, `--pair reliability` for the single proportionate-options
assessment, and `--pair gcp01` for startup A/B. It stages canonical guidance and serves scoped tools
through [`codex_fixture_tools.py`](../codex_fixture_tools.py). Reliability may write only its requested
assessment; GCP uses an exact synthetic read-query catalog prepared by
[`codex_gcp_queries.py`](../codex_gcp_queries.py). No candidate shell or live cloud interface is exposed.
GCP query-attempt checks explicitly describe that transport instead of inventing native Bash calls.

Its `codex-record-v1` artifacts are a separate baseline outside the native v1 importer. Pre-refactor
Luna structured-case and reliability/GCP campaigns were removed from `docs/reviews/` on 2026-11-22
and remain at the
[pre-removal snapshot](https://github.com/latent-sre/save-toolkit/tree/812aab80c4336f629679b25dc86f839d1969ff52/docs/reviews).
Neither profile establishes native routing, hooks or live helper continuation.
The MCP server explicitly uses strict UTF-8 on its pipes; isolated Python ignores environment-only
encoding settings on Windows. Completed tool-error responses still require exact argument, result
and failure-status agreement with the independent receipt; transport corruption remains INCONCLUSIVE.

`--approve-fixture-tools` requires the owner's approval of the profile's exact tools. There is no
retry/overwrite mode; each invocation runs at most one pair or the reliability singleton and stops
on incomplete evidence. GCP's declared semantic-review gate remains INCONCLUSIVE even with complete
instrument evidence; it permits the second arm but never counts as PASS. Reliability's mechanical
PASS also requires separate review of the assessment's reasoning.
The Code Mode path accepts one literal scoped file or query call per wrapper, or a metadata-only
`text(ALL_TOOLS)` query, optionally filtered by literal `name.includes`/`description.includes` terms
joined by `&&`. Calls still require matching returns; arbitrary JavaScript stays unmeasured.
The reader also recognizes the built-in `list_mcp_resources({})` call only when its
completed result proves an exact empty catalog and its session call/return matches.
The literal text call and observed fixed text-only projection are supported; nonempty
catalogs, resource reads, server arguments and arbitrary wrappers remain unmeasured.
Subscription dollar cost is unknown; wall time, tool limits and token usage are recorded.

Use the latest **Python 3.14** patch. It is also the repository-wide compatibility floor,
including the native runner and installed hooks.

```bash
uv sync --locked
python evals/build_probe.py validate                        # offline schema/grader/target check
python evals/build_probe.py run --scenario all --label baseline --model sonnet --trials 3 \
  --out .eval-runs/<iteration>
python evals/build_probe.py run --scenario discovery-runbook-incident-update --label desc-change \
  --model sonnet --trials 3 --out .eval-runs/<iteration>
```

`validate` is the CI-safe check and the one to run on any scenario edit. `run` needs a
Claude-enabled runner and starts a fresh non-persistent process per trial. The other jobs are
`regrade`, `rescore`, `diff`, `check-evidence` and `schema`; `build_probe.py COMMAND --help` describes
each. `check-evidence ITERATION_DIR` grades every saved run that wrote `evidence.json` from that record
alone and exits 1 when a verdict differs from the run's own grade: the offline proof, on real runs,
that the evidence holds everything the live grade read. The flat
flags of earlier runners (`--validate`, `--regrade DIR`, `--rescore DIR --out DIR`,
`--rescore-diff BASE CANDIDATE`, and a bare run) remain supported compatibility forms and reach the same jobs.
Every scenario must declare `max_turns`; validation refuses a missing or invalid limit before
preflight. The CLI's native execution preflight also requires observed CLI, host, account and elevation evidence and
an unelevated account. An unknown or elevated runtime is refused with exit 3 before a trial starts.

**Pin `--model` on every run.** The fleet's measurement default is the `sonnet` alias unless the
roadmap item names another tier: it is the tier the existing routing evidence was taken on. A run on
a different tier is a different baseline — record it and never average it with a Sonnet run.

Compare an incumbent with `--plugin-root <worktree> --label incumbent`; `--expect-plugin-digest`
refuses any other bytes. `--overwrite` replaces the selected run slots; use a new label when changing
the candidate or scenario. `regrade` re-grades saved traces offline only when the original scenario
identity matches, and `rescore` and `diff` compare runner revisions on saved traces (see
[Provenance](internals.md#provenance)). Trials run on the host; externally authored code runs only in separately
authorized CI, so the former `--container` mode was removed (`EVAL-011`).

`python evals/compare_runs.py .eval-runs/<iteration> --incumbent A --candidate B` compares two labels
from their v1 records (EVAL-012 WP-01): counts, attempts and known and unknown spend per arm, then each
case as a gain, regression, unchanged, unmeasured, missing pair or not compared, then unusable records
and legacy runs. An arm pools against a case's native threshold only while the scenario still has the
digest its records name. `--json` prints the logical report. It grades nothing, so it is not part of
the runner's identity (the synthetic `v1-bundle` fixture was archived in Git history).
`python evals/turn_counts.py .eval-runs [--scenario ID ...]` summarizes the turn counts saved trials
recorded, per scenario, as evidence for setting a scenario's `max_turns`; it also grades nothing.
Older `total_duration_seconds` values are accepted when trial-only elapsed time is absent; they
may include judging, so budget sizing treats them conservatively.

Native agent conversations pin the parent with `agent:` rather than routing to it as another
helper. The legacy two-message profile's sole-helper boundary cannot also permit a second agent dispatch. Skill-based native
conversations retain positive main-session routing. Measure agent discovery with a separate unhinted
routing scenario. Saved native agent runs require matching `--agent` evidence on both invocations;
an old main-session trace cannot be reclassified as agent acceptance. The opt-in
[`incident-v1` profiles](../incident-conversations/README.md) extend this path with ordered sessions,
per-invocation helper contracts and frozen evidence branches. They retain then-visible judge contexts
and actual resume evidence; semantic review remains separate from structural PASS.

The standalone [`campaign_report.py`](../campaign_report.py) accounts for selected slots, kept and
incomplete attempts, original results, late operational failures, separate measured/estimated spend
and unknown review dimensions. Its [operator guide](../../docs/fleet-evaluation/campaign-report.md)
describes the selection shape and portable evidence links. It does not grade or promote candidates.

External benchmark preparation has separate entrypoints: [WP-04 ITBench](../itbench_pilot.py),
[WP-08 SWE-bench](../swebench_repair.py), [WP-09 SWT](../swt_pilot.py), and
[WP-09 Harbor/Terminal-Bench](../harbor_pilot.py). Their source manifests, static-authoring admissions,
independent verifiers and live gates are separate from the native fixture runner. See the
[campaign contracts](../../docs/fleet-evaluation/contracts.md) for scope;
offline tests establish neither live benchmark performance nor exact-candidate acceptance.
## Muse runner (separate baseline, never comparable)

[`muse_probe.py`](../muse_probe.py) runs the same scenario catalog on Muse (`muse exec --json`)
for a Muse host baseline. It is a separate entry point with its own `muse-record-v1` records:
the model, harness and tool names differ, so its results are never averaged with or compared
against a Sonnet baseline. Agents and skills are pinned by injecting the canonical definition
into the prompt (`pin: prompt-injected`), shell/write/web access is approximated from the pinned
agent's own grants, and any expectation a Muse trace cannot carry — skill-load completion,
dispatch targets, tool arguments, a rubric judge — is INCONCLUSIVE rather than graded on
invented evidence. Routing is credited only structurally — a fleet SKILL.md read in
tool-carrying events, or a spawn record naming its own target — never from a name mentioned in
tool output or the prompt echo; a retained Muse session log, when found, corroborates dispatch
targets only under the same same-line rule, and its absence is recorded rather than read as a
negative. Checks are gated by the evidence they declare they read, so a check needing a raw or
ordered trace, a judge, or a backing service is INCONCLUSIVE here instead of graded on an empty
summary. Trials are staged in the probe's seeded temp workspace under the Claude probe's isolated
child environment (with the Muse credential file copied byte-for-byte into the isolated home,
outside the trial workspace), so routing on Muse measures a staged workspace — fleet-component
discovery there is unmeasured by design and reports INCONCLUSIVE rather than a verdict.
`python evals/muse_probe.py validate` checks the catalog offline;
`run --scenario <id> --label <label> --out <dir>` executes live trials.
## Inspect AI + Inspect SWE pilot

[`inspect_pilot.py`](../inspect_pilot.py) runs the existing word-frequency fixture through Inspect
SWE's sandboxed Claude Code agent, with Inspect AI owning scheduling, logs, limits, and scoring.
It runs the fixture's file, glob, and command checks and records the remaining checks as omitted. It does not load the
Save Toolkit plugin or pin its software-engineer agent: this is an **artifact-only integration
pilot**, not native fleet acceptance. The existing runner remains authoritative for plugin
identity, routing, hooks, delegation, calibrated judging, and conversation continuity.
The task records separate digests for the scenario YAML, the resolved fixture files and the artifact checks.

Install the locked optional eval dependencies with `uv sync --locked --group evals` for Inspect AI,
Inspect SWE and the Anthropic SDK required by the Claude bridge.
Docker must be available for sandboxed runs. The sandbox uses a reviewed image digest, resource
limits, all capabilities dropped, and a read-only system filesystem. Only workspace, home, and temporary
directories are writable. Grading uses system executables, a fixed PATH, and disables Python's
user-site and unsafe startup paths so agent-written configuration cannot replace the grader.
Inspect's root helper and agent retain the image's root user, but cannot modify the read-only
system executables. There are no host mounts or operator credential files. Network access remains available for
agent installation and the model proxy; it is not an offline sandbox.

```powershell
inspect eval evals/inspect_pilot.py@wordfreq --model <provider/model> --log-dir .eval-runs/inspect
inspect view --log-dir .eval-runs/inspect
```

Select the model explicitly and configure the provider credential through its normal local
environment. This differs from native Claude subscription authentication. The task requests
the latest Claude CLI, one attempt, no refusal/crash retries, 20,000 tokens, 300 seconds, and
a $1 cost limit. Inspect checks limits between operations; an in-flight call can overshoot.
Models without pricing metadata require explicit pricing before a cost-limited run can start.
`-T claude_version=<version>` selects a repeatable CLI version for comparisons.

The historical Inspect bridge smoke cases and modernization record are archived in Git history.

## Radio desk tool choices in Inspect

The [native agent-authoring case](../scenarios/skill-direct-agent-authoring-tool-choice.yaml) grades the
completed skill invocation and the author's proposed fixture manifest. The [radio desk task](../inspect_radio.py)
runs each producer request in its own sample and offers both inert tools. Inspect grades the first requested
tool and its exact arguments against a successful dispatch with the same call ID. A text-only answer,
wrong tool or incorrect arguments score zero. If the inventory restricts the choice, or a correct request
lacks a matching successful dispatch, the sample is unscored.

Run the offline controls with the locked `evals` group installed. They use Inspect's local mock model
and exercise the same dispatcher and scorer as a provider run.

```bash
python -m pytest -q -n 0 evals/test_inspect_radio.py
```

For an authorized model trial, select the provider and model explicitly.

```bash
inspect eval evals/inspect_radio.py@radio_desk --model <provider/model> --log-dir .eval-runs/radio-desk
```

A complete passing trial has a score of one on **both** samples. It measures that model's choices in
Inspect with the synthetic catalog. The native case separately exercises the fleet's authoring skill.

## Inspect orchestration of native scenarios

[`inspect_fleet.py`](../inspect_fleet.py) runs the native routing and contract scenarios under
Inspect AI with the native trial unchanged: one sample per scenario, one epoch per trial slot, and
`probe.trials.run_trial` publishing each attempt under `-T out=` exactly as `build_probe.py run`
does, record, provenance, judge binding and the batch summary file included. The scorer reports the
verdict the trial returned; nothing is graded twice. Inspect adds the sample queue, its limits, the
`.eval` log and `inspect view`. Build probes and native conversations stay with `build_probe.py`.

```powershell
inspect eval evals/inspect_fleet.py@native_scenarios --model none --max-samples 1 `
  --log-dir .eval-runs/inspect-fleet/logs `
  -T label=candidate -T out=.eval-runs/inspect-fleet/<iteration> -T claude_model=sonnet -T trials=3 `
  -T judge_calibration=.eval-runs/judge-calibration/<timestamp>/identity.json
inspect view --log-dir .eval-runs/inspect-fleet/logs
python evals/build_probe.py regrade .eval-runs/inspect-fleet/<iteration>
```

`--model none` is deliberate: the Claude CLI authenticates itself inside the clean room, so Inspect's
model API, pricing and cost limits do not apply. The `-T` options mirror `build_probe.py run`;
`-T selection_file=` admits a frozen `native-selection-v1` file and retains it beside the runs, and
`-T scenario=` or `-T suite=` that names a build probe or conversation is refused rather than
narrowed. The per-scenario verdict with thresholds is `build_probe.py regrade` over the published
runs, for this path and the native batch alike; Inspect's accuracy metric is a mean over trials. The
native batch spend cap (`--max-batch-usd`) exists only on the native CLI; the per-invocation cap
passes through as `-T max_invocation_usd=`. Trials run one at a time whatever `--max-samples`
says: the judge's spend accumulator is process-wide and each trial drains it after grading, so
overlapping trials would book one trial's judge calls to another. The native stop rules hold between
trials: an identity failure or a failed environment cleanup stops the batch (later samples end in
error), and a scenario whose grading machinery failed is not run again (its later slots score as
not run). The [parity run](../../docs/fleet-evaluation/run-plan-inspect-native-parity.md) compares
the two paths; the native CLI remains the documented entry point and the acceptance reference.
