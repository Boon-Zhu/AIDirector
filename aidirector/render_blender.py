"""Blender-side LDN mapping and frame rendering."""
import json
import sys
from pathlib import Path

import bpy
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rig_blender import bind_vrm, configure_scene

out = Path(sys.argv[sys.argv.index('--') + 1])
payload = json.loads((out / 'input.json').read_text(encoding='utf-8'))
names, motion = payload['names'], payload['motion']
scene = bpy.context.scene
scene.frame_set(1)
face = bpy.data.objects['Face']
armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
head = armature.pose.bones['J_Bip_C_Head']
eyes = [armature.pose.bones['J_Adj_L_FaceEye'], armature.pose.bones['J_Adj_R_FaceEye']]
keys = face.data.shape_keys.key_blocks
neck_share = payload.get('neck_share', 0)
clamped, degenerate = bind_vrm(scene, face, armature, head, eyes, payload)
converted = configure_scene(scene, payload)

scene.frame_set(1)
report = {'frames': len(motion), 'fps': 30, 'input_sha256': payload['sha256'], 'shape_channels': names, 'neutral': 'index 0 is not a shape key', 'extra_shape_keys': [k.name for k in keys if k.name not in names], 'tongueOut': 'no source channel; set to zero', 'clamped_values': clamped, 'degenerate_rotation_frames': degenerate, 'translation_scale': payload['translation_scale'], 'gaze_scale': payload['gaze_scale']}
report.update(actor='vrm', processing=payload.get('finish', 'raw'), samples=scene.cycles.samples)
if payload.get('finish'):
    if neck_share:
        report['neck_share'] = neck_share
    report.update(finish=payload['finish'], diffuse_materials=converted)
    if 'expression_gain' in payload:
        report['expression_gain'] = payload['expression_gain']
if 'preview' in payload:
    report.update(preview=payload['preview'], rendered_frames=payload['preview']['range'][1]
                  - payload['preview']['range'][0] + 1, projection_size=[scene.render.resolution_x,
                                                                         scene.render.resolution_y])
(out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
if 'preview' in payload:
    first, last = payload['preview']['range']
    scene.frame_start, scene.frame_end = first + 1, last + 1
    scene.render.resolution_percentage = 50
else:
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'performance.blend'))
scene.render.filepath = str(out / 'frame-######.png')
bpy.ops.render.render(animation=True)

if 'preview' in payload:
    import runpy
    measure = runpy.run_path(str(Path(__file__).with_name('projection_blender.py')))['measure']
    rows = measure(scene, face, armature, head, eyes, names, payload['preview'])
    (out / 'projection.json').write_text(json.dumps(rows, allow_nan=False), encoding='utf-8')
