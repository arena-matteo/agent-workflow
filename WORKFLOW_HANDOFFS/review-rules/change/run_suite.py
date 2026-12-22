"""Run the test files of the method, a few at a time, and write one JUnit file for `wf run-suite`.

Usage, from the project root: python WORKFLOW_HANDOFFS/review-rules/change/run_suite.py <output.xml>
Exit code 0 when every test passes. Each test file runs in its own process, so that files run together cannot touch each other.
"""
import os
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FOLDERS = ("skills/agent-workflow/tests", "skills/change-assurance")


class Recorder(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.rows = {}

    def startTest(self, test):
        super().startTest(test)
        self.rows[test.id()] = ("PASS", "")

    def _bad(self, test, text):
        self.rows[test.id()] = ("FAIL", text)

    def addError(self, test, err):
        super().addError(test, err)
        self._bad(test, self._exc_info_to_string(err, test))

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._bad(test, self._exc_info_to_string(err, test))

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._bad(test, self._exc_info_to_string(err, test))

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._bad(test, "unexpected success")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.rows[test.id()] = ("SKIP", reason)


def one(file, out):
    folder, name = os.path.split(file)
    sys.path.insert(0, os.path.abspath(folder))
    result = Recorder()
    unittest.defaultTestLoader.loadTestsFromName(name[:-3]).run(result)
    suite = ET.Element("testsuite", name=name[:-3])
    for test, (status, text) in result.rows.items():
        group, _, method = test.rpartition(".")
        case = ET.SubElement(suite, "testcase", classname=group, name=method)
        if status != "PASS":
            ET.SubElement(case, "failure" if status == "FAIL" else "skipped", message=text.strip().splitlines()[-1][:200] if text.strip() else "")
    ET.ElementTree(suite).write(out, encoding="utf-8")
    return 0 if result.rows and result.wasSuccessful() else 1


def main(out):
    files = sorted(path.as_posix() for folder in FOLDERS for path in Path(folder).glob("test_*.py"))
    parts = {file: "%s.%d.part" % (out, number) for number, file in enumerate(files)}

    def run(file):
        return file, subprocess.run([sys.executable, __file__, "--one", file, parts[file]], stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE, text=True)

    root, bad = ET.Element("testsuites"), []
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        for file, done in pool.map(run, files):
            if os.path.exists(parts[file]):
                root.append(ET.parse(parts[file]).getroot())
                os.remove(parts[file])
            else:
                print("%s did not finish: %s" % (file, done.stderr[-500:]))
            if done.returncode:
                bad.append(file)
    ET.ElementTree(root).write(out, encoding="utf-8")
    cases = list(root.iter("testcase"))
    for case in cases:
        if case.find("failure") is not None:
            print("FAIL %s.%s: %s" % (case.get("classname"), case.get("name"), case.find("failure").get("message")))
    print("suite: %s, %d files, %d tests, %d skipped" % (
        "FAILED (%s)" % ", ".join(bad) if bad else "OK", len(files), len(cases), sum(case.find("skipped") is not None for case in cases)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(one(*sys.argv[2:4]) if sys.argv[1] == "--one" else main(sys.argv[1]))
