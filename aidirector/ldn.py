"""Run the official LDN generator with explicit inputs and provenance."""
import argparse
import hashlib
import json
import sys
import tomllib
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m aidirector ldn")
    sub = parser.add_subparsers(dest="command", required=True)
    generate = sub.add_parser("generate")
    for flag in ("config", "checkpoint", "notes", "script", "out"):
        generate.add_argument("--" + flag, required=True)
    generate.add_argument("--seed", type=int, default=0)
    generate.add_argument("--device", default="cuda")
    generate.add_argument("--condition", choices=("baseline", "directed"), default="directed")
    validate = sub.add_parser("validate")
    for flag in ("source", "notes", "timeline"):
        validate.add_argument("--" + flag, required=True)
    visemes = sub.add_parser("visemes", help="export the aligned LDN mouth cues for finishing")
    for flag in ("source", "timeline", "out"):
        visemes.add_argument("--" + flag, required=True)
    args = parser.parse_args(argv)
    try:
        result = {"validate": validate_notes, "visemes": export_visemes, "generate": run}[args.command](args)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc), **getattr(exc, "detail", {})}, ensure_ascii=False))
        return 1


def export_visemes(args):
    source = Path(args.source).resolve()
    if not (source / "strata" / "script.py").is_file():
        raise FileNotFoundError(f"LDN source not found: {source}")
    timeline = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    track = timeline["script"]
    frames = timeline["n_frames"]
    if timeline.get("status") != "ok" or timeline["hz"] != 30 or frames <= 0 or not track["words"]:
        raise ValueError("expected an aligned 30 FPS timeline and timed words")
    sys.path.insert(0, str(source))
    from strata import script
    ids = script.viseme_features(track, frames)["viseme"]
    out = Path(args.out).resolve()
    labels = [script.VISEMES[i] for i in ids]
    with out.open("x", encoding="utf-8") as stream:
        json.dump(labels, stream)
    return {"status": "ok", "frames": frames, "output": str(out)}


class DirectionError(ValueError):
    def __init__(self, **detail):
        self.detail = detail
        super().__init__("explicit value contradicts LDN direction")


def check_directions(track, vocabulary):
    vocab = vocabulary.VOCABULARY
    for layer in ("state", "event"):
        for index, entry in enumerate(track[layer]):
            value = entry.get("value")
            if value is None or "dir" not in entry:
                continue
            spec = vocab["families"][entry["family"]]
            axis = vocabulary.entry_timeline(entry, vocab).partition(".")[2] or None
            sign = vocabulary._entry_sign(entry, spec, axis)
            component = value[spec["axes"].index(axis)] if isinstance(value, list) else value
            if component * sign < 0:
                raise DirectionError(layer=layer, index=index, family=entry["family"],
                                     direction=entry["dir"], axis=axis, value=value,
                                     expected_sign="+" if sign > 0 else "-")


def check_track(source, track):
    if not (source / "strata" / "notes.py").is_file():
        raise FileNotFoundError(f"LDN source not found: {source}")
    sys.path.insert(0, str(source))
    from strata import notes, vocabulary
    notes.validate_track(track)
    check_directions(track, vocabulary)


def validate_notes(args):
    source = Path(args.source).resolve()
    track = json.loads(Path(args.notes).read_text(encoding="utf-8"))
    timeline = json.loads(Path(args.timeline).read_text(encoding="utf-8"))
    if timeline.get("hz") != 30 or track.get("hz") != 30 or track.get("n_frames") != timeline.get("n_frames"):
        raise ValueError("notes must match aligned timeline at 30 FPS")
    check_track(source, track)
    return {"status": "ok", "notes": str(Path(args.notes).resolve()), "n_frames": track["n_frames"]}


def run(args):
    paths = {name: Path(getattr(args, name)).resolve() for name in ("config", "checkpoint", "notes", "script")}
    for name, path in paths.items():
        if not path.is_file():
            raise FileNotFoundError(f"{name} file not found: {path}")
    with paths["config"].open("rb") as f:
        config = tomllib.load(f)["ldn"]
    source = Path(config["source"])
    if not source.is_absolute():
        source = paths["config"].parent / source
    source = source.resolve()
    if not (source / "strata" / "generate.py").is_file():
        raise FileNotFoundError(f"LDN source not found: {source}")
    notes = json.loads(paths["notes"].read_text(encoding="utf-8"))
    check_track(source, notes)
    try:
        import numpy as np
        import torch
        from strata import generate
    except ImportError as exc:
        raise RuntimeError(f"Missing LDN dependency: {exc}. Install official requirements in the project environment.") from exc
    if args.device.startswith("cuda") and not torch.cuda.is_available():
        raise RuntimeError("CUDA device unavailable; install a CUDA-enabled PyTorch and check the NVIDIA driver")
    script = json.loads(paths["script"].read_text(encoding="utf-8"))
    frames = notes["n_frames"]
    if not isinstance(frames, int) or isinstance(frames, bool) or frames <= 0:
        raise ValueError("notes n_frames must be a positive integer")
    if notes.get("hz") != 30:
        raise ValueError("notes hz must be 30")
    torch.set_grad_enabled(False)
    resources = generate.load(str(paths["checkpoint"]), args.device)
    if args.condition == 'directed':
        motion = generate.from_notes(resources, notes, script, args.seed)
    else:
        from strata import conditions as C, sampler as S, script as SC
        # Build the official empty-notes condition, including the training prior
        # rest row. No supplied note value can reach the sampler or projection.
        cond = C.notes_conditions(notes, resources.names, 'static_ref', None, C.load_constants())
        for key in cond:
            cond[key] = np.zeros_like(cond[key])
        cond['rest'] = np.asarray(resources.rest_null).copy()
        timing = SC.features(script, frames, lexical='viseme_v2')
        item = S.make_item(resources, {k: cond[k] for k in S.CONDITION_KEYS}, timing)
        if item['m_real'].any() or 'project' in item:
            raise ValueError('baseline unexpectedly contains motion constraints')
        motion = generate.post(S.ddim_sample(resources, [item], [args.seed], [0])[0][None], cond)[0]
    if motion.shape != (frames, 63) or not np.isfinite(motion).all():
        raise ValueError(f"Invalid motion: expected ({frames}, 63) finite values, got {motion.shape}")
    out = Path(args.out).resolve()
    if out.suffix.lower() != ".npz":
        raise ValueError("output must end in .npz")
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out, x=motion)
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    source_digest = hashlib.sha256()
    for file in sorted((source / "strata").rglob("*")):
        if file.is_file() and file.suffix in (".py", ".json"):
            source_digest.update(file.relative_to(source).as_posix().encode("utf-8") + b"\0")
            source_digest.update(file.read_bytes())
    result = {"status": "ok", "output": str(out), "frames": frames, "channels": 63,
              "seed": args.seed, "condition": args.condition, "device": args.device,
              "gpu": torch.cuda.get_device_name(torch.device(args.device)) if args.device.startswith("cuda") else None,
              "torch": torch.__version__, "numpy": np.__version__,
              "checkpoint": str(paths["checkpoint"]), "checkpoint_sha256": digest(paths["checkpoint"]),
              "notes": str(paths["notes"]), "notes_sha256": digest(paths["notes"]),
              "script": str(paths["script"]), "script_sha256": digest(paths["script"]),
              "config_sha256": digest(paths["config"]), "source": str(source),
              "source_sha256": source_digest.hexdigest(), "output_sha256": digest(out)}
    metadata = out.with_suffix(out.suffix + ".json")
    result["metadata"] = str(metadata)
    metadata.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result
