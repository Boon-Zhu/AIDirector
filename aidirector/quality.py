"""Inspect delivery media without modifying the source."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib

import numpy as np

from .perform import digest


def inspect_frame(gray, settings):
    flags = []
    if gray.max() < 5:
        flags.append('black')
    elif np.ptp(gray) <= 2:
        flags.append('flat')
    if 'face' in settings:
        x, y, w, h = settings['face']
        if x < 0 or y < 0 or min(w, h) < 3 or x+w > gray.shape[1] or y+h > gray.shape[0]:
            raise ValueError('invalid face region')
        roi = gray[y:y+h, x:x+w].astype(float)
        if 'contrast' in settings and roi.std() < settings['contrast']:
            flags.append('low face contrast / check framing')
        if 'spots' in settings and 'delta' in settings:
            surround = np.minimum((roi[2:, 1:-1]+roi[:-2, 1:-1])/2, (roi[1:-1, 2:]+roi[1:-1, :-2])/2)
            if int((surround - roi[1:-1, 1:-1] > settings['delta']).sum()) > settings['spots']:
                flags.append('face noise')
    return flags


def check(video, report, config, sound, expected=None):
    ffmpeg = Path(config['render']['ffmpeg'])
    probe = ffmpeg.with_name('ffprobe' + ffmpeg.suffix)
    opts = config.get('quality', {})
    streams = json.loads(subprocess.check_output(
        [probe, '-v', 'error', '-show_streams', '-of', 'json', video], stderr=subprocess.PIPE))['streams']
    videos = [s for s in streams if s['codec_type'] == 'video']
    audio = [s for s in streams if s['codec_type'] == 'audio']
    if len(videos) != 1:
        raise ValueError('expected one video stream')
    v = videos[0]
    w, h = v['width'], v['height']
    n = report.get('rendered_frames', report['frames'])
    start = report.get('preview', {}).get('range', [0])[0]
    size = opts.get('size', [960, 540] if 'preview' in report else [1920, 1080])
    errors, review, unchecked = [], [], []
    if expected is not None and n != expected:
        errors.append('timeline length')
    if [w, h] != size:
        errors.append('resolution')
    if report['fps'] != 30 or Fraction(v['avg_frame_rate']) != 30:
        errors.append('fps')
    if len(audio) != int(sound):
        errors.append('audio stream count')
    for track in [v, *audio]:
        if abs(float(track['duration']) - n/30) > 1/30 or abs(float(track.get('start_time', 0))) > .001:
            errors.append(track['codec_type'] + ' timing')
    actual = report.get('samples')
    if actual is None:
        unchecked.append('samples')
    elif actual != config['render'].get('samples', 8):
        errors.append('sample count')
    for name, keys in [('noise', {'face', 'delta', 'spots'}), ('framing', {'face', 'contrast'}),
                       ('repeat', {'repeat'})]:
        if not keys <= opts.keys():
            unchecked.append(name)
    previous = None
    count = repeated = 0
    cmd = [ffmpeg, '-v', 'error', '-xerror', '-i', video, '-map', '0:v:0', '-vsync', '0',
           '-pix_fmt', 'gray', '-f', 'rawvideo', '-']
    if audio:
        cmd += ['-map', '0:a:0', '-f', 'null', '-']
    with tempfile.TemporaryFile() as log, subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log) as proc:
        try:
            while buf := proc.stdout.read(w*h):
                if len(buf) != w*h:
                    errors.append('truncated frame')
                    break
                flags = inspect_frame(np.frombuffer(buf, np.uint8).reshape(h, w), opts)
                repeated = repeated + 1 if buf == previous else 0
                if repeated == opts.get('repeat'):
                    flags.append('repeated frames')
                if flags:
                    review.append(dict(frame=start+count, flags=flags))
                count += 1
                previous = buf
        finally:
            proc.stdout.close()
        if proc.wait():
            errors.append('decode')
    if count != n:
        errors.append('frame count')
    return dict(status='error' if errors else 'review' if review else 'ok', failures=errors,
                review=review, unchecked=unchecked, video_sha256=digest(video), frames=count,
                samples=actual, size=[w, h], calibration=opts)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('video', 'report', 'config'):
        p.add_argument('--' + key, type=Path, required=True)
    p.add_argument('--sound', action='store_true')
    args = p.parse_args(argv)
    try:
        result = check(args.video, json.loads(args.report.read_bytes()),
                       tomllib.loads(args.config.read_text(encoding='utf8')), args.sound)
        print(json.dumps(result))
        return int(bool(result['failures']))
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError, ZeroDivisionError) as exc:
        print(json.dumps(dict(status='error', failures=[str(exc)])))
        return 1
