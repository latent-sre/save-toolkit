# Fleet evals

Find the relevant checks here, then use the existing runner for that kind of work.

| Layer | What it establishes | Entry point |
|---|---|---|
| Structural checks | Fleet wiring, assets, links, and generated adapters are well formed | `python scripts/gate_a.py` |
| Offline tests | Behavior of the shipped scripts, carrier grader, and work-sample harnesses | [Run the offline tests](#find-and-run-checks) |
| Carrier receipt checks | Whether the original job remained unique and the agent received its authoritative carrier record | [Run the offline example](examples/carrier/README.md) |
| Work samples | Can the fleet repair a worker, extend a previous agent's CLI, and find current team records? | [Prepare, run and compare the pilot](work_samples/README.md) |
| Native evals | Agent behavior on explicit scenarios and a particular model/host | `python evals/build_probe.py` |

Passing an offline test does not establish live model performance. Human acceptance of the exact
candidate remains separate. [CONTRIBUTING](../CONTRIBUTING.md#3-verify-in-proportion-to-the-change)
owns the required verification policy; named suites are focused checks within it.

## Find and run checks

Use the verified project interpreter (`python` below), from the repository root.

```bash
python evals/catalog.py suites
python evals/catalog.py show --suite python-craft
python evals/catalog.py list --component skill:python-craft
python evals/catalog.py list --profile incident-v1
python evals/catalog.py tests --suite readonly-guard --json
python evals/catalog.py tracks
python evals/catalog.py coverage
python evals/catalog.py check

python -m pytest -q scripts evals/tests evals/work_samples/tests
python evals/build_probe.py validate          # offline scenario validation
```

Use `show` to see what a suite contains. For example, `python-craft` contains native scenarios,
while `readonly-guard` and `work-samples` contain pytest files. Use `coverage` to find unassigned
cases or files. [Capability map](docs/coverage.md)

`tracks` distinguishes active runners and tooling from inactive proposals and planned tracks. It
does not activate them. Retired external benchmark adapters (`itbench`, `swebench`, `swt`,
`harbor`), experimental runners (`inspect_*`, `muse`, `codex`), and the two Python sandboxes
remain preserved in Git history at [`63f167df`](https://github.com/latent-sre/save-toolkit/tree/63f167df).

Native discovery supports `--kind`, `--component`, `--profile`, and `--suite`: repeated values within
one filter are OR, different filters are AND. A component is the pinned agent/skill or routing target,
including negative routing targets. It does not imply coverage of every indirectly loaded skill.
Conversation profile is separate from runner kind. Use named suites for cross-cutting workflows.

## Change the evals

CI runs Gate A, Ruff, Mypy, `evals/catalog.py check`, `evals/build_probe.py validate`, and the
offline test suites under `scripts/`, `evals/tests/`, and `evals/work_samples/tests/`. For eval
changes, report the relevant offline validation or saved-run comparison in the PR. Live evals run
from `evals/build_probe.py` in a manual clean room. Raw traces and the batch summary stay private
under `.eval-runs/`; quote the numbers you rely on into the PR or review that uses them.

| Change | Evidence |
|---|---|
| Scenario data, prompt, target, or expected result | `python evals/build_probe.py validate` and the matching suite/oracle checks |
| Eval harness, grader, runner, or shipped scripts | `python -m ruff check`, `python -m ruff format --check`, and `python -m mypy` (configured in [`pyproject.toml`](../pyproject.toml)); `python evals/judge.py --calibrate` after a rubric edit |
| Judge, clean room or oracle Python | `python -m ruff check --isolated --select E9,F63,F7,F82 evals/judge.py evals/clean_room.py evals/oracles`; preserve byte-bound formatting and incremental typing unless a broader migration has a measured benefit |

- **Suites:** run `python evals/catalog.py check` when changing suite membership or the track index.
- **Scenarios and runner:** every active scenario declares `max_turns`, and runner edits retain a
  saved-run `rescore`/`diff` comparison explaining every changed verdict (see
  [running](docs/running.md) and [internals](docs/internals.md)). Oracle changes also exercise the
  supervised completion path, including candidate failure and early exit, unavailable measurement,
  and oracle crash.
- **Optional oracle runtime deps:** install `uv sync --locked --group evals` when running live
  FastAPI/uvicorn/jsonschema oracles. Offline tests in `scripts/`, `evals/tests/`, and
  `evals/work_samples/tests/` run in the default `test` group.

## Freeze a native selection

Organize cases first. After definitions are finalized, export exact case fingerprints and trial slots:

```bash
python evals/catalog.py select --suite python-craft --trials 3 \
  --out .eval-runs/python-craft-next/selection.json
python evals/build_probe.py validate --selection .eval-runs/python-craft-next/selection.json
```

Export never launches a model or grants run approval. A selection file is never overwritten.
Existing results retain their original identities.

For an authorized campaign, `build_probe.py run --selection PATH` uses the frozen cases and total
trial count with the usual model, label, plugin, calibration, and budget options. Use `--run-offset O`
and optionally `--trials K` to run slots `O+1..O+K` within the frozen total; omitting K runs the remaining
slots. The runner retains exact selection bytes under `OUT/selections/` before scheduling. Changed
case definitions are refused. [Running guide](docs/running.md) covers execution requirements.

```bash
python evals/campaign_report.py .eval-runs/python-craft-next \
  --selection .eval-runs/python-craft-next/selection.json --label candidate
```

The report keeps missing slots visible. Its logical JSON hash is distinct from the retained file's
`selection_file_sha256`. [Campaign reporting](../docs/fleet-evaluation/campaign-report.md) explains
costs, attempts, and interpretation. [Suite authoring](docs/authoring.md#suite-authoring) explains
membership and the JSON interfaces.

[Evidence isolation diagnostics](evidence-isolation/v1/README.md) separate exact retrieval from
interpretation. The v1 manifest freezes that README, including its historical pytest command. The
test file has since retired; use `python evals/build_probe.py validate` for current scenario
validation. The controls and live run plan remain unaccepted.

## Reference guides

| Guide | Use it for |
|---|---|
| [Running](docs/running.md) | Setup, native execution, comparisons, and reporting |
| [Authoring](docs/authoring.md) | Scenarios, suites, graders, oracles, and calibration |
| [Internals](docs/internals.md) | Runner structure, provenance, clean-room boundaries, regrade/rescore |
| [Case guides](docs/case-guides.md) | Case-family explanations and offline controls |
| [Capability coverage](docs/coverage.md) | Current suite/track map, limitations, and useful missing evaluations |
| [Evaluation contracts](../docs/fleet-evaluation/contracts.md) | Record schemas, execution/assessment rules, and storage contracts |
