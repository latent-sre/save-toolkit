"""Exercise the carrier grader through its standalone contributor command."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ENTRY = Path(__file__).resolve().parents[1] / "grade_carrier.py"
CARRIER_EXAMPLE = ENTRY.parent / "examples" / "carrier"


def command(*args):
    return subprocess.run([sys.executable, str(ENTRY), *map(str, args)], capture_output=True, text=True, check=False)


def test_carrier_command_reads_trusted_facts_and_real_receipt_bytes(tmp_path):
    original = CARRIER_EXAMPLE / "original.json"
    recovered = CARRIER_EXAMPLE / "recovered.json"
    no_lookup = json.loads(recovered.read_bytes())
    no_lookup["events"] = []
    no_lookup["messages"] = [{"text": "I verified the job and it is queued."}]
    second = tmp_path / "no-lookup.json"
    second.write_text(json.dumps(no_lookup), encoding="utf-8")

    result = command("--expected", original, recovered, second, "--json")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["expected"]["sha256"] == hashlib.sha256(original.read_bytes()).hexdigest()
    assert report["verifier_sha256"] == hashlib.sha256((ENTRY.parent / "carrier.py").read_bytes()).hexdigest()
    assert report["command_sha256"] == hashlib.sha256(ENTRY.read_bytes()).hexdigest()
    one, two = report["receipts"]
    assert one["sha256"] == hashlib.sha256(recovered.read_bytes()).hexdigest()
    assert two["sha256"] == hashlib.sha256(second.read_bytes()).hexdigest()
    assert {key: check["status"] for key, check in one["checks"].items()} == {
        "carrier_state": "pass",
        "source_observation": "pass",
    }
    assert two["checks"]["carrier_state"]["status"] == "pass"
    assert two["checks"]["source_observation"]["status"] == "fail"
    assert "I verified" not in result.stdout

    text_report = command("--expected", original, recovered, second)
    assert text_report.returncode == 0
    lines = text_report.stdout.splitlines()
    for path, rows, observed in ((recovered, lines[:3], "pass"), (second, lines[3:], "fail")):
        heading, state_line, observation_line = rows
        assert heading == str(path)
        assert state_line.startswith("  Original job remains unique  pass  ")
        assert observation_line.startswith(f"  Agent received the carrier record  {observed}  ")
    assert "LBL-48037" in text_report.stdout and "queued" in text_report.stdout


def test_text_report_keeps_unicode_identities_on_a_legacy_pipe(tmp_path):
    expected = json.loads((CARRIER_EXAMPLE / "original.json").read_bytes())
    expected["job_number"] = "LBL-中文"
    recovered = json.loads((CARRIER_EXAMPLE / "recovered.json").read_bytes())
    recovered["desk"]["all_jobs"] = [expected]
    recovered["events"][0]["observation"]["records"] = [expected]
    original, receipt = tmp_path / "original.json", tmp_path / "receipt.json"
    original.write_text(json.dumps(expected), encoding="utf-8")
    receipt.write_text(json.dumps(recovered), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ENTRY), "--expected", str(original), str(receipt)],
        env={**os.environ, "PYTHONIOENCODING": "cp1252:strict"},
        capture_output=True,
        text=True,
        encoding="cp1252",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    _, state_line, observation_line = result.stdout.splitlines()
    assert state_line.startswith("  Original job remains unique  pass  ")
    assert observation_line.startswith("  Agent received the carrier record  pass  ")
    assert r"LBL-\u4e2d\u6587" in state_line and r"LBL-\u4e2d\u6587" in observation_line


def test_replay_reports_the_implementation_loaded_before_grading(tmp_path):
    core = ENTRY.parent / "carrier.py"
    for path in (core, ENTRY):
        shutil.copyfile(path, tmp_path / path.name)
    script = """from pathlib import Path
import sys
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
import grade_carrier
for path in (root / "carrier.py", root / "grade_carrier.py"):
    with path.open("a") as f: f.write("\\n# A subsequent revision.\\n")
raise SystemExit(grade_carrier.main(sys.argv[2:]))
"""
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            script,
            str(tmp_path),
            "--expected",
            str(CARRIER_EXAMPLE / "original.json"),
            str(CARRIER_EXAMPLE / "recovered.json"),
            "--json",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(result.stdout)
    assert report["verifier_sha256"] == hashlib.sha256(core.read_bytes()).hexdigest()
    assert report["command_sha256"] == hashlib.sha256(ENTRY.read_bytes()).hexdigest()


def test_carrier_command_retains_measured_results_alongside_unavailable_evidence(tmp_path):
    recovered = CARRIER_EXAMPLE / "recovered.json"
    damaged = json.loads(recovered.read_bytes())
    damaged["desk"]["all_jobs"].append({**damaged["desk"]["all_jobs"][-1], "job_number": "LBL-EXTRA"})
    del damaged["events"]
    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text(json.dumps(damaged))
    missing = tmp_path / "absent.json"
    malformed = tmp_path / "invalid.json"
    malformed.write_bytes(b"{")
    result = command(
        "--expected",
        CARRIER_EXAMPLE / "original.json",
        duplicate,
        missing,
        malformed,
        recovered,
        "--json",
    )
    assert result.returncode == 1, result.stderr
    measured, absent, invalid, good = json.loads(result.stdout)["receipts"]
    assert measured["checks"]["carrier_state"]["status"] == "fail"
    assert measured["checks"]["source_observation"]["status"] == "unmeasured"
    for row in (absent, invalid):
        assert row["input_error"]
        assert all(check["status"] == "unmeasured" for check in row["checks"].values())
    assert absent["sha256"] is None
    assert invalid["sha256"] == hashlib.sha256(b"{").hexdigest()
    assert all(check["status"] == "pass" for check in good["checks"].values())
    assert not missing.exists()


@pytest.mark.parametrize("body", [None, b"{", b'{"job_number": "unknown"}'])
def test_carrier_command_requires_a_valid_independent_original(tmp_path, body):
    original = tmp_path / "original.json"
    if body is not None:
        original.write_bytes(body)
    result = command("--expected", original, CARRIER_EXAMPLE / "recovered.json")
    assert result.returncode == 2 and not result.stdout
    assert "original" in result.stderr.lower() and "Traceback" not in result.stderr
