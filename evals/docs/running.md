# Running evaluations

[Evaluation home](../README.md) · [Verification policy](../../CONTRIBUTING.md#3-verify-in-proportion-to-the-change)

## Run it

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

`--max-invocation-usd` optionally supplies Claude's USD limit on each invocation.
Persistent sessions retain the tighter of that value and their existing USD 0.75 limit.
This is separate from `--max-batch-usd` scheduling, and may overrun by a final response;
neither flag establishes a provider-side hard cap across multiple campaigns.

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
from their v1 records: counts, attempts and known and unknown spend per arm, then each
case as a gain, regression, unchanged, unmeasured, missing pair or not compared, then unusable records
and legacy runs. An arm pools against a case's native threshold only while the scenario still has the
digest its records name. `--json` prints the logical report. It grades nothing, so it is not part of
the runner's identity.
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

For the practical coding and lookup work samples, see [`evals/work_samples/README.md`](../work_samples/README.md).
For offline carrier receipt checks, see [`evals/examples/carrier/README.md`](../examples/carrier/README.md).
Retired external benchmark adapters (`itbench`, `swebench`, `swt`, `harbor`) and experimental
runners (`inspect_*`, `muse`, `codex`) remain in Git history at
[`63f167df`](https://github.com/latent-sre/save-toolkit/tree/63f167df/evals).
