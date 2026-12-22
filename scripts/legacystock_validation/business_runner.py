"""Cross-version recorder for external validation. No assertions are replaced."""
import argparse
import datetime
import hashlib
import io
import json
import os
import platform
import sqlite3
import sys
import time
import unittest


class RecordingResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        unittest.TextTestResult.__init__(self, *args, **kwargs)
        self.observations = []

    def startTest(self, test):
        self.case_started = time.time()
        unittest.TextTestResult.startTest(self, test)

    def record(self, test, status, error=None):
        row = {'test': test.id(), 'status': status, 'duration_seconds': time.time()-self.case_started}
        if error:
            row['detail'] = self._exc_info_to_string(error, test)
        self.observations.append(row)

    def addSuccess(self, test):
        self.record(test, 'passed')
        unittest.TextTestResult.addSuccess(self, test)

    def addFailure(self, test, err):
        self.record(test, 'failed', err)
        unittest.TextTestResult.addFailure(self, test, err)

    def addError(self, test, err):
        self.record(test, 'error', err)
        unittest.TextTestResult.addError(self, test, err)

    def addSkip(self, test, reason):
        self.record(test, 'skipped')
        self.observations[-1]['reason'] = reason
        unittest.TextTestResult.addSkip(self, test, reason)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root, output = os.path.abspath(args.root), os.path.abspath(args.output)
    if os.path.exists(output):
        raise RuntimeError('Choose a new output path; historical evidence is immutable')
    sys.path.insert(0, root)
    clock = time.time()
    source_hashes = {}
    for directory, _, files in os.walk(root):
        for name in files:
            if name.endswith(('.py', '.sql')) or name == 'demo.json':
                filename = os.path.join(directory, name)
                with open(filename, 'rb') as source:
                    source_hashes[os.path.relpath(filename, root).replace('\\', '/')] = hashlib.sha256(source.read()).hexdigest()
    suite = unittest.defaultTestLoader.discover(os.path.join(root, 'tests'), pattern='test_*.py', top_level_dir=root)
    # TextIO is required by unittest on Python 3; no application IO is intercepted.
    log_stream = open(output+'.log', 'wb') if sys.version_info[0]==2 else io.open(output+'.log', 'w', encoding='utf-8')
    with log_stream as log:
        result = unittest.TextTestRunner(stream=log, verbosity=2, resultclass=RecordingResult).run(suite)
    report = {'python_version': platform.python_version(), 'interpreter': sys.executable,
              'sqlite_version': sqlite3.sqlite_version, 'finished_at_utc': datetime.datetime.utcnow().isoformat()+'Z',
              'duration_seconds': time.time()-clock, 'tests_run': result.testsRun,
              'passed': sum(row['status']=='passed' for row in result.observations),
              'failures': len(result.failures), 'errors': len(result.errors), 'skipped': len(result.skipped),
              'successful': result.wasSuccessful(), 'observations': result.observations, 'source_sha256': source_hashes,
              'validation_origin': 'external_operator_authorized; not autonomous LegacyPilot runner'}
    with io.open(output, 'w', encoding='utf-8') as target:
        encoded=json.dumps(report, ensure_ascii=False, indent=2)
        if sys.version_info[0]==2 and isinstance(encoded,str):
            encoded=encoded.decode('utf-8')
        target.write(encoded)
    print(json.dumps({key: report[key] for key in ('python_version','tests_run','passed','failures','errors','skipped','duration_seconds')}))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main())
