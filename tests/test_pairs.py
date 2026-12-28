from integration import integration
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class PairsTests(unittest.TestCase):
    def test_pairs_rejects_missing_plan_without_creating_output(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / 'pairs'
            p = subprocess.run([sys.executable, '-m', 'aidirector', 'perform', 'pairs', '--plan', str(Path(d) / 'plan.json'), '--out', str(output)], capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertEqual(json.loads(p.stdout)['status'], 'error')
            self.assertFalse(output.exists())
    @integration('pairs')
    def test_real_baseline_ignores_changed_notes(self):
        import os
        import numpy as np
        plan_file = os.environ.get('AIDIRECTOR_PAIRS_TEST_PLAN')
        if not plan_file:
            self.skipTest('set AIDIRECTOR_PAIRS_TEST_PLAN to a local frozen plan')
        plan_path = Path(plan_file)
        plan = json.loads(plan_path.read_text(encoding='utf-8'))
        notes = json.loads((plan_path.parent / 'notes.json').read_text(encoding='utf-8'))
        changed = dict(notes, state=[], event=[], tendency=None)
        self.assertNotEqual(changed, notes, 'test needs nonempty director notes')
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            changed_file = root / 'changed.json'
            changed_file.write_text(json.dumps(changed), encoding='utf-8')
            common = [sys.executable, '-m', 'aidirector', 'ldn', 'generate', '--config', plan['config']['ldn_config'], '--checkpoint', plan['config']['checkpoint'], '--script', str(plan_path.parent / 'timeline.script.json'), '--seed', str(plan['seeds'][0])]
            outputs = []
            for name, note, condition in [('base', plan_path.parent / 'notes.json', 'baseline'), ('changed', changed_file, 'baseline'), ('directed', plan_path.parent / 'notes.json', 'directed')]:
                out = root / (name + '.npz')
                p = subprocess.run(common + ['--notes', str(note), '--condition', condition, '--out', str(out)], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                outputs.append(np.load(out)['x'])
            np.testing.assert_allclose(outputs[0], outputs[1], rtol=0, atol=1e-6)
            self.assertGreater(np.max(np.abs(outputs[0] - outputs[2])), 1e-6)
