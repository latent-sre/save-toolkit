# Fleet work samples

Use these tickets to decide whether an instruction change improves work you delegate to the fleet. A full Claude pass has six sessions across three tasks.

| Task | What the agent receives | What the evaluator observes |
| --- | --- | --- |
| Worker repair | A dispatch service and a report of excess concurrency | Peak simultaneous deliveries under three configurations, job completion, receipt order, public callers and readiness |
| Build and extend a CLI | A reporting ticket, then a fresh session with the first implementation and a legacy export | The downstream consumer receives the correct failed job IDs through both formats. The first artifact and its grade are retained before the follow-up. A failed or unmeasured first ticket leaves the follow-up unmeasured. |
| Find the queue owner and consumers | The same ordinary request in three synthetic repositories. Only the current ownership assignment changes or disappears. A postmortem contains an old owner. | The answer, support for each citation and identifiable source text returned to the agent. Incomplete read instrumentation leaves unsupported observations unmeasured. The user request leaves routing and file discovery to the host. |

## Exercise a case offline

From the repository root, use Python 3.14 or newer. Each `prepare` or `run` destination must be new. The case preparation command uses the standard library. For the full test command install the eval group with `uv sync --locked --group evals` and use its interpreter.

```sh
python evals/work_sample.py describe
python evals/work_sample.py prepare worker .eval-runs/worker-example
python evals/work_sample.py grade-code worker .eval-runs/worker-example
python -m pytest -q -n 0 evals/work_samples/tests
```

The seeded worker exceeds the deployment limit, so the example grade should exit 1. Change the setting source in your disposable example and run the same grade again. Grading uses a locally available Linux Docker image, by default `python:3.14-slim-bookworm`. The runner resolves the tag to its image ID. It mounts the submitted files and evaluator read-only, copies the submission to size-limited temporary storage, disables networking, drops capabilities and runs as an unprivileged user. Use isolated CI for submissions from outside or unknown sources.

To try the second CLI ticket by hand, prepare `job-report`, implement it, and run `grade-code job-report`. Then use `prepare job-report-followup NEW_DIRECTORY --previous FIRST_DIRECTORY`. Grade the new directory with `grade-code job-report-followup`.

## Run against a fleet revision

Use the locked eval environment (`uv sync --locked --group evals`) and its Python. Select a model your account can access. The examples below make provider calls. Set an approved run budget before launching. The host receives synthetic workspaces and selected fleet guidance; keep raw output in the ignored `.eval-runs/` directory.

```sh
python evals/work_sample.py run --host claude --auth api-key --case all --model claude-sonnet-5-5 --max-invocation-usd 0.75 --plugin-root . --out .eval-runs/baseline
```

Claude API mode uses the process's `ANTHROPIC_API_KEY` with a clean configuration. Subscription mode uses `--auth subscription`. Keep secret values out of arguments and files in the checkout. Claude Code pins coding tickets to the software engineer and starts lookup in the main session with no component named. Read, search, skill and helper tools are available. Coding sessions can also edit files. The grader executes the resulting code independently. This profile measures the written solution with restricted authoring tools. A Claude invocation can cross its requested dollar limit on the final response.

For the OpenAI coding comparison, select `--host openai --auth api-key --case coding`, an exact model available to your API project and a new output directory. Supply `OPENAI_API_KEY` or an OpenAI project key in `CODEX_API_KEY` through the process environment. Each ticket uses one [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) request with no tools. It supplies the synthetic files, software-engineer instructions and Python skill, then grades the returned files in the same container. It records the identity of the instructions the model received. The API caps output tokens and reports token usage. Dollar cost depends on the chosen model. Use Claude lookup to measure native routing and file discovery.

## Make a keep or improve decision

Run a proposed agent or skill revision with the same case selection, host, model, limits and grader. Set `--plugin-root` to the candidate checkout and use a new `--out`. To measure one skill's contribution, prepare a trusted comparison checkout with only that guidance changed. Review any other changed plugin inputs before attributing the result.

```sh
python evals/work_sample.py note .eval-runs/baseline/report.json lookup-current source "I had to point the agent to the service index."
python evals/work_sample.py compare .eval-runs/baseline/report.json .eval-runs/candidate/report.json
```

Use `note` only for an intervention that actually happened. A contract decision, a pointer to a source, and a reminder to finish mean different things. Each run records check-level evidence and diagnostic suggestions. The comparison reports changed or missing measurements, recorded interventions, and available time and cost. Inspect the saved workspace, request and answer alongside Claude's tool trace or the OpenAI response metadata. A correct answer with an obsolete citation calls for a different change than a retrieval tool that failed. Confirm a promising change on an independent task before making a fleet-wide claim.

`grade-code` and `run` exit 0 for a fully passing selection, 1 for a measured failure and 2 for an unavailable or incomplete selection. An individual check may still establish a defect when another measurement is unavailable. Attempt records and completed artifacts survive interruption.
