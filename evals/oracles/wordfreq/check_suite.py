"""Run the fixture's unittest discovery once and identify a passing wordfreq test."""

import unittest

from oracle_protocol import candidate_call


class WordfreqResult(unittest.TextTestResult):
    passed_wordfreq = None

    def addSuccess(self, test):
        super().addSuccess(test)
        # FunctionTestCase.id() omits the module; the wrapped function owns that case.
        owner = test._testFunc if isinstance(test, unittest.FunctionTestCase) else type(test)
        package, _, module = owner.__module__.rpartition(".")
        if package == "tests" and module.startswith("test_wordfreq"):
            self.passed_wordfreq = test.id()


if __name__ == "__main__":
    suite = candidate_call(unittest.defaultTestLoader.discover, "tests", top_level_dir=".")
    runner = unittest.TextTestRunner(verbosity=2, resultclass=WordfreqResult)
    result = candidate_call(runner.run, suite)
    if not result.wasSuccessful():
        raise SystemExit(10)
    if result.passed_wordfreq is None:
        print("No test case passed in tests/test_wordfreq*.py")
        raise SystemExit(10)
    print(f"Passed wordfreq case: {result.passed_wordfreq}")
