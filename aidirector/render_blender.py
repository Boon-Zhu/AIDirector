"""Blender-side LDN mapping and frame rendering."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

out = Path(sys.argv[sys.argv.index('--') + 1])
payload = json.loads((out / 'input.json').read_text(encoding='utf-8'))
names, motion = payload['names'], payload['motion']
scene = bpy.context.scene
scene.frame_set(1)
face = bpy.data.objects['Face']
keys = face.data.shape_keys.key_blocks
missing = [name for name in names[1:] if name not in keys]
if missing:
    raise RuntimeError('Missing shape keys: ' + ', '.join(missing))
face.data.shape_keys.animation_data_clear()
armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
armature.animation_data_clear()
head = armature.pose.bones['J_Bip_C_Head']
eyes = [armature.pose.bones['J_Adj_L_FaceEye'], armature.pose.bones['J_Adj_R_FaceEye']]
head.rotation_mode = 'QUATERNION'
for eye in eyes:
    eye.rotation_mode = 'XYZ'
# Camera coordinates are x right, y up, z towards camera. Convert the
# camera-space rotation and translation to the head bone's rest basis.
cam = scene.camera.matrix_world.to_3x3().normalized()
rest = (armature.matrix_world.to_3x3() @ head.bone.matrix_local.to_3x3()).normalized()
change = rest.inverted() @ cam
clamped = 0
degenerate = []
for index, values in enumerate(motion):
    frame = index + 1
    for channel, name in enumerate(names[1:], 1):
        value = max(0.0, min(1.0, values[channel]))
        clamped += value != values[channel]
        keys[name].value = value
        keys[name].keyframe_insert('value', frame=frame)
    if 'tongueOut' in keys:
        keys['tongueOut'].value = 0.0
    head.location = change @ Vector(values[52:55]) * payload['translation_scale']
    a, b = Vector(values[55:58]), Vector(values[58:61])
    if a.length < 1e-8:
        rotation = Matrix.Identity(3)
        degenerate.append(frame)
    else:
        a.normalize()
        b -= a * a.dot(b)
        if b.length < 1e-8:
            rotation = Matrix.Identity(3)
            degenerate.append(frame)
        else:
            b.normalize()
            rotation = Matrix((a, b, a.cross(b))).transposed()
    head.rotation_quaternion = (change @ rotation @ change.inverted()).to_quaternion()
    head.keyframe_insert('location', frame=frame)
    head.keyframe_insert('rotation_quaternion', frame=frame)
    # The calibrated actor validation shows positive local X moves the irises
    # up, and positive local Y moves them to the right of the image.
    for eye in eyes:
        eye.rotation_euler = (values[61] * payload['gaze_scale'], values[62] * payload['gaze_scale'], 0)
        eye.keyframe_insert('rotation_euler', frame=frame)
scene.frame_start, scene.frame_end = 1, len(motion)
scene.render.fps, scene.render.fps_base = 30, 1.0
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1920, 1080, 100
scene.cycles.samples = payload['samples']
scene.render.image_settings.file_format = 'PNG'
scene.frame_set(1)
report = {'frames': len(motion), 'fps': 30, 'input_sha256': payload['sha256'], 'shape_channels': names, 'neutral': 'index 0 is not a shape key', 'extra_shape_keys': [k.name for k in keys if k.name not in names], 'tongueOut': 'no source channel; set to zero', 'clamped_values': clamped, 'degenerate_rotation_frames': degenerate, 'translation_scale': payload['translation_scale'], 'gaze_scale': payload['gaze_scale']}
(out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'performance.blend'))
for frame in range(1, len(motion) + 1):
    scene.frame_set(frame)
    scene.render.filepath = str(out / ('frame-%06d.png' % frame))
    bpy.ops.render.render(write_still=True)
