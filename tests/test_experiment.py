"""Exercise matrix planning, recovery and blind export without private assets."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from aidirector import experiment as ex
from aidirector.perform import digest, source_digest, write


class Experiments(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.inputs = self.base / 'inputs'
        self.inputs.mkdir()
        self.spec = self.base / 'spec.toml'
        self.root = self.base / 'experiment'
        strata = self.inputs / 'strata'
        strata.mkdir()
        (strata / 'generate.py').write_text('# fixture')
        self.config = {'ldn_source': str(self.inputs)}
        for key in ['ldn_config', 'checkpoint', 'render_config', 'names']:
            path = self.inputs / key
            if key not in ('names', 'render_config'):
                path.write_text(key)
            self.config[key] = str(path)
        (self.inputs / 'scene.blend').write_bytes(b'scene')
        Path(self.config['render_config']).write_text("[render]\nscene='scene.blend'\n")
        write(Path(self.config['names']), dict(names=['_neutral'] + [str(i) for i in range(51)], hz=30))
        for f in ('notes.json', 'timeline.script.json', 'timeline.wav'):
            (self.inputs / f).write_text(f)
        write(self.inputs / 'timeline.json', dict(hz=30, n_frames=5))
        self.plan = dict(version=1, config=self.config, seeds=[17, 23, 42],
                         ldn_source_sha256=source_digest(self.inputs),
                         files_sha256={f.name: digest(f) for f in self.inputs.iterdir() if f.is_file()},
                         external_sha256={})
        write(self.inputs / 'plan.json', self.plan)
        self.source = """[[source]]
name='take'
plan='inputs/plan.json'
seed=17
condition='directed'
"""
        self.variants = """[[variant]]
