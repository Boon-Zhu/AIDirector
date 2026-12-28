import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from aidirector.perform import digest, write
from aidirector.validation import audit, main, SPLITS, COVERAGE


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.file = root / 'manifest.json'
        self.lock = root / 'lock.json'
        self.protocol = root / 'protocol.json'
        self.protocol.write_bytes(Path('docs/guides/protocol.example.json').read_bytes())
        self.rows = []
        for split in SPLITS:
            sample = dict(id=split, origin=split, split=split, kind='performance',
                          seen=split != 'holdout', covers=sorted(COVERAGE))
            for key in ('original', 'motion', 'audio'):
                file = root / (key + split)
                file.write_text(key + split)
                sample[key] = dict(path=file.name, sha256=digest(file))
            self.rows.append(sample)
        write(self.file, dict(samples=self.rows))

    def command(self, action):
        with contextlib.redirect_stdout(io.StringIO()):
            return main([action, '--manifest', str(self.file), '--protocol', str(self.protocol),
                         '--lock', str(self.lock)])

    def test_derived_copy_cannot_be_held_out(self):
        self.rows[-1]['original'] = self.rows[0]['original']
        self.rows[-1]['seen'] = True
        write(self.file, dict(samples=self.rows))
        self.assertEqual(len(audit(self.file)['errors']), 2)
        self.assertEqual(self.command('freeze'), 1)
        self.assertFalse(self.lock.exists())

    def test_synthetic_does_not_fill_real_gaps(self):
        self.rows[0]['kind'] = 'synthetic'
        write(self.file, dict(samples=self.rows))
        self.assertEqual(audit(self.file)['missing'], ['tuning'])
        self.assertIn('smile', audit(self.file)['gaps']['tuning'])

    def test_lock_and_input_tampering(self):
        self.assertEqual(self.command('freeze'), 0)
        self.assertEqual(self.command('verify'), 0)
        self.assertEqual(self.command('freeze'), 1)
        (self.file.parent / 'motionholdout').write_bytes(b'changed')
        self.assertEqual(self.command('verify'), 1)
        self.assertIn('motion hash mismatch', audit(self.file)['errors'][0])

    def test_protocol_change_and_confounded_trial(self):
        self.assertEqual(self.command('freeze'), 0)
        protocol = json.loads(self.protocol.read_bytes())
        protocol['metrics'][0]['thresholds'] = [0.003]
        write(self.protocol, protocol)
        self.assertEqual(self.command('verify'), 1)
        protocol['trial']['gain'] = 1.2
        write(self.protocol, protocol)
        self.lock = self.lock.with_name('revised.json')
        self.assertEqual(self.command('freeze'), 1)
