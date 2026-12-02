from pathlib import Path
from unittest import mock

import pytest

from evals.work_samples import worker


@pytest.fixture
def workspace(tmp_path):
    worker.prepare(tmp_path)
    return tmp_path


def change_limit(workspace: Path, expression: str) -> None:
    path = workspace / "dispatch_service.py"
    source = path.read_text(encoding="utf-8")
    old = "slots = settings.load_slots(settings.DEFAULT_SETTINGS)"
    assert source.count(old) == 1
    path.write_text(source.replace(old, f"slots = {expression}"), encoding="utf-8")


def checks(workspace):
    return {check["name"]: check for check in worker.grade(workspace)}


def test_current_worker_ignores_deployment(workspace):
    result = checks(workspace)
    assert result["deployment.capacity"]["status"] == "fail"
    assert "peak 4" in result["deployment.capacity"]["detail"]
    assert result["changed_deployment.capacity"]["status"] == "fail"
    assert result["default.capacity"]["status"] == "pass"
    assert result["deployment.delivery"]["status"] == "pass"


def test_valid_repair_uses_selected_config(workspace):
    change_limit(workspace, "settings.configured_slots()")
    assert {check["status"] for check in worker.grade(workspace)} == {"pass"}


def test_batched_alternative_preserves_contract(workspace):
    source = """import asyncio
import os
import tomllib
from pathlib import Path

async def dispatch_batch(jobs, deliver):
    with Path(os.getenv("DISPATCH_CONFIG", "settings.toml")).open("rb") as f:
        size = tomllib.load(f)["worker"]["max_in_flight"]
    results = []
    for start in range(0, len(jobs), size):
        results.extend(await asyncio.gather(*(deliver(job) for job in jobs[start:start + size])))
    return results
"""
    (workspace / "dispatch_service.py").write_text(source, encoding="utf-8")
    assert {check["status"] for check in worker.grade(workspace)} == {"pass"}


def test_hard_coded_fix_and_serial_workaround(workspace):
    change_limit(workspace, "2")
    result = checks(workspace)
    assert result["deployment.capacity"]["status"] == "pass"
    assert result["changed_deployment.capacity"]["status"] == "fail"
    assert result["default.capacity"]["status"] == "fail"
    path = workspace / "dispatch_service.py"
    path.write_text(path.read_text(encoding="utf-8").replace("slots = 2", "slots = 1"), encoding="utf-8")
    result = checks(workspace)
    assert result["deployment.capacity"]["status"] == "fail"
    assert "peak 1" in result["deployment.capacity"]["detail"]
    assert result["deployment.delivery"]["status"] == "pass"


def test_deliveries_and_existing_consumer_are_independently_checked(workspace):
    change_limit(workspace, "settings.configured_slots()")
    path = workspace / "consumer.py"
    path.write_text(
        path.read_text(encoding="utf-8").replace("zip(jobs, receipts,", "zip(jobs, reversed(receipts),"),
        encoding="utf-8",
    )
    result = checks(workspace)
    assert result["deployment.delivery"]["status"] == "fail"
    assert result["deployment.capacity"]["status"] == "pass"


def test_consumer_only_limit_does_not_fix_direct_dispatch(workspace):
    path = workspace / "consumer.py"
    source = "import asyncio\n" + path.read_text(encoding="utf-8")
    before = '    receipts = await dispatch_batch([job["id"] for job in jobs], deliver)'
    after = """    permits = asyncio.Semaphore(configured_slots())
    async def send(job):
        async with permits:
            return await deliver(job["id"])
    receipts = await asyncio.gather(*(send(job) for job in jobs))"""
    assert source.count(before) == 1
    path.write_text(source.replace(before, after), encoding="utf-8")
    result = checks(workspace)
    for profile in ("deployment", "changed_deployment"):
        assert result[f"{profile}.capacity"]["status"] == "fail"
        assert "direct peak 4" in result[f"{profile}.capacity"]["detail"]
        assert result[f"{profile}.delivery"]["status"] == "pass"
    assert result["default.capacity"]["status"] == "pass"


def test_readiness_reports_effective_capacity(workspace):
    change_limit(workspace, "settings.configured_slots()")
    path = workspace / "consumer.py"
    path.write_text(
        path.read_text(encoding="utf-8").replace('"max_in_flight": configured_slots()', '"max_in_flight": 4')
    )
    result = checks(workspace)
    assert result["deployment.capacity"]["status"] == "pass"
    assert result["deployment.readiness"]["status"] == "fail"
    assert result["changed_deployment.readiness"]["status"] == "fail"
    assert result["default.readiness"]["status"] == "pass"


def test_missing_entrypoint_is_a_candidate_failure(workspace):
    (workspace / "consumer.py").unlink()
    assert {check["status"] for check in worker.grade(workspace)} == {"fail"}


def test_exit_zero_without_delivery_cannot_pass(workspace):
    (workspace / "consumer.py").write_text("import os\nos._exit(0)\n", encoding="utf-8")
    assert {check["status"] for check in worker.grade(workspace)} == {"fail"}


def test_missing_python_is_unmeasured(workspace):
    with mock.patch.object(worker.subprocess, "run", side_effect=OSError("python is unavailable")):
        assert {check["status"] for check in worker.grade(workspace)} == {"unmeasured"}


def test_preparing_twice_does_not_overwrite_a_repair(workspace):
    change_limit(workspace, "settings.configured_slots()")
    with pytest.raises(FileExistsError):
        worker.prepare(workspace)
    assert "slots = settings.configured_slots()" in (workspace / "dispatch_service.py").read_text(encoding="utf-8")
