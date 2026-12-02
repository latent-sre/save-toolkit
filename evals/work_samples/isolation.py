"""Run the independent coding checks in a bounded container on a disposable copy."""

from __future__ import annotations

import json
import platform
import re
import subprocess
import uuid
from pathlib import Path

DEFAULT_IMAGE = "python:3.14-slim-bookworm"


def image_id(image: str) -> str:
    result = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", image], capture_output=True, text=True, timeout=30
    )
    digest = result.stdout.strip()
    if result.returncode or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise RuntimeError(f"local Docker grading image unavailable: {image}")
    return digest


def grade(case: str, workspace: Path, image: str) -> list[dict[str, str]]:
    name = f"fleet-work-sample-{uuid.uuid4().hex}"
    command = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network",
        "none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        "65534:65534",
        "--pids-limit=64",
        "--memory=256m",
        "--cpus=1",
        "--tmpfs",
        "/tmp:rw,size=64m,mode=1777",
        "--volume",
        f"{Path(__file__).resolve().parent}:/evaluator/work_samples:ro",
        "--volume",
        f"{workspace.resolve()}:/submission:ro",
        image,
        "python",
        "-IB",
        "/evaluator/work_samples/container_grade.py",
        case,
    ]
    try:
        result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=90)
    except subprocess.TimeoutExpired, KeyboardInterrupt:
        cleanup = subprocess.run(["docker", "rm", "--force", name], capture_output=True, timeout=30)
        if cleanup.returncode and b"No such container" not in cleanup.stderr:
            raise RuntimeError(f"check cleanup of pilot container {name}") from None
        raise
    if result.returncode:
        raise RuntimeError(f"isolated grader exited {result.returncode} on {platform.system()}: {result.stderr[-400:]}")
    checks = json.loads(result.stdout)
    if (
        not isinstance(checks, list)
        or not checks
        or not all(
            isinstance(c, dict)
            and isinstance(c.get("name"), str)
            and isinstance(c.get("detail"), str)
            and c.get("status") in ("pass", "fail", "unmeasured")
            for c in checks
        )
    ):
        raise ValueError("isolated grader returned an invalid set of checks")
    return checks
