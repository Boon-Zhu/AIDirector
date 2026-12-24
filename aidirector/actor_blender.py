"""Blender-side known-pose scene builder, invoked by actor.py."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

asset, output = sys.argv[sys.argv.index('--') + 1:]
output = Path(output)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=asset)

channels = '''browDownLeft browDownRight browInnerUp browOuterUpLeft browOuterUpRight
cheekPuff cheekSquintLeft cheekSquintRight eyeBlinkLeft eyeBlinkRight eyeLookDownLeft
eyeLookDownRight eyeLookInLeft eyeLookInRight eyeLookOutLeft eyeLookOutRight
eyeLookUpLeft eyeLookUpRight eyeSquintLeft eyeSquintRight eyeWideLeft eyeWideRight
jawForward jawLeft jawOpen jawRight mouthClose mouthDimpleLeft mouthDimpleRight
mouthFrownLeft mouthFrownRight mouthFunnel mouthLeft mouthLowerDownLeft mouthLowerDownRight
mouthPressLeft mouthPressRight mouthPucker mouthRight mouthRollLower mouthRollUpper
mouthShrugLower mouthShrugUpper mouthSmileLeft mouthSmileRight mouthStretchLeft
mouthStretchRight mouthUpperUpLeft mouthUpperUpRight noseSneerLeft noseSneerRight tongueOut'''.split()
face = bpy.data.objects['Face']
keys = face.data.shape_keys.key_blocks
missing = [name for name in channels if name not in keys]
unchanged = []
for name in channels:
    if name in keys and not any((a.co - b.co).length > 1e-6 for a, b in zip(keys[name].data, keys['Basis'].data)):
        unchanged.append(name)
report = {'channels': channels, 'missing': missing, 'unchanged': unchanged}
(output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
if missing or unchanged:
    raise RuntimeError('Incomplete or undeformed ARKit shape keys')

armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
# Set a fixed relaxed arm pose; no body bones are animated afterwards.
for name, angle in [('J_Bip_L_UpperArm', 65), ('J_Bip_R_UpperArm', -65)]:
    bone = armature.pose.bones[name]
    bone.rotation_mode = 'XYZ'
    bone.rotation_euler.z = math.radians(angle)
head = armature.pose.bones['J_Bip_C_Head']
head.rotation_mode = 'XYZ'
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 8
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.render.fps = 30
scene.world.color = (0.18, 0.18, 0.18)
scene.view_settings.view_transform = 'AgX'

def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat('-Z', 'Y').to_euler()

bpy.ops.object.camera_add(location=(0, 3.5, 1.48))
camera = bpy.context.object
aim(camera, (0, 0, 1.42))
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 0.86
scene.camera = camera
for location, energy, size in [((-2, 3, 3), 350, 4), ((2, 2, 2), 200, 3)]:
    bpy.ops.object.light_add(type='AREA', location=location)
    light = bpy.context.object
    light.data.energy = energy
    light.data.shape = 'DISK'
    light.data.size = size
    aim(light, (0, 0, 1.4))

poses = [
 ('neutral', {}, (0, 0, 0), (0, 0, 0)),
 ('blink', {'eyeBlinkLeft': 1, 'eyeBlinkRight': 1}, (0, 0, 0), (0, 0, 0)),
 ('smile', {'mouthSmileLeft': 1, 'mouthSmileRight': 1}, (0, 0, 0), (0, 0, 0)),
 ('jaw open', {'jawOpen': 1}, (0, 0, 0), (0, 0, 0)),
 ('frown', {'browDownLeft': 1, 'browDownRight': 1, 'mouthFrownLeft': 1, 'mouthFrownRight': 1}, (0, 0, 0), (0, 0, 0)),
 ('head translation', {}, (0.015, 0, 0), (0, 0, 0)),
 ('head rotation', {}, (0, 0, 0), (0, 0, 15)),
 ('gaze left', {}, (0, 0, 0), (0, 0, 0)),
 ('gaze right', {}, (0, 0, 0), (0, 0, 0)),
 ('gaze up', {}, (0, 0, 0), (0, 0, 0)),
 ('gaze down', {}, (0, 0, 0), (0, 0, 0)),
]
report['poses'] = [x[0] for x in poses]
eyes = [armature.pose.bones['J_Adj_L_FaceEye'], armature.pose.bones['J_Adj_R_FaceEye']]
for eye in eyes:
    eye.rotation_mode = 'XYZ'
iris_material = next(i for i, mat in enumerate(face.data.materials) if 'EyeIris' in mat.name)
iris_vertices = {index for polygon in face.data.polygons if polygon.material_index == iris_material for index in polygon.vertices}
iris_groups = {}
for eye in eyes:
    group = face.vertex_groups[eye.name].index
    iris_groups[eye.name] = [i for i in iris_vertices if any(g.group == group and g.weight > 0.5 for g in face.data.vertices[i].groups)]
    if not iris_groups[eye.name]:
        raise RuntimeError('Iris vertices not bound to ' + eye.name)
report['iris_camera_coordinates'] = {}
for i, (_, values, translation, rotation) in enumerate(poses):
    frame = i * 30 + 1
    scene.frame_set(frame)
    for name in channels:
        keys[name].value = values.get(name, 0)
        keys[name].keyframe_insert(data_path='value', frame=frame)
    head.location = translation
    head.rotation_euler = [math.radians(x) for x in rotation]
    head.keyframe_insert(data_path='location', frame=frame)
    head.keyframe_insert(data_path='rotation_euler', frame=frame)
    # Eye bones visibly rotate the irises; imported ARKit eye-look shapes alone
    # produce only a subtle eyelid deformation on this particular VRM.
    eye_rotation = {7: (0, 7, 0), 8: (0, -7, 0),
                    9: (5, 0, 0), 10: (-5, 0, 0)}.get(i, (0, 0, 0))
    for eye in eyes:
        eye.rotation_euler = [math.radians(x) for x in eye_rotation]
        eye.keyframe_insert(data_path='rotation_euler', frame=frame)
    bpy.context.view_layer.update()
    evaluated = face.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    coordinates = {}
    for name, indices in iris_groups.items():
        center = sum((mesh.vertices[j].co for j in indices), Vector()) / len(indices)
        point = camera.matrix_world.inverted() @ evaluated.matrix_world @ center
        coordinates[name] = [round(point.x, 6), round(point.y, 6)]
    evaluated.to_mesh_clear()
    report['iris_camera_coordinates'][poses[i][0]] = coordinates
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = str(output / ('pose-%02d.png' % (i + 1)))
    bpy.ops.render.render(write_still=True)
scene.frame_start = 1
scene.frame_end = len(poses) * 30
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(output / 'actor-scene.blend'))
(output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
