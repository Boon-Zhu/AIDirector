"""Audit independent validation clips before reserving a holdout."""
import argparse
import json
import math
from pathlib import Path

from .perform import digest

SPLITS = ('tuning', 'regression', 'holdout')
COVERAGE = {'open', 'surprise', 'smile', 'frown', 'unilateral', 'saccade', 'speech', 'closure'}


def audit(file):
    data = json.loads(file.read_bytes())
    covered = {key: set() for key in SPLITS}
    groups, hashes, clips = {}, {}, set()
    errors = []
    for sample in data['samples']:
        label, split = sample['id'], sample['split']
        group = sample['origin']
        if not group or not label or label in clips or split not in SPLITS:
            raise ValueError('invalid sample id, origin or split')
        clips.add(label)
        if groups.setdefault(group, split) != split:
            errors.append([label, 'origin crosses splits'])
        if sample['seen'] is not False and split == 'holdout':
            errors.append([label, 'previously inspected'])
        if sample.get('repeated') and split != 'regression':
            errors.append([label, 'belongs in regression'])
        tags = set(sample['covers'])
        if tags - COVERAGE:
            raise ValueError('unknown coverage tag')
        if sample['kind'] not in ('synthetic', 'performance'):
            raise ValueError('unknown sample kind')
        if sample['kind'] == 'performance':
            covered[split].update(tags)
        for key in ('original', 'motion', 'audio'):
            ref = sample[key]
            if key == 'audio' and ref is None:
                if 'speech' in tags:
                    errors.append([label, 'silent clip cannot verify speech'])
                continue
            actual = digest(file.parent / ref['path'])
            if actual != ref['sha256']:
                errors.append([label, key + ' hash mismatch'])
            if hashes.setdefault(actual, group) != group:
                errors.append([label, key + ' shared by different origins'])
    gaps = {key: sorted(COVERAGE - tags) for key, tags in covered.items()}
    missing = sorted(set(SPLITS) - {s['split'] for s in data['samples'] if s['kind'] == 'performance'})
    return dict(status='error' if errors else 'incomplete' if missing or any(gaps.values()) else 'ok',
                errors=errors, gaps=gaps, missing=missing, origins=len(groups), manifest=digest(file))


def protocol(file):
    data = json.loads(file.read_bytes())
    for field in ('version', 'actor', 'order', 'expected', 'rollback', 'metrics', 'factor'):
        if not data.get(field):
            raise ValueError('missing protocol field: ' + field)
    base, trial = data['baseline'], data['trial']
    if base.keys() != trial.keys() or [k for k in base if base[k] != trial[k]] != [data['factor']]:
        raise ValueError('change exactly the named factor')
    for metric in data['metrics']:
        for field in ('name', 'region', 'scale', 'basis', 'thresholds'):
            if not metric.get(field):
                raise ValueError('missing metric field: ' + field)
        values = metric['thresholds']
        if not isinstance(values, list) or not all(type(x) in (float, int) and math.isfinite(x) for x in values):
            raise ValueError('finite thresholds required')
        if metric['name'] == 'pupil' and (len(set(values)) < 2 or not all(metric.get(k) for k in
                ('resolution', 'mask', 'valid_frames', 'closure_rule'))):
            raise ValueError('pupil metric requires mask, sampling rules and sensitivity thresholds')
    return digest(file)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['audit', 'freeze', 'verify'])
    p.add_argument('--manifest', required=True, type=Path)
    p.add_argument('--protocol', type=Path)
    p.add_argument('--lock', type=Path)
    args = p.parse_args(argv)
    try:
        report = audit(args.manifest)
        if args.action != 'audit':
            if not args.lock or not args.protocol:
                raise ValueError('expected --lock and --protocol')
            report['protocol'] = protocol(args.protocol)
            if report['status'] != 'ok':
                print(json.dumps(report))
                return 1
            if args.action == 'freeze':
                with args.lock.open('x', encoding='utf8') as stream:
                    json.dump(report, stream, indent=2)
            elif json.loads(args.lock.read_bytes()) != report:
                raise ValueError('validation inputs or protocol changed')
        print(json.dumps(report))
        return int(report['status'] != 'ok')
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        print(json.dumps(dict(status='error', error=str(exc))))
        return 1
