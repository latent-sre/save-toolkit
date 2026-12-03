import platform
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SANDBOX_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SANDBOX_ROOT))

from interop_sandbox import dependency_probe


EXPECTED_DISTRIBUTIONS = dependency_probe.EXPECTED_DISTRIBUTIONS
PYTHON = platform.python_version()
TRANSPORT_PACKAGES = {"fastapi", "httpx", "sse-starlette", "uvicorn"}


class DependencyProbeTests(unittest.TestCase):
    def test_runtime_dependencies_match_the_framework_transport_and_version_check_packages(self) -> None:
        pins = dependency_probe.pinned_requirements(SANDBOX_ROOT / "requirements.txt")

        self.assertEqual(set(pins), set(dependency_probe.PROBED_DISTRIBUTIONS) | TRANSPORT_PACKAGES | {"packaging"})

    def test_transport_pins_allow_concrete_prereleases_and_reject_ranges(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "requirements.txt"
            path.write_text("httpx==0.29.0rc1\nAgent_Framework_A2A==1.0.0b261112\n", encoding="utf-8")
            self.assertEqual(dependency_probe.pinned_requirements(path), {
                "httpx": "0.29.0rc1", "agent-framework-a2a": "1.0.0b261112",
            })
            path.write_text("a2a-sdk==1.3.1\nA2A_SDK==1.3.1\n", encoding="utf-8")
            self.assertEqual(dependency_probe.pinned_requirements(path), {"a2a-sdk": "1.3.1"})
            path.write_text("a2a-sdk==1.3.1\nA2A_SDK==1.3.2\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "conflicting sandbox pins for a2a-sdk"):
                dependency_probe.pinned_requirements(path)
            for specifier in ("==0.29.*", "==0.29.0,!=0.29.1", ">=0.29.0"):
                with self.subTest(specifier=specifier):
                    path.write_text(f"httpx{specifier}\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "exact pin"):
                        dependency_probe.pinned_requirements(path)

    def test_probe_detects_installed_transport_version_drift(self) -> None:
        installed = dependency_probe.pinned_requirements()
        with (
            patch.object(dependency_probe, "_instantiate_surfaces"),
            patch.object(dependency_probe.metadata, "version", side_effect=installed.__getitem__),
            patch.dict(dependency_probe.os.environ, {"PYTHON_VERSION": PYTHON}),
        ):
            self.assertEqual(dependency_probe.build_report(), dependency_probe.expected_report(PYTHON))
            with patch.dict(dependency_probe._DIRECT_PINS, {"httpx": "v0.29.0RC1"}):
                installed["httpx"] = "0.29.0rc1"
                self.assertEqual(dependency_probe.build_report(), dependency_probe.expected_report(PYTHON))
            installed["httpx"] = "0.0.0"
            with self.assertRaisesRegex(ValueError, "httpx"):
                dependency_probe.build_report()

    def test_report_contract_accepts_exact_expected_shape(self) -> None:
        report = {
            "distributions": EXPECTED_DISTRIBUTIONS.copy(),
            "probe_version": "autogen-a2a-dependency-probe/v1",
            "python": PYTHON,
            "surfaces": {
                "a2a_v1_models": "constructed",
                "agent_framework_a2a": "constructed",
                "agent_framework_workflow": "constructed",
                "autogen_graphflow": "constructed",
            },
        }

        self.assertEqual(dependency_probe.validate_report(report, PYTHON), report)

    def test_report_contract_rejects_a_missing_distribution_version(self) -> None:
        report = dependency_probe.expected_report(PYTHON)
        del report["distributions"]["a2a-sdk"]

        with self.assertRaisesRegex(ValueError, "distributions"):
            dependency_probe.validate_report(report, PYTHON)

    def test_report_contract_rejects_an_interpreter_other_than_the_base_image(self) -> None:
        report = dependency_probe.expected_report(PYTHON)

        with self.assertRaisesRegex(ValueError, "Python version"):
            dependency_probe.validate_report(report, PYTHON + ".1")

    def test_report_contract_rejects_an_unexpected_top_level_key(self) -> None:
        report = dependency_probe.expected_report(PYTHON)
        report["unexpected"] = "not closed"

        with self.assertRaisesRegex(ValueError, "top-level"):
            dependency_probe.validate_report(report, PYTHON)


if __name__ == "__main__":
    unittest.main()