name='original'
finish='raw'
[[variant]]
name='enhanced'
finish='vrm-v3'
brow_gain=1.3
squint_gain=1.6
"""
        self.spec.write_text(self.source + self.variants)

    def generate(self, folder, inputs, config, seed, condition):
        path = folder / 'motion.npz'
        np.savez(path, x=np.zeros((5, 63)))
        write(folder / 'motion.npz.json', dict(status='ok', seed=seed, condition=condition,
              frames=5, channels=63, output_sha256=digest(path),
              notes_sha256=digest(inputs / 'notes.json'), script_sha256=digest(inputs / 'timeline.script.json'),
              checkpoint_sha256=digest(config['checkpoint']), config_sha256=digest(config['ldn_config']),
              source_sha256=self.plan['ldn_source_sha256']))

    def invoke(self, folder, stage, command):
        def arg(key):
            return command[command.index('--' + key) + 1]
        out = Path(arg('out'))
        if stage == 'visemes':
            write(out, ['sil'] * 5)
            return
        self.assertEqual(stage, 'render')
        out.mkdir()
        finish = 'raw'
        if '--stabilize' in command:
            self.assertIn('--smooth-brows', command)
            self.assertEqual((arg('brow-gain'), arg('squint-gain')), ('1.3', '1.6'))
            finish = 'vrm-v3'
        write(out / 'input.json', {})
        hashes = dict(motion=digest(arg('motion')), names=digest(arg('names')),
                      scene=digest(self.inputs / 'scene.blend'))
        if finish != 'raw':
            hashes.update(visemes=digest(arg('visemes')), audio=digest(arg('audio')))
        write(out / 'report.json', dict(frames=5, fps=30, finish=finish,
              input_sha256=hashes, expression_gain=dict(brow=1.3, squint=1.6) if finish != 'raw' else {}))
        (out / 'performance.mp4').write_bytes(b'silent')

    def test_shared_motion_recovery_and_export(self):
        ex.freeze(self.spec, self.root)
        with patch.object(ex.perform, 'generate_motion', side_effect=self.generate) as generate, \
                patch.object(ex, 'invoke', side_effect=self.invoke), \
                patch.object(ex.perform, 'mux', side_effect=lambda d, *_: (d / 'performance.mp4').write_bytes(b'av')) as mux:
            result = ex.process(self.root, run=True)
            self.assertEqual(len(result['samples']), 2)
            self.assertEqual(ex.process(self.root), result)
            ex.process(self.root, run=True)
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(mux.call_count, 2)
            bad = self.root / result['samples'][1]['directory'] / 'performance.mp4'
            bad.write_bytes(b'bad')
            with self.assertRaises(ValueError):
                ex.export_review(self.root, self.base / 'blind', self.base / 'private')
            self.assertFalse((self.base / 'blind').exists())
            ex.process(self.root, run=True)
            self.assertEqual(generate.call_count, 1)
            self.assertEqual(mux.call_count, 3)
            self.assertEqual(next(self.root.glob('*/history/*/performance.mp4')).read_bytes(), b'bad')
        blind = self.base / 'blind'
        with self.assertRaisesRegex(ValueError, 'separate'):
            ex.export_review(self.root, blind, blind / 'mapping')
        ex.export_review(self.root, blind, self.base / 'private')
        mapping = ex.read(self.base / 'private/mapping.json')['samples']
        self.assertEqual(set(mapping), {'001.mp4', '002.mp4'})
        self.assertEqual(set(mapping), {f.name for f in blind.iterdir()})
        self.assertCountEqual(mapping.values(), result['samples'])
        with self.assertRaises(ValueError):
            ex.export_review(self.root, blind, self.base / 'private')

    def test_import_checks_seed_and_external_changes(self):
        self.generate(self.base, self.inputs, self.config, 17, 'directed')
        imported = self.source + "motion='motion.npz'\n" + self.variants
        self.spec.write_text(imported.replace('seed=17', 'seed=23'))
        with self.assertRaisesRegex(ValueError, 'seed'):
            ex.freeze(self.spec, self.root)
        self.spec.write_text(imported)
        ex.freeze(self.spec, self.root)
        (self.base / 'motion.npz').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'dependency'):
            ex.process(self.root, run=True)

    def test_rejects_invalid_spec_without_creating_output(self):
        for bad in [self.source * 2 + self.variants, self.source + self.variants.replace('vrm-v3', 'raw'),
                    self.source + self.variants.replace('1.3', 'nan'),
                    self.source + self.variants.replace('brow_gain', 'brow_gian')]:
            self.spec.write_text(bad)
            with self.assertRaises(ValueError):
                ex.freeze(self.spec, self.root)
            self.assertFalse(self.root.exists())

    def test_cli_changed_experiment_fails_closed(self):
        cmd = [sys.executable, '-m', 'aidirector', 'experiment']
        subprocess.run(cmd + ['freeze', '--spec', self.spec, '--out', self.root], check=True, capture_output=True)
        (self.root / 'experiment.json').write_text('{}')
        result = subprocess.run(cmd + ['run', '--experiment', self.root], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('changed', json.loads(result.stdout)['error'])

    def test_two_conditions_and_protected_scene(self):
        second = self.source.replace("take", "control").replace("directed", "baseline")
        override = self.base / 'override.toml'
        scene = self.base / 'override.blend'
        scene.write_bytes(b'second actor')
        override.write_text(f"[render]\nscene='{scene.as_posix()}'\n", encoding='utf-8')
        self.spec.write_text(self.source + second + self.variants + "render_config='override.toml'\n")
        status = ex.freeze(self.spec, self.root)
        self.assertEqual((status['sources'], status['variants']), (2, 2))
        scene.write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'dependency'):
            ex.process(self.root, run=True)
        self.assertFalse((self.root / 'source-000').exists())

    def test_interrupted_run_retains_motion_and_archives_attempt(self):
        ex.freeze(self.spec, self.root)
        with patch.object(ex.perform, 'generate_motion', side_effect=self.generate) as generate, \
                patch.object(ex, 'invoke', side_effect=self.invoke), \
                patch.object(ex.perform, 'mux', side_effect=RuntimeError('mux failed')) as mux:
            with self.assertRaisesRegex(RuntimeError, 'mux failed'):
                ex.process(self.root, run=True)
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                ex.process(self.root)
            mux.side_effect = lambda d, *_: (d / 'performance.mp4').write_bytes(b'av')
            ex.process(self.root, run=True)
            self.assertEqual(generate.call_count, 1)
            self.assertTrue((self.root / 'source-000/history/variant-000-1/render/report.json').exists())
