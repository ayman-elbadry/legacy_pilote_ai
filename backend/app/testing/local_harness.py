"""Trusted unittest harness for audited fixture snapshots only, Python 2.7 and 3 compatible."""

from __future__ import print_function

import json
import os
import sys
import unittest


def identifiers(suite):
    result = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            result.extend(identifiers(item))
        else:
            result.append(item.id())
    return sorted(result)


def main():
    workspace = os.path.abspath(sys.argv[1])
    os.chdir(workspace)
    sys.path.insert(0, workspace)
    if len(sys.argv) > 2:
        names = [path[:-3].replace("/", ".") for path in json.loads(sys.argv[2])]
        suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    else:
        suite = unittest.defaultTestLoader.discover(workspace, pattern="test*.py", top_level_dir=workspace)
    names = identifiers(suite)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(
        "LEGACYPILOT_RESULT="
        + json.dumps(
            {
                "tests_run": result.testsRun,
                "failures": len(result.failures),
                "errors": len(result.errors),
                "skipped": len(result.skipped),
                "test_ids": names,
                "failed_test_ids": sorted(test.id() for test, details in result.failures),
                "error_test_ids": sorted(test.id() for test, details in result.errors),
            }
        )
    )
    return 0 if result.wasSuccessful() and result.testsRun else 1


if __name__ == "__main__":
    sys.exit(main())
