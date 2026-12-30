import copy
import json
import unittest
from pathlib import Path

from tools.expression import DEFAULT, PRESETS, SPEECH_KEYS, apply, resolve, silence
from tools.expression_player import describe
from tools.expression_demo import build


class ContinuousExpression(unittest.TestCase):
    def setUp(self):
        self.words = [{'start_frame': 10, 'end_frame': 13},
                      {'start_frame': 17, 'end_frame': 19}]
        self.weights = {'上': 0., '怒り': 0., '怒り左': .2, '怒り右': .3,
                        'まばたき': .05, 'ウィンク２': .01, 'ウィンク２右': 0.,
                        'ウィンク': .15, 'ウィンク右': .18, 'びっくり': .01,
                        '下眼上': .55, 'あ': .4, 'お': .1, '口角上げ': .3, '口角下げ': .1}
        self.poses = [dict(frame=i, motion=[i], weights=self.weights.copy()) for i in range(30)]

    def run_style(self, region, preset, **kwargs):
        return list(apply(self.poses, self.words, {region: dict(preset=preset, **kwargs)}))

    def test_disabled_and_isolation(self):
        source = copy.deepcopy(self.poses)
        self.assertEqual(list(apply(self.poses, self.words, {})), source)
        for region, choices in PRESETS.items():
            for preset, (_, target) in choices.items():
                if region != 'mouth':
                    self.assertEqual(self.run_style(region, preset, strength=0), source)
                allowed = set(target) | (SPEECH_KEYS if region == 'mouth' else set())
                if preset == 'half':
                    allowed.update(('ウィンク', 'ウィンク右', '下眼上'))
                for p, q in zip(source, self.run_style(region, preset)):
                    self.assertEqual(p['motion'], q['motion'])
                    for key in q['weights'].keys() - allowed:
                        self.assertEqual(p['weights'][key], q['weights'][key])
        self.assertEqual(source, self.poses)

    def test_shared_brow_budget(self):
        self.poses[0]['weights']['怒り左'] = .92
        first, second = self.run_style('brows', 'sharp', strength=1)[:2]
        self.assertAlmostEqual(first['weights']['怒り'], .08)
        self.assertEqual(first['weights']['怒り左'], .92)
        self.assertEqual(second['weights']['怒り'], .7)

    def test_blink_squint_and_wide(self):
        self.poses[1]['weights']['まばたき'] = .99
        self.poses[2]['weights']['ウィンク２右'] = .95
        self.poses[3]['weights']['ウィンク'] = .4
        self.poses[4]['weights']['びっくり'] = .8
        result = self.run_style('eyes', 'half')
        self.assertGreater(result[0]['weights']['じと目'], 0.)
        self.assertEqual(result[1:3], self.poses[1:3])
        for pose in result[3:5]:
            self.assertNotIn('じと目', pose['weights'])
        self.assertEqual(result[0]['weights'], result[5]['weights'])

    def test_silent_takeover_and_zero_strength(self):
        for preset in PRESETS['mouth']:
            result = self.run_style('mouth', preset, strength=0)
            for key in SPEECH_KEYS:
                self.assertEqual(result[0]['weights'][key], 0)
                self.assertEqual(result[-1]['weights'][key], 0)
            self.assertEqual(result[10:20], self.poses[10:20])
        result = self.run_style('mouth', 'short', strength=1)
        self.assertEqual(result[0]['weights']['口横狭め'], .74)
        self.assertEqual(result[0]['weights']['あ'], 0)
        self.assertEqual(result[10:20], self.poses[10:20])
        curve = [silence(i, self.words) for i in range(30)]
        self.assertEqual(curve[:6], [1.] * 6)
        self.assertEqual(curve[5:11], curve[24:18:-1])
        self.assertTrue(all(a > b for a, b in zip(curve[5:10], curve[6:11])))
        self.words[1].update(start_frame=25, end_frame=25)
        self.assertEqual(silence(19, self.words), 1.)
        self.assertEqual(silence(25, self.words), 0.)

    def test_bad_options(self):
        for options in ({'preset': 'unknown'}, {'preset': 'half', 'gain': .5},
                        *({'preset': 'half', 'strength': s} for s in (True, -1, 1.1, float('nan')))):
            with self.assertRaises(ValueError):
                resolve({'eyes': options})
        with self.assertRaises(ValueError):
            resolve({'head': {}})

    def test_strength_scale(self):
        self.assertEqual(DEFAULT, .7)
        for region, choices in PRESETS.items():
            for preset, (reference, maximum) in choices.items():
                style = {region: {'preset': preset}}
                self.assertEqual(resolve(style)[region], (.7, reference))
                style[region]['strength'] = .85
                _, medium = resolve(style)[region]
                for key in reference:
                    self.assertAlmostEqual(medium[key], (reference[key] + maximum[key]) / 2)
                    self.assertGreater(maximum[key], reference[key])
                style[region]['strength'] = 1.
                for key in maximum:
                    self.assertAlmostEqual(resolve(style)[region][1][key], maximum[key])

    def test_half_eye_rebalances_only_while_open(self):
        self.poses[1]['weights']['ウィンク'] = .45
        result = self.run_style('eyes', 'half', strength=.95)
        self.assertLess(result[0]['weights']['下眼上'], self.weights['下眼上'])
        self.assertLess(result[0]['weights']['ウィンク'], self.weights['ウィンク'])
        for key in ('下眼上', 'ウィンク', 'ウィンク右'):
            self.assertEqual(result[1]['weights'][key], self.poses[1]['weights'][key])

    def test_player_resolves_frozen_strengths_and_omissions(self):
        styles = [{'brows': {'preset': 'level'}, 'mouth': {'preset': 'short', 'strength': 0}}]
        plan = dict(styles={'combined': styles}, default_strength=.7, fps=30, tracks={'base': [0]})
        rows = describe(plan, [])['panels']['combined']
        self.assertEqual(rows[0]['parts'], [None] * 3)
        self.assertEqual(rows[1]['parts'], [['平缓眉', .7], None, ['短嘴线', 0]])
        self.assertEqual(rows[1]['name'], '组合 1')

    def test_example_and_reuse(self):
        path = Path(__file__).parents[1] / 'docs/guides/expressions.example.json'
        groups = json.loads(path.read_bytes())
        unique, tracks, panels = build(self.poses, self.words, groups)
        self.assertEqual(len(tracks), 16)
        for group, names in panels.items():
            self.assertEqual(names[0], 'base')
            for name, style in zip(names[1:], groups[group]):
                for frame, pose in zip(tracks[name], apply(self.poses, self.words, style)):
                    cached = unique[frame['index']]
                    self.assertEqual(cached['frame'], pose['frame'])
                    for key in cached['weights'].keys() | pose['weights'].keys():
                        self.assertEqual(cached['weights'].get(key, 0.), pose['weights'].get(key, 0.))
        self.assertEqual(tracks['mouth-1'][10:20], tracks['base'][10:20])
