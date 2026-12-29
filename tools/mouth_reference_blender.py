"""Blender background script for the default actor. Pass names.json and a new output directory after --."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "aidirector"))
from rig_blender import bind_vrm
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mouth_study import closure, reference


def render(names_file, root, probe="reference"):
    names = json.loads(names_file.read_bytes())["names"]
    poses = {"reference": reference, "closure": lambda: closure(True)}[probe]()
    scene = bpy.context.scene
    scene.frame_set(1)
    face = bpy.data.objects["Face"]
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    bones = arm.pose.bones
    keys = face.data.shape_keys.key_blocks
    if probe == "reference" and "tongueOut" in keys:
        for level in (.25, .5, 1):
            poses[f"tongueOut {level}"] = {"tongueOut": level}
    used = set().union(*poses.values())
    if used - set(names) - {"tongueOut"}:
        raise ValueError("Missing input channels")
    motion = [[w.get(k, 0) for k in names] + [0]*3 + [1, 0, 0, 0, 1, 0, 0, 0]
              for w in poses.values()]
    bind_vrm(scene, face, arm, bones["J_Bip_C_Head"],
             [bones["J_Adj_L_FaceEye"], bones["J_Adj_R_FaceEye"]],
             dict(names=names, motion=motion, neck_share=.28, translation_scale=0, gaze_scale=1))
    root.mkdir(parents=True)
    (root / "poses.json").write_text(json.dumps(poses))
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.camera.data.ortho_scale = .224
    scene.camera.location.z += .010
    scene.cycles.samples = 12
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "PNG"
    meshes = {}
    for i, weights in enumerate(poses.values()):
        scene.frame_set(i+1)
        if "tongueOut" in keys:
            keys["tongueOut"].value = weights.get("tongueOut", 0)
        bpy.context.view_layer.update()
        for k in used:
            if abs(keys[k].value - weights.get(k, 0)) > 1e-5:
                raise ValueError((i, k))
        obj = face.evaluated_get(bpy.context.evaluated_depsgraph_get())
        meshes[str(i)] = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
        scene.render.filepath = str(root / f"{i:04}.png")
        bpy.ops.render.render(write_still=True)
    np.savez(root / "mesh.npz", **meshes)


names_path, output, *options = sys.argv[sys.argv.index("--")+1:]
render(Path(names_path).resolve(), Path(output).resolve(), *options)
