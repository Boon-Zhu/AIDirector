import copy
import json
import unittest
from pathlib import Path

from tools.cue_demo import aligned_words, build
from tools.director_cues import BROWS, EYES, bias_pose, compose, schedule


class DirectorCues(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((Path(__file__).parents[1] / 'docs/guides/cues.example.json').read_bytes())
        self.poses = [dict(frame=i, motion=[i], weights={
            'まばたき': i / 171, 'ウィンク２': 0., 'ウィンク２右': 0., 'ウィンク': .1,
            '下左': .2, 'あ': 0., 'お': 0., '口角上げ': .1}) for i in range(171)]
        self.words = [dict(start_frame=58, end_frame=58)]

    def track(self, mode='together'):
        return compose(self.poses, self.cfg, mode, self.words)

    def test_persistent_bias_keeps_dynamic_tracks(self):
        for i, pose in enumerate(self.poses):
            w = pose['weights']
            w.update({'困る': i / 400, 'ウィンク右': .15, '下左': i / 171})
            original = copy.deepcopy(pose)
            self.assertEqual(bias_pose(pose, tail_drop=0, narrow=0), pose)
            result = bias_pose(pose, tail_drop=.5, narrow=.8)
            self.assertEqual(pose, original)
            self.assertEqual(result['motion'], pose['motion'])
            for key, value in w.items():
                self.assertEqual(result['weights'][key], value + (.5 if key == '困る' else 0))
            self.assertAlmostEqual(result['weights']['じと目'], .8 * max(0, 1 - i / 171 - .105))

    def test_bias_leaves_room_for_wink(self):
        pose = self.poses[0]
        pose['weights'].update({'ウィンク右': 0., 'ウィンク２': 1., '困る': .4})
        w = bias_pose(pose, tail_drop=.95, narrow=1.)['weights']
        self.assertEqual(w['じと目'], 0.)
        self.assertEqual(w['困る'], 1.)
        with self.assertRaises(ValueError):
            bias_pose(pose, tail_drop=0, narrow=1.01)

    def test_inclusive_alignment(self):
        timeline = dict(n_frames=59, script=dict(words=self.words))
        self.assertEqual(aligned_words(timeline), self.words)
        for words in ([], self.words * 2, [dict(start_frame=0, end_frame=59)]):
            timeline['script']['words'] = words
            with self.assertRaises(ValueError):
                aligned_words(timeline)

    def test_disabled(self):
        for field, value in [('strength', 0), ('enabled', False)]:
            for event in self.cfg['events']:
                event[field] = value
            self.assertEqual(self.track(), self.track('base'))
            self.assertEqual(self.track('accent'), self.track('base'))
            for event in self.cfg['events']:
                event[field] = 1 if field == 'strength' else True

    def test_scope_and_recovery(self):
        original = copy.deepcopy(self.poses)
        result = self.track('accent')
        for i, pose in enumerate(result):
            self.assertEqual(pose['motion'], [i])
            for key in pose['weights'].keys() | original[i]['weights'].keys():
                if not 83 < i < 107 or key not in EYES | {'笑い'}:
                    self.assertEqual(pose['weights'][key], original[i]['weights'][key])
        self.assertEqual(result[92]['weights']['笑い'], 1)
        self.assertEqual(result[92]['weights']['まばたき'], 0)
        self.assertEqual(original, self.poses)

    def test_blink_and_articulation(self):
        self.poses[25]['weights']['まばたき'] = 1
        self.poses[27]['weights']['ウィンク２右'] = .5
        self.poses[40]['weights']['お'] = .25
        track = self.track()
        self.assertNotIn('じと目', track[25]['weights'])
        self.assertEqual(track[25]['weights']['まばたき'], 1)
        self.assertAlmostEqual(track[27]['weights']['じと目'], .98 * .93 * (.5 - 27 / 171))
        self.assertGreater(track[35]['weights']['口横狭め'], 0)
        for i in (40, 58):
            self.assertNotIn('口横狭め', track[i]['weights'])
            self.assertEqual(track[i]['weights']['口角上げ'], .1)
        for i, p in enumerate(track):
            for key in ('あ', 'お', 'まばたき', 'ウィンク２右'):
                self.assertEqual(p['weights'][key], self.poses[i]['weights'][key])

    def test_reuse_and_delay(self):
        unique, tracks = build(self.poses, self.words, self.cfg)
        for mode, frames in tracks.items():
            self.assertEqual([unique[f['index']]['weights'] for f in frames],
                             [p['weights'] for p in self.track(mode)])
        simultaneous, delayed = self.track(), self.track('staggered')
        for i, p in enumerate(delayed):
            self.assertEqual(p['weights'].get('じと目'), simultaneous[i]['weights'].get('じと目'))
            if i >= 8:
                for k in BROWS:
                    self.assertEqual(p['weights'].get(k), simultaneous[i - 8]['weights'].get(k))

    def test_overlap_and_bounds(self):
        schedule(self.cfg, 'staggered', 75)
        with self.assertRaisesRegex(ValueError, 'exceeds'):
            schedule(self.cfg, 'staggered', 74)
        self.cfg['events'].append(self.cfg['events'][0])
        with self.assertRaisesRegex(ValueError, 'overlap'):
            self.track()

    def test_other_shapes(self):
        for event, shape in zip(self.cfg['events'], ('smile', 'level', 'down')):
            event['shape'] = shape
        self.cfg['timings']['reaction']['curve'] = 'linear'
        w = self.track()[18]['weights']
        self.assertGreater(w['笑い'], 0)
        self.assertEqual(w['下'], .15)
        self.assertEqual(w['口角下げ'], .5)
