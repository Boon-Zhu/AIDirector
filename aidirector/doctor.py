"""Read-only diagnostics. Never load a checkpoint or start a service."""
import argparse
import importlib.util
import json
import socket
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

from .local import ROOT, settings

STAGES = ('project', 'ldn', 'speech', 'align', 'render', 'media', 'pmx')


def section(file, key):
    if file:
        try:
            return tomllib.loads(file.read_text(encoding='utf8'))[key]
        except (OSError, KeyError, ValueError):
            pass
    return {}


def probe(cmd, token=''):
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        return result.returncode == 0 and token.encode() in result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def service(config):
    url = urlsplit(config.get('url', ''))
    if url.scheme != 'http' or url.hostname not in ('localhost', '127.0.0.1', '::1'):
        return None if not config else False
    try:
        with socket.create_connection((url.hostname, url.port or 80), timeout=1):
            return True
    except OSError:
        return False


def actor_assets(file):
    if not file:
        return None
    try:
        from .pmx import prepare
        actors = json.loads(file.read_bytes())['actors']
        for actor in actors:
            prepare(actor, (file.parent / actor['file']).resolve(), [])
        return bool(actors)
    except (ImportError, OSError, ValueError, KeyError, TypeError, IndexError):
        return False


def diagnose(local, stages):
    rows = []

    def check(stage, name, ok, hint):
        status = 'unchecked' if ok is None else 'available' if ok else 'missing'
        rows.append(dict(stage=stage, name=name, status=status, hint='' if ok else hint))

    def file(stage, name, path, directory=False):
        ok = (path.is_dir() if directory else path.is_file()) if path else None
        check(stage, name, ok, 'Check local configuration and permissions for ' + name)
        return ok

    exe = Path(sys.executable).resolve()
    check('project', 'checkout', ROOT == Path.cwd().resolve(), 'Run from the active worktree root')
    check('project', 'python', exe == local.get('python', exe) and sys.version_info[:2] == (3, 12),
          'Use the configured project Python')
    check('project', 'numpy', importlib.util.find_spec('numpy') is not None, 'Install project requirements')
    if 'ldn' in stages:
        source = local.get('ldn_source')
        file('ldn', 'source', source and source / 'strata/generate.py')
        file('ldn', 'checkpoint', local.get('checkpoint'))
        check('ldn', 'cuda', probe([exe, '-c', 'import torch; print(torch.cuda.is_available())'], 'True'),
              'Check PyTorch build and GPU driver')
    if 'align' in stages:
        if file('align', 'align_python', local.get('align_python')):
            check('align', 'alignment runtime', probe([local['align_python'], '-c',
                  'import importlib.util as u; print(u.find_spec("funasr") is not None)'], 'True'),
                  'Install funasr in the alignment environment')
        file('align', 'align_model', local.get('align_model'), True)
    if 'speech' in stages:
        check('speech', 'local TCP', service(section(local.get('speech_config'), 'speech')),
              'Check local GPT-SoVITS URL and listening port')
    if 'render' in stages:
        cfg = local.get('render_config')
        render = section(cfg, 'render')
        for name in ('blender', 'scene', 'ffmpeg'):
            item = render.get(name)
            file('render', name, Path(item).resolve() if item else None)
        file('render', 'names', local.get('names'))
    if 'pmx' in stages:
        check('pmx', 'actor assets', actor_assets(local.get('pmx')),
              'Check the PMX manifest, pivots and relative textures with pmx check')
        check('pmx', 'Pillow', importlib.util.find_spec('PIL') is not None,
              'Install Pillow in the project environment for pose rendering')
    if 'media' in stages:
        file('media', 'font', local.get('font'))
        if file('media', 'ffmpeg', local.get('ffmpeg')):
            ffmpeg = local['ffmpeg']
            file('media', 'ffprobe', ffmpeg.with_name('ffprobe' + ffmpeg.suffix))
            for codec in ('mpeg4', 'libvpx', 'libopus'):
                check('media', codec + ' listed', probe([ffmpeg, '-encoders'], codec),
                      'Check FFmpeg encoders. Actual encoding requires the media suite')
    return rows


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config')
    p.add_argument('--stage', nargs='+', choices=STAGES)
    p.add_argument('--private', action='store_true', help='include local runtime paths')
    args = p.parse_args(argv)
    try:
        rows = diagnose(settings(args.config), args.stage or STAGES)
        required = {'project', *(args.stage or [])}
        ok = all(r['status'] == 'available' for r in rows if r['stage'] in required)
        result = dict(status='ok' if ok else 'error', python=sys.version.split()[0], checks=rows)
        if args.private:
            result.update(checkout=str(Path.cwd()), module=str(ROOT), executable=sys.executable)
        print(json.dumps(result))
        return int(not ok)
    except (OSError, TypeError, AttributeError, KeyError, ValueError):
        print(json.dumps(dict(status='error', error='Check the local configuration format and paths')))
        return 1
