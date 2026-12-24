"""Align Chinese dialogue with FunASR FA-ZH and build an LDN timeline."""
import argparse
import contextlib
import hashlib
import io
import json
import math
import sys
import unicodedata
import wave
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args):
    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    segments = manifest['segments']
    if not isinstance(segments, list) or not segments:
        raise ValueError('segments must be a nonempty list')
    pauses = [manifest['before_frames'], *manifest['between_frames'], manifest['after_frames']]
    if len(pauses) != len(segments) + 1 or any(type(x) is not int or x < 0 for x in pauses):
        raise ValueError('pause frames must be nonnegative integers, with one between each segment')
    output = Path(args.output).resolve()
    audio_out = output.with_suffix('.wav')
    script_out = output.with_suffix('.script.json')
    if output.suffix.lower() != '.json' or output.exists() or audio_out.exists() or script_out.exists() or not output.parent.is_dir():
        raise ValueError('output must be a new .json with a new .wav sidecar in an existing directory')
    model_dir = Path(args.model).resolve()
    source = Path(args.ldn_source).resolve()
    if not model_dir.is_dir() or not (source / 'strata' / 'script.py').is_file():
        raise ValueError('model directory or LDN source missing')
    sys.path.insert(0, str(source))
    from strata import script as ldn_script
    from funasr import AutoModel
    with contextlib.redirect_stdout(sys.stderr):
        model = AutoModel(model=str(model_dir), device=args.device, disable_update=True)
    rate = None
    pcm = bytearray()
    words, records = [], []
    for index, segment in enumerate(segments):
        path = (manifest_path.parent / segment['audio']).resolve()
        text = segment['text']
        if not isinstance(text, str):
            raise ValueError('text must be a string')
        tokens, displayed = [], []
        for char in text:
            if '\u4e00' <= char <= '\u9fff':
                tokens.append(char)
                displayed.append(char)
            elif unicodedata.category(char).startswith('P') and displayed:
                displayed[-1] += char
            elif not char.isspace():
                raise ValueError('only Chinese characters and trailing punctuation are supported')
        if not tokens:
            raise ValueError('empty dialogue')
        with wave.open(str(path), 'rb') as wav:
            if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getcomptype() != 'NONE':
                raise ValueError('audio must be mono 16-bit PCM WAV')
            if rate is None:
                rate = wav.getframerate()
            if rate != wav.getframerate() or rate <= 0:
                raise ValueError('all audio sample rates must match')
            frames = wav.getnframes()
            raw = wav.readframes(frames)
            if frames == 0 or len(raw) != frames * 2 or not any(raw):
                raise ValueError('empty, silent or truncated WAV')
        pcm.extend(b'\0\0' * round(pauses[index] * rate / 30))
        offset_samples = len(pcm) // 2
        with contextlib.redirect_stdout(sys.stderr):
            result = model.generate(input=(str(path), ' '.join(tokens)), data_type=('sound', 'text'))[0]
        stamps = result['timestamp']
        actual = result['text'].split()
        if actual != tokens or len(stamps) != len(tokens):
            raise ValueError('aligner tokens do not match dialogue')
        previous_ms = 0
        for word, pair in zip(displayed, stamps):
            if len(pair) != 2 or any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in pair):
                raise ValueError('invalid alignment timestamps')
            start, end = pair
            if start < previous_ms or end <= start or end > frames * 1000 / rate:
                raise ValueError('alignment timestamps overlap, are empty, or exceed audio')
            previous_ms = end
            start_frame = round((offset_samples / rate + start / 1000) * 30)
            end_frame = round((offset_samples / rate + end / 1000) * 30) - 1
            if end_frame < start_frame or (words and start_frame <= words[-1]['end_frame']):
                raise ValueError('alignment cannot be represented without overlap at 30 FPS')
            words.append({'w': word, 'start_frame': start_frame, 'end_frame': end_frame})
        records.append({'audio': str(path), 'audio_sha256': sha(path), 'text': text,
                        'offset_samples': offset_samples, 'audio_frames': frames, 'alignment': result})
        pcm.extend(raw)
    pcm.extend(b'\0\0' * round(pauses[-1] * rate / 30))
    n_frames = math.ceil(len(pcm) / 2 / rate * 30)
    script = {'language': 'zh', 'words': words, 'marks': ldn_script.derive_marks(words)}
    ldn_script.features(script, n_frames, lexical='viseme_v2')
    record = {'status': 'ok', 'hz': 30, 'n_frames': n_frames, 'sample_rate': rate,
              'audio': str(audio_out), 'audio_sha256': None, 'model': str(model_dir),
              'model_sha256': sha(model_dir / 'model.pt') if (model_dir / 'model.pt').is_file() else None,
              'manifest_sha256': sha(manifest_path), 'pauses_frames': pauses,
              'segments': records, 'script': script}
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as wav:
        wav.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        wav.writeframes(pcm)
    data = buffer.getvalue()
    record['audio_sha256'] = hashlib.sha256(data).hexdigest()
    created = []
    try:
        with audio_out.open('xb') as f:
            created.append(audio_out)
            f.write(data)
        with script_out.open('x', encoding='utf-8') as f:
            created.append(script_out)
            json.dump(script, f, ensure_ascii=False, indent=2)
            f.write('\n')
        with output.open('x', encoding='utf-8') as f:
            created.append(output)
            json.dump(record, f, ensure_ascii=False, indent=2)
            f.write('\n')
    except Exception:
        for path in created: path.unlink(missing_ok=True)
        raise
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('manifest', 'model', 'ldn-source', 'output'):
        parser.add_argument('--' + flag, required=True)
    parser.add_argument('--device', default='cpu')
    args = parser.parse_args(argv)
    try:
        diagnostics = io.StringIO()
        with contextlib.redirect_stdout(diagnostics), contextlib.redirect_stderr(diagnostics):
            result = run(args)
        print(json.dumps(result, ensure_ascii=True))
        return 0
    except Exception as exc:
        print(json.dumps({'error': str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
