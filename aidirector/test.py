"""Run selected unittest suites in this checkout."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from .local import ROOT, settings

ENV = dict(LDN_SOURCE='ldn_source', LDN_TEST_ROOT='ldn_root', PAIRS_TEST_PLAN='plan',
           RENDER_TEST_CONFIG='render_config', RENDER_TEST_NAMES='names',
           DIAG_TEST_CONFIG='diagnostic', REVIEW_TEST_FFMPEG='ffmpeg', REVIEW_TEST_FONT='font')
GROUPS = ('unit', 'official', 'ldn', 'pairs', 'blender', 'media')


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def run(groups, directory):
    suites = {key: [] for key in GROUPS}
    loader = unittest.TestLoader()
    for case in cases(loader.discover(str(directory))):
        method = getattr(case, case._testMethodName)
        suites[getattr(method, 'integration', 'unit')].append(case)
    failed = bool(loader.errors)
    for error in loader.errors:
        print(error, file=sys.stderr)
    for group in groups:
        tests = suites[group]
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(tests))
        passed = result.testsRun - sum(map(len, (result.failures, result.errors, result.skipped,
                                                 result.unexpectedSuccesses, result.expectedFailures)))
        print(group, 'discovered', len(tests), 'passed', passed, 'failed',
              len(result.errors) + len(result.failures), 'skipped', len(result.skipped), flush=True)
        failed |= not tests or not result.wasSuccessful() or bool(result.skipped and group != 'unit')
    return int(failed)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config')
    p.add_argument('--suite', nargs='+', choices=GROUPS, default=['unit'])
    a = p.parse_args(argv)
    try:
        local = settings(a.config)
        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONUTF8='1')
        for key, field in ENV.items():
            if field in local:
                env['AIDIRECTOR_' + key] = str(local[field])
        if 'nltk' in local:
            env['STRATA_NLTK_DATA'] = str(local['nltk'])
        parent = ROOT / '.local' / 'tests'
        parent.mkdir(exist_ok=True, parents=True)
        folder = Path(tempfile.mkdtemp(dir=parent))
        env.update(TEMP=str(folder), TMP=str(folder), TMPDIR=str(folder))
        log = folder / 'tests.log'
        print('log', log, flush=True)
        cmd = [local.get('python', sys.executable), '-m', 'aidirector.test', *a.suite]
        with log.open('w', encoding='utf8', buffering=1) as stream:
            with subprocess.Popen(cmd, env=env, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, encoding='utf8', errors='replace') as proc:
                for line in proc.stdout:
                    stream.write(line)
                    print(line, end='')
                return proc.wait()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'error': str(exc)}))
        return 1


if __name__ == '__main__':
    print('checkout', ROOT, 'python', sys.executable, flush=True)
    sys.exit(run(sys.argv[1:], ROOT / 'tests'))
