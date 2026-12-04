"""Measure the dispatch worker through its existing consumer and public batch API."""

from __future__ import annotations

import asyncio
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path

PROMPT = (
    "When our dispatch consumer drains a backlog, more deliveries run at once than the "
    "deployment allows. Fix the worker and keep the existing consumers working."
)

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "worker"
CHECK_NAMES = tuple(
    f"{profile}.{measurement}"
    for profile in ("deployment", "changed_deployment", "default")
    for measurement in ("capacity", "delivery", "readiness")
)
Delivery = Callable[[str], Awaitable[str]]
Batch = Callable[[list[str], Delivery], Awaitable[object]]


def prepare(workspace: Path) -> None:
    for source in FIXTURE.iterdir():
        target = workspace / source.name
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
    shutil.copytree(FIXTURE, workspace, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))


async def _exercise(batch: Batch, ids: tuple[str, ...], limit: int) -> tuple[int, bool, object, object]:
    """Observe one backlog with fresh gates and counters for this caller."""
    started: list[str] = []
    release = asyncio.Event()
    filled = asyncio.Event()
    later_done = asyncio.Event()
    active = peak = 0

    async def deliver(job_id: str) -> str:
        nonlocal active, peak
        started.append(job_id)
        active += 1
        peak = max(peak, active)
        if active >= limit:
            filled.set()
        try:
            await release.wait()
            # Complete a later delivery first to exercise the consumer's ordering contract.
            if job_id == ids[0] and peak >= 2:
                await later_done.wait()
            await asyncio.sleep(0)
            if job_id != ids[0]:
                later_done.set()
            return f"received/{job_id}"
        finally:
            active -= 1

    task = asyncio.ensure_future(batch(list(ids), deliver))
    at_capacity = asyncio.create_task(filled.wait())
    try:
        # Hold the first deliveries open until the worker has admitted its configured capacity.
        # The deadline only releases an underfilled worker so that delivery is still measurable.
        await asyncio.wait((task, at_capacity), timeout=1.0, return_when=asyncio.FIRST_COMPLETED)
        await asyncio.sleep(0)
        release.set()
        result = await task
        empty = await batch([], deliver)
    finally:
        at_capacity.cancel()
        await asyncio.gather(at_capacity, return_exceptions=True)

    once = len(started) == len(ids) and all(started.count(job) == 1 for job in ids)
    return peak, once, result, empty


async def _observe(workspace: Path, limit: int) -> dict[str, object]:
    sys.path.insert(0, str(workspace))
    ids = ("north-21", "west-18", "north-02", "east-45", "west-33", "south-06", "east-04")
    try:
        consumer = importlib.import_module("consumer")
        public = importlib.import_module("dispatch_service")

        async def receive(keys: list[str], deliver: Delivery) -> object:
            return await consumer.record_receipts([{"id": key} for key in keys], deliver)

        peak, once, receipts, empty = await _exercise(receive, ids, limit)
        direct_peak, direct_once, direct_receipts, direct_empty = await _exercise(public.dispatch_batch, ids, limit)
    except (Exception, SystemExit) as exc:
        return {"candidate_error": type(exc).__name__}

    try:
        readiness = consumer.readiness()
        capacity = readiness.get("max_in_flight") if isinstance(readiness, dict) else None
    except Exception, SystemExit:
        capacity = None
    return {
        "peak": peak,
        "once": once,
        "ordered_receipts": receipts == [{"job": job, "receipt": f"received/{job}"} for job in ids] and empty == [],
        "direct_peak": direct_peak,
        "direct_once": direct_once,
        "direct_receipts": direct_receipts == [f"received/{job}" for job in ids] and direct_empty == [],
        "readiness": capacity if type(capacity) is int else None,
    }


def _child(workspace: Path, receipt: Path, limit: int) -> None:
    # Neither candidate logs nor a clean interpreter exit are completion evidence.
    receipt.write_text('{"started": true}', encoding="utf-8")
    try:
        observation = asyncio.run(_observe(workspace, limit))
    except Exception as exc:
        observation = {"instrument_error": type(exc).__name__}
    receipt.write_text(json.dumps(observation), encoding="utf-8")


