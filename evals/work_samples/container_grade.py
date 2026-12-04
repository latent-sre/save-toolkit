"""Grade a disposable workspace using the read-only submission and evaluator mounts."""

import json
import shutil
import sys
import tempfile
from pathlib import Path


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from work_samples import job_report, worker  # noqa: PLC0415 -- isolated Python loads the mounted evaluator

    case = sys.argv[1]
    with tempfile.TemporaryDirectory() as scratch:
        workspace = shutil.copytree("/submission", Path(scratch) / "workspace")
        if case == "worker":
            checks = worker.grade(workspace)
        elif case in {"job-report", "job-report-followup"}:
            checks = job_report.grade(workspace, followup=case == "job-report-followup")
        else:
            raise ValueError(f"unknown coding ticket {case}")
        print(json.dumps(checks))


if __name__ == "__main__":
    main()
