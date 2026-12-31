"""Regenerate the list of passing unit tests and compare it with the public receipt."""
import hashlib
import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Seen(unittest.TextTestResult):
    def __init__(self, *args):
        super().__init__(*args)
        self.passed = []

    def addSuccess(self, test):
        self.passed.append(test.id())
        super().addSuccess(test)


def check():
    suite = unittest.defaultTestLoader.loadTestsFromName("test_contract")
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, resultclass=Seen).run(suite)
    if not result.wasSuccessful() or len(result.passed) != result.testsRun or not result.testsRun:
        raise AssertionError(log.getvalue())
    name = json.loads((ROOT / "example.json").read_text("utf-8"))["contract"]
    files = [name + ".py", "test_contract.py", "local_demo.py", "example.json", "check_tests.py"]
    return {"contract": name, "scope": "Local unit tests with deterministic model fixtures",
            "sha256": {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in files},
            "tests": sorted(result.passed), "passed": result.testsRun, "failures": 0, "skips": 0}


if __name__ == "__main__":
    record = check()
    if sys.argv[1:] == ["--print"]:
        print(json.dumps(record, sort_keys=True, indent=2))
    else:
        expected = json.loads((ROOT / "evidence/unit-tests.json").read_text("utf-8"))
        if record != expected:
            raise SystemExit("Unit report changed")
        print(record["contract"], record["passed"], "unit tests passed and matched")
