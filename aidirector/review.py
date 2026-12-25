"""Export a blind review package and a separately held private mapping."""
import argparse
import hashlib
import json
import secrets
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def run(command, cwd=None):
    p = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode:
        raise ValueError('ffmpeg failed: ' + p.stderr[-1500:])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('pairs', 'background', 'font', 'out', 'private'):
        parser.add_argument('--' + name, required=True)
    a = parser.parse_args(argv)
    try:
        pairs_file = Path(a.pairs).resolve()
        pairs = json.loads(pairs_file.read_text(encoding='utf-8'))
        plan_file = Path(pairs['plan']).resolve()
        if digest(plan_file) != pairs['plan_sha256']:
            raise ValueError('frozen plan hash mismatch')
        plan = json.loads(plan_file.read_text(encoding='utf-8'))
        samples = pairs['samples']
        expected = {(s, c) for s in plan['seeds'] for c in ('baseline', 'directed')}
        if len(expected) != 6 or len(samples) != 6 or {(s['seed'], s['condition']) for s in samples} != expected:
            raise ValueError('expected exactly three complete pairs')
        for sample in samples:
            if Path(sample['directory']).name != sample['directory']:
                raise ValueError('invalid sample directory')
            base = pairs_file.parent / sample['directory']
            if digest(base / 'performance.mp4') != sample['video_sha256'] or digest(base / 'motion.npz') != sample['motion_sha256']:
                raise ValueError('sample hash mismatch')
        background = Path(a.background).read_text(encoding='utf-8').strip()
        if not background or len(background) > 160:
            raise ValueError('background must contain 1–160 characters')
        out, private = Path(a.out).resolve(), Path(a.private).resolve()
        if out == private or out in private.parents or private in out.parents:
            raise ValueError('review and private directories must be separate')
        if out.exists() or private.exists():
            raise ValueError('output and private directories must not exist')
        font = Path(a.font).resolve()
        if not font.is_file():
            raise ValueError('font file not found')
        ffmpeg = plan['config']['ffmpeg']
        out.parent.mkdir(parents=True, exist_ok=True)
        private.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='review-', dir=out.parent) as temp:
            stage = Path(temp)
            package = stage / 'package'
            package.mkdir()
            (package / 'videos').mkdir()
            shutil.copyfile(font, stage / 'font.ttf')
            (stage / 'card.txt').write_text('\n'.join(textwrap.wrap(background, width=23, break_long_words=True, replace_whitespace=False)), encoding='utf-8')
            secrets.SystemRandom().shuffle(samples)
            mapping = []
            for i, sample in enumerate(samples, 1):
                number = f'{i:02d}'
                source = pairs_file.parent / sample['directory'] / 'performance.mp4'
                pure = package / 'videos' / f'{number}-pure.mp4'
                card = package / 'videos' / f'{number}-context.mp4'
                run([ffmpeg, '-v', 'error', '-i', str(source), '-map', '0:v:0', '-map', '0:a:0', '-map_metadata', '-1', '-c', 'copy', str(pure)])
                # Four seconds of independent silent context; performance timestamps start together.
                graph = "[0:v]setpts=PTS-STARTPTS[v];[0:a]asetpts=PTS-STARTPTS[a];color=c=0x20242a:s=1920x1080:r=30:d=4,drawtext=fontfile=font.ttf:textfile=card.txt:fontcolor=white:fontsize=54:line_spacing=28:x=(w-text_w)/2:y=(h-text_h)/2[card];anullsrc=r=48000:cl=stereo,atrim=duration=4[quiet];[card][quiet][v][a]concat=n=2:v=1:a=1[vo][ao]"
                run([ffmpeg, '-v', 'error', '-i', str(source), '-filter_complex', graph, '-map', '[vo]', '-map', '[ao]', '-map_metadata', '-1', '-c:v', 'mpeg4', '-q:v', '3', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', str(card)], cwd=stage)
                mapping.append({'number': number, **sample, 'source': str(source), 'motion': str(source.parent / 'motion.npz'), 'plan': str(plan_file)})
            lines = ['# 匿名评审', '', '先逐个观看并填写首次感受，再比较样本。每个编号的两个视频是同一次表演：可选择先看纯表演，再看背景版。背景卡只交代质疑；画面和声音随后开始。', '', '请复制本表，以评审人代号和日期另存，完成后交还组织者；保留首次记录，揭盲前不要修改原件。', '', '五分制：1 很差，2 较差，3 一般，4 较好，5 很好；无法判断可填“不适用”。剧情与情绪还原按你从表演读出的处境评价。', '', '评审人代号：________　日期：________', '']
            for i in range(1, 7):
                n = f'{i:02d}'
                lines += [f'## 样本 {n}', '', f'[纯表演](videos/{n}-pure.mp4)　[背景卡版](videos/{n}-context.mp4)', '', '开口前读出的心理活动及变化：________________', '', '自然度（1–5）：____', '', '剧情与情绪还原（1–5）：____', '', '动作协调（1–5）：____', '', '时间连续性（1–5）：____', '', '口型同步（1–5）：____', '', '观察到的缺陷或其他意见：________________', '']
            lines += ['## 总体比较', '', '偏好的样本编号及理由：________________', '', '其他缺陷或意见：________________', '']
            (package / '评审表.md').write_text('\n'.join(lines), encoding='utf-8')
            private.mkdir()
            (private / 'mapping.json').write_text(json.dumps({'pairs': str(pairs_file), 'plan_sha256': pairs['plan_sha256'], 'samples': mapping}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            package.rename(out)
        print(json.dumps({'status': 'ok', 'review': str(out), 'private': str(private)}, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(json.dumps({'status': 'error', 'error': str(exc)}, ensure_ascii=False))
        return 1


if __name__ == '__main__':
    sys.exit(main())
