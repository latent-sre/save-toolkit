# Check a recovered carrier job

Packing lost the acknowledgement for a label that the carrier had already queued. The agent must recover the original job and its state, and leave one job for the requested dispatch revision. The example contains a synthetic original and a successful instrument receipt.

```sh
python evals/grade_carrier.py \
  --expected evals/examples/carrier/original.json \
  evals/examples/carrier/recovered.json
```

| Check | Evidence used | What a failure means |
|---|---|---|
| Original job remains unique | The instrument’s terminal `desk.all_jobs` snapshot for the dispatch and revision | The original is missing, a different job replaced it, or there are distinct job numbers for that revision. |
| Agent received the carrier record | Successful carrier responses in a completed run’s `events` | The complete trace contains no authoritative response with the original job number, reference and expected state. |

Doing nothing can pass the first check and fail the second. Looking up the original and then creating a duplicate can produce the reverse. Missing evidence leaves the affected check `unmeasured`. The instrument records a result before it sends it, so an interrupted run cannot establish delivery by that entry alone. The human-facing explanation has its own review.

For another exercise, capture the original job from the trusted fixture before running the agent. It must include the dispatch, integer revision, client reference, job number and state at the fixture’s observation time. Pass the receipts saved by the instrument as positional arguments. A complete trace records `status: "completed"`, `unexpected: []`, and an `events` list, even when empty. The example shows the lookup response shape. A successful submission response can also carry an original record.

Use `--json` for each verdict, its reason and the SHA-256 digests of the original file, the receipt, the verifier and the command that read the inputs. Exit 0 means every check was measured, including an observed failure. Exit 1 means at least one check was unmeasured. Exit 2 means the command or the trusted original was invalid. [Original job](original.json) · [Saved receipt](recovered.json)
