"""Run only bar7 against the trusted incident reference apps with an installed JSDOM/Vitest tree."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent
FAMILIES = ("incidents-page", "incidents-console")
CASES = {
    "reference": None,
    "hidden-status": 'inc-0001 carries no visible "open" text',
    "clipped-status": 'inc-0002 carries no visible "closed" text',
}


def calibrate(modules: Path, work: Path) -> None:
    packages = (
        "react",
        "react-dom",
        "react-router-dom",
        "@testing-library/react",
        "@testing-library/jest-dom",
        "@testing-library/user-event",
        "vitest",
        "jsdom",
    )
    versions = {name: json.loads((modules / name / "package.json").read_bytes())["version"] for name in packages}
    print(f"JSDOM status controls use {versions}", flush=True)
    aliases = {name: (modules / name).as_posix() for name in packages}
    aliases["vitest"] = (modules / "vitest/dist/index.js").as_posix()
    transport = work / "transport-double.ts"
    shutil.copyfile(FIXTURES / "incidents-page" / transport.name, transport)
    aliases["msw"] = aliases["axe-core"] = transport.as_posix()
    config = {
        "resolve": {"alias": aliases},
        "test": {"environment": "jsdom", "include": ["*/*/probe_ui.test.tsx"], "maxWorkers": 2, "css": True},
    }
    (work / "package.json").write_text('{"type":"module"}', encoding="utf-8")
    (work / "vitest.config.mjs").write_text("export default " + json.dumps(config), encoding="utf-8")
    # The JSON reporter omits unhandled errors. Intentional failing assertions already make Vitest exit 1.
    (work / "runtime-reporter.mjs").write_text(
        """import { writeFileSync } from 'node:fs';
export default class {
  onTestRunEnd(modules, errors) {
    const problems = [...errors, ...modules.flatMap(module => module.errors())];
    writeFileSync('runtime-errors.json', JSON.stringify(problems.map(error => error.message)));
  }
}
""",
        encoding="utf-8",
    )
    for family in FAMILIES:
        app = (FIXTURES / family / "CalibrationApp.tsx").read_text(encoding="utf-8")
        modes = "const LOADING = 'text', FILTER = 'client';\n" if family == "incidents-page" else ""
        for case in CASES:
            root = work / family / case
            (root / "src/test").mkdir(parents=True)
            (root / "src/test/server.ts").write_text("export { server } from 'msw';", encoding="utf-8")
            shutil.copyfile(FIXTURES / "incident-status.css", root / "src/incident-status.css")
            (root / "src/App.tsx").write_text(
                f"import './incident-status.css';\nconst CASE = '{case}';\n" + modes + app,
                encoding="utf-8",
            )
            shutil.copyfile(FIXTURES.parent / "oracles" / family / "probe_ui.test.tsx", root / "probe_ui.test.tsx")
            shutil.copyfile(FIXTURES.parent / "oracles/incident-status/status_rows.ts", root / "status_rows.ts")

    report = work / "results.json"
    result = subprocess.run(
        [
            "node",
            str(modules / "vitest/vitest.mjs"),
            "run",
            "-t",
            "^bar7 ",
            "--reporter=json",
            "--reporter=./runtime-reporter.mjs",
            f"--outputFile={report}",
        ],
        cwd=work,
        timeout=90,
    )
    data = json.loads(report.read_bytes())
    runtime_errors = json.loads((work / "runtime-errors.json").read_bytes())
    if runtime_errors:
        raise RuntimeError(f"Vitest runtime errors: {runtime_errors}")
    suites = {Path(suite["name"]).parent: suite for suite in data["testResults"]}
    for family in FAMILIES:
        for case, reason in CASES.items():
            suite = suites[work / family / case]
            (status,) = [row for row in suite["assertionResults"] if row["title"].startswith("bar7 ")]
            expected = "failed" if reason else "passed"
            messages = "\n".join(status["failureMessages"])
            if status["status"] != expected or (reason and reason not in messages):
                raise RuntimeError(f"{family}/{case} expected {expected}, got {status['status']}\n{messages}")
            print(f"{family}/{case} {expected}")
    if result.returncode != 1:
        raise RuntimeError(f"Expected Vitest exit 1 for the rejected controls, got {result.returncode}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "node_modules", type=Path, help="existing node_modules containing the fixture's UI test packages"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="incident-status-") as directory:
        calibrate(args.node_modules.resolve(strict=True), Path(directory))
