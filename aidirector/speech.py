"""Generate one dialogue WAV through a local GPT-SoVITS api_v2 server."""

import argparse
import hashlib
import io
import json
import sys
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path


DEFAULTS = {
    "top_k": 5, "top_p": 1.0, "temperature": 1.0,
    "text_split_method": "cut5", "batch_size": 1, "batch_threshold": 0.75,
    "split_bucket": True, "speed_factor": 1.0, "fragment_interval": 0.3,
    "seed": -1, "parallel_infer": True, "repetition_penalty": 1.35,
    "sample_steps": 32, "super_sampling": False,
}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="local TOML configuration")
    parser.add_argument("--text", required=True, help="dialogue to synthesize")
    parser.add_argument("--output", required=True, help="new WAV file; metadata is saved alongside as .json")
    args = parser.parse_args(argv)
    try:
        config_path = Path(args.config).resolve()
        with config_path.open("rb") as stream:
            config = tomllib.load(stream)["speech"]
        if not args.text.strip():
            raise ValueError("dialogue text is empty")
        base = config["url"].rstrip("/")
        parsed = urllib.parse.urlsplit(base)
        if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost", "::1") or parsed.path or parsed.query or parsed.fragment or parsed.username:
            raise ValueError("speech.url must be a local HTTP origin")
        assets = {}
        for key in ("gpt_weights", "sovits_weights", "ref_audio"):
            path = Path(config[key]).expanduser()
            path = (config_path.parent / path).resolve()
            if not path.is_file():
                raise ValueError(f"{key} file not found: {path}")
            assets[key] = {"path": str(path), "sha256": digest(path)}
        for key in ("prompt_text", "prompt_lang", "text_lang"):
            if not isinstance(config[key], str) or not config[key].strip():
                raise ValueError(f"{key} must be nonempty")
        parameters = config.get("parameters", {})
        unknown = set(parameters) - set(DEFAULTS)
        if unknown:
            raise ValueError(f"unknown inference parameters: {', '.join(sorted(unknown))}")
        parameters = {**DEFAULTS, **parameters}
        output = Path(args.output).resolve()
        metadata = output.with_suffix(".json")
        if output.suffix.lower() != ".wav" or output.exists() or metadata.exists():
            raise ValueError("output must be a new .wav path with no existing .json sidecar; use a new path to retry")
        if not output.parent.is_dir():
            raise ValueError(f"output directory not found: {output.parent}")
        timeout = config.get("timeout_seconds", 300)
        for endpoint, key in (("set_sovits_weights", "sovits_weights"), ("set_gpt_weights", "gpt_weights")):
            url = f"{base}/{endpoint}?" + urllib.parse.urlencode({"weights_path": assets[key]["path"]})
            with urllib.request.urlopen(url, timeout=timeout) as response:
                if json.loads(response.read()).get("message") != "success":
                    raise ValueError(f"{endpoint} did not report success")
        request_data = {**parameters, "text": args.text, "text_lang": config["text_lang"],
                        "ref_audio_path": assets["ref_audio"]["path"], "prompt_text": config["prompt_text"],
                        "prompt_lang": config["prompt_lang"], "media_type": "wav", "streaming_mode": False}
        req = urllib.request.Request(base + "/tts", data=json.dumps(request_data, ensure_ascii=False).encode("utf-8"), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            audio = response.read()
        with wave.open(io.BytesIO(audio), "rb") as wav:
            frames, rate, channels, width = wav.getnframes(), wav.getframerate(), wav.getnchannels(), wav.getsampwidth()
            if frames <= 0 or rate <= 0 or len(wav.readframes(frames)) != frames * channels * width:
                raise ValueError("service returned an empty or truncated WAV")
        record = {"audio": str(output), "audio_sha256": hashlib.sha256(audio).hexdigest(),
                  "duration_seconds": frames / rate, "frames": frames, "sample_rate": rate,
                  "channels": channels, "sample_width_bytes": width, "assets": assets,
                  "service_url": base, "request": request_data}
        output.write_bytes(audio)
        try:
            metadata.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except OSError:
            output.unlink()
            raise
        print(json.dumps(record, ensure_ascii=True))
        return 0
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        print(json.dumps({"error": f"HTTP {exc.code}: {detail}"}, ensure_ascii=True), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError, wave.Error, EOFError, urllib.error.URLError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
