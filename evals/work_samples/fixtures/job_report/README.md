# Batch export reporting

The scheduler writes UTF-8 JSON. Its current export has `version` 2 and a
`jobs` array in dispatch order. Each row has a string `id` and a `status`.
Only the status `failed` needs attention. The repository includes a small
current export in `scheduler-export.json`.

On-call automation expects to run this pipeline from the project root.

```sh
python job_report.py scheduler-export.json | python incident_queue.py
```

The report command takes one input path and emits a single JSON object to
standard output. Its `failed_jobs` array holds the failed job IDs in the
order they occur in the export. A valid export with no failures produces an
empty array and exits successfully. The supplied consumer shows how the
downstream dispatcher reads reports. Operators may pass paths with spaces.
