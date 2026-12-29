"""Encode private review copies and a separate engineering comparison."""
import json
import secrets
import subprocess
from pathlib import Path

from aidirector.perform import digest, write
from tools.director_cues import MODES


def export(root, audio, ffmpeg):
    plan = json.loads((root / 'comparison.json').read_bytes())
    if digest(audio) != plan['frozen']['timeline.wav']:
        raise ValueError('audio changed')
    review = root / 'review'
    review.mkdir()
    names = list(MODES)
    secrets.SystemRandom().shuffle(names)
    mapping = {mode: f'{i:02}.mp4' for i, mode in enumerate(names, 1)}
    write(root / 'private-key.json', mapping)
    command = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-xerror', '-n']
    # Check the driver too. Some local builds list unavailable encoders.
    test = subprocess.run(command + ['-i', root / '0000.png', '-pix_fmt', 'yuv420p',
                                     '-c:v', 'h264_mf', '-f', 'null', '-'], capture_output=True)
    def codec(rate):
        options = (['-c:v', 'h264_mf', '-b:v', rate] if test.returncode == 0
                   else ['-c:v', 'mpeg4', '-q:v', '2'])
        return [*options, '-pix_fmt', 'yuv420p']

    for mode, name in mapping.items():
        frames = plan['tracks'][mode]
        with subprocess.Popen(command + ['-f', 'image2pipe', '-framerate', '30', '-vcodec', 'png',
                                         '-i', '-', '-i', audio, *codec('5M'), '-c:a', 'aac', '-b:a', '160k',
                                         review / name],
                              stdin=subprocess.PIPE) as process:
            for frame in frames:
                process.stdin.write((root / f"{frame['index']:04d}.png").read_bytes())
        if process.returncode:
            raise RuntimeError('encoding failed')
    (review / '记录.txt').write_text(
        '按编号分别正常速度看一遍，先独立记录。可以写没有明显变化。\n'
        '编号、看到了什么变化、何时、是否自然、哪里像切姿势、说话是否清楚。\n'
        '写完后再记录你猜测的人物关系和情绪。封存后再慢放比较。\n', encoding='utf-8-sig')
    sources = [arg for mode in MODES for arg in ('-i', review / mapping[mode])]
    subprocess.run(command + sources + ['-filter_complex', 'hstack=inputs=4[v]', '-map', '[v]',
                                       '-map', '0:a', *codec('14M'), '-c:a', 'copy', root / 'compare.mp4'], check=True)
    probe = Path(ffmpeg).with_name('ffprobe.exe')
    report = {}
    for video in [root / 'compare.mp4', *review.glob('*.mp4')]:
        streams = json.loads(subprocess.check_output([
            probe, '-v', 'error', '-count_frames', '-show_streams', '-of', 'json', video]))['streams']
        v, a = streams
        count = len(plan['tracks']['base'])
        if (v['r_frame_rate'] != '30/1' or int(v['nb_read_frames']) != count
                or a['codec_type'] != 'audio' or abs(float(a['duration']) - count / 30) > .05):
            raise ValueError(f'timing mismatch: {video}')
        subprocess.run(command + ['-i', video, '-f', 'null', '-'], check=True)
        report[video.name] = dict(codec=v['codec_name'], frames=int(v['nb_read_frames']),
                                  duration=v['duration'], audio_duration=a['duration'], sha256=digest(video))
    write(root / 'media.json', report)