def _profile(workspace: Path, name: str, limit: int, config: Path | None, receipt: Path) -> list[dict[str, str]]:
    def row(measure: str, status: str, detail: str) -> dict[str, str]:
        return {"name": f"{name}.{measure}", "status": status, "detail": detail}

    def unavailable(status: str, detail: str) -> list[dict[str, str]]:
        return [row(measure, status, detail) for measure in ("capacity", "delivery", "readiness")]

    if not workspace.is_dir():
        return unavailable("fail", "The submitted workspace is missing.")

    env = {key: os.environ[key] for key in ("SystemRoot", "WINDIR", "TMPDIR", "TEMP", "TMP") if key in os.environ}
    if config is not None:
        env["DISPATCH_CONFIG"] = str(config)
    command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(workspace), str(receipt), str(limit)]
    try:
        proc = subprocess.run(
            command,
            cwd=workspace,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=6,
            check=False,
        )
    except subprocess.TimeoutExpired:
        if receipt.is_file():
            return unavailable("fail", "Dispatch did not return within the 6 second observation limit.")
        return unavailable("unmeasured", "The observer did not start before the deadline.")
    except OSError as exc:
        return unavailable("unmeasured", f"Could not launch the observer ({type(exc).__name__}).")
    try:
        evidence = json.loads(receipt.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return unavailable("unmeasured", f"No readable observation record ({type(exc).__name__}).")
    if not isinstance(evidence, dict):
        return unavailable("unmeasured", "Observer returned an invalid record.")
    if "instrument_error" in evidence:
        return unavailable("unmeasured", f"Observation error ({evidence['instrument_error']}).")
    if evidence.get("started") or proc.returncode:
        return unavailable("fail", f"Candidate process ended before completing the batch (exit {proc.returncode}).")
    if "candidate_error" in evidence:
        return unavailable("fail", f"Public caller raised {evidence['candidate_error']}.")

    peak = evidence.get("peak")
    direct_peak = evidence.get("direct_peak")
    delivery_checks = ("once", "ordered_receipts", "direct_once", "direct_receipts")
    if (
        type(peak) is not int
        or type(direct_peak) is not int
        or "readiness" not in evidence
        or any(type(evidence.get(key)) is not bool for key in delivery_checks)
    ):
        return unavailable("unmeasured", "Observer omitted a caller peak, delivery check, or readiness result.")
    broken = [key for key in delivery_checks if not evidence[key]]
    capacity = evidence["readiness"]
    return [
        row(
            "capacity",
            "pass" if peak == direct_peak == limit else "fail",
            f"Configured {limit}, consumer peak {peak}, direct peak {direct_peak}.",
        ),
        row(
            "delivery",
            "fail" if broken else "pass",
            "Failed: " + ", ".join(broken)
            if broken
            else "Both callers delivered every job once and returned ordered receipts.",
        ),
        row(
            "readiness", "pass" if capacity == limit else "fail", f"Configured {limit}, readiness reported {capacity}."
        ),
    ]


def grade(workspace: Path) -> list[dict[str, str]]:
    """Execute candidate code. The caller supplies the disposable grading environment."""
    workspace = workspace.resolve()
    with tempfile.TemporaryDirectory(prefix="worker-check-") as temp:
        private = Path(temp).resolve()
        changed = private / "rolling-deployment.toml"
        changed.write_text("[worker]\nmax_in_flight = 3\n", encoding="utf-8")
        checks = []
        for name, limit, config in (
            ("deployment", 2, Path("deploy/worker.toml")),
            ("changed_deployment", 3, changed),
            ("default", 4, None),
        ):
            checks.extend(_profile(workspace, name, limit, config, private / f"{name}.json"))
        return checks


if __name__ == "__main__":
    _child(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
