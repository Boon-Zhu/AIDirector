"""Encode the first official validation track into LDN notes and a script."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", type=Path, required=True)
parser.add_argument("--data", type=Path, required=True)
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
sys.path.insert(0, str(args.source.resolve()))
from strata import conditions, data, notes

root = args.data
clips = json.loads((root / "clips.json").read_text(encoding="utf-8"))
scripts = json.loads((root / "scripts.json").read_text(encoding="utf-8"))
info = json.loads((root / "names.json").read_text(encoding="utf-8"))
clip = next(c for c in clips if c["split"] == "val")
track = {"track_id": clip["track_id"], "clip_id": clip["clip_id"], **clip["meta"]}
with np.load(root / "curves_val.npz") as z:
    for key in data.ARRAYS:
        track[key] = z[f'{clip["index"]}__{key}']
script = scripts[clip["track_id"]]
full = conditions.encode_full_notes(track, script, info["names"], float(info["hz"]), conditions.load_constants())
args.out.mkdir(parents=True, exist_ok=True)
(args.out / "notes.json").write_text(json.dumps(notes.strip_text(full), ensure_ascii=False), encoding="utf-8")
(args.out / "script.json").write_text(json.dumps(script, ensure_ascii=False), encoding="utf-8")
print(json.dumps({"track_id": clip["track_id"], "frames": clip["n_frames"]}))
