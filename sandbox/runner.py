"""Trusted test harness, compatible with Python 2.7 and 3; executed ONLY in Docker."""
from __future__ import print_function

import json
import os
import sys
import unittest

os.chdir('/workspace')
sys.path.insert(0, '/workspace')


def test_ids(suite):
    found = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            found.extend(test_ids(item))
        else:
            found.append(item.id())
    return sorted(found)


try:
    suite = unittest.defaultTestLoader.discover('/workspace', pattern='test*.py')
    identifiers = test_ids(suite)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print('LEGACYPILOT_RESULT=' + json.dumps({
        'tests_run': result.testsRun, 'failures': len(result.failures),
        'errors': len(result.errors), 'skipped': len(result.skipped), 'test_ids': identifiers
    }))
    sys.exit(0 if result.wasSuccessful() and result.testsRun else 1)
except Exception as exc:
    print('LEGACYPILOT_ERROR=' + str(exc))
    sys.exit(2)
