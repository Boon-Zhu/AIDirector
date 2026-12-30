"""Render private PMX pose jobs using the calibrated scene camera."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pmx_model import parse
from rig_blender import apply_gaze, apply_head


def material(name, path):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(path), check_existing=True)
    shader = tree.nodes.new('ShaderNodeEmission')
    mix = tree.nodes.new('ShaderNodeMixShader')
    link = tree.links.new
    link(tex.outputs[0], shader.inputs[0])
    link(tex.outputs[1], mix.inputs[0])
    link(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0], mix.inputs[1])
    link(shader.outputs[0], mix.inputs[2])
    link(mix.outputs[0], tree.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    return mat


def build(scene, model, job, root):
    neck, head, left, right = pivots = job['pivots']
    bones = dict(model.bones)
    scale = job['scale']
    origin = job['height'] - bones[left][1] * scale
    basis = np.array([-scale, -scale, scale])
    points = model.points[:, [0, 2, 1]] * basis + [0, 0, origin]
    mesh = bpy.data.meshes.new('PMX')
    actor = bpy.data.objects.new('Actor', mesh)
    scene.collection.objects.link(actor)
    triangles, indices = [], []
    start = 0
    for name, tex, size, alpha in model.materials:
        faces = model.faces[start:start + size].reshape(-1, 3)
        start += size
        if not alpha or name in job['hide']:
            continue
        image = root / 'eye.png' if name == job['layers'][0] else job['textures'][tex]
        indices.extend([len(mesh.materials)] * len(faces))
        triangles.extend(faces[:, ::-1].tolist())
        mesh.materials.append(material(name, image))
    mesh.from_pydata(points.tolist(), [], triangles)
    mesh.polygons.foreach_set('material_index', np.array(indices, 'i'))
    uv = model.points[np.array(triangles).ravel(), 6:].copy()
    uv[:, 1] = 1 - uv[:, 1]
    mesh.uv_layers.new().data.foreach_set('uv', uv.ravel())
    mesh.update()
    rig = bpy.data.armatures.new('Pose')
    arm = bpy.data.objects.new('Pose', rig)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for name, parent in zip(pivots, [None, neck, head, head]):
        bone = rig.edit_bones.new(name)
        x, y, z = bones[name]
        bone.head = (-scale * x, -scale * z, origin + scale * y)
        bone.tail = bone.head + Vector((0, 0, .04))
        if parent:
            bone.parent = rig.edit_bones[parent]
    rig.edit_bones.new('fixed').tail = (0, 0, .1)
    bpy.ops.object.mode_set(mode='OBJECT')
    groups = {n: actor.vertex_groups.new(name=n) for n in [*pivots, 'fixed']}
    for i, row in enumerate(model.skin):
        for idx, weight in row:
            if weight <= 0:
                continue
            while idx >= 0 and model.bones[idx][0] not in pivots:
                idx = model.parents[idx]
            groups[model.bones[idx][0] if idx >= 0 else 'fixed'].add([i], weight, 'ADD')
    actor.modifiers.new('Skin', 'ARMATURE').object = arm
    actor.shape_key_add(name='Basis')
    keys = {}
    for name in job['keys']:
        idx, delta = model.deltas[name]
        posed = points.copy()
        posed[idx] += delta[:, [0, 2, 1]] * basis
        keys[name] = actor.shape_key_add(name=name, from_mix=False)
        keys[name].data.foreach_set('co', posed.astype('f').ravel())
    return keys, [arm.pose.bones[n] for n in pivots]


def render(root):
    job = json.loads((root / 'job.json').read_bytes())
    model = parse(Path(job['file']).read_bytes())
    scene = bpy.context.scene
    for obj in scene.objects:
        if obj.type == 'MESH':
            obj.hide_render = True
    keys, (neck, head, *eyes) = build(scene, model, job, root)
    portrait = job.get('framing') == 'head-shoulders'
    scene.camera.data.ortho_scale = .46 if portrait else .224
    scene.camera.location.z += -.026 if portrait else .010
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    if job.get('expression_preview'):
        scene.render.use_persistent_data = True
        scene.cycles.samples = 8
        scene.cycles.use_denoising = False
        scene.render.image_settings.compression = 10
        devices = bpy.context.preferences.addons['cycles'].preferences
        if 'CUDA' in {item[0] for item in devices.get_device_types(bpy.context)}:
            devices.compute_device_type = 'CUDA'
            devices.refresh_devices()
            if any(d.type == 'CUDA' for d in devices.devices):
                for device in devices.devices:
                    device.use = device.type == 'CUDA'
                scene.cycles.device = 'GPU'
    scene.view_settings.view_transform = 'Standard'
    for eye in eyes:
        eye.rotation_mode = 'XYZ'
    head.rotation_mode = neck.rotation_mode = 'QUATERNION'
    cam = scene.camera.matrix_world.to_3x3().normalized()
    change = head.bone.matrix_local.to_3x3().inverted() @ cam
    neutral = [0.] * 55 + [1, 0, 0, 0, 1, 0, 0, 0]
    for frame, pose in enumerate(job['poses'], 1):
        scene.frame_set(frame)
        values = pose.get('motion', neutral)
        if apply_head(head, neck, change, change, .28, values, 0, frame):
            raise ValueError(f'degenerate rotation at frame {frame}')
        apply_gaze(eyes, values[61], pose['weights'].get('gaze', values[62]), frame)
        for name, key in keys.items():
            key.value = pose['weights'].get(name, 0.)
        bpy.context.view_layer.update()
        scene.render.filepath = str(root / pose['image'])
        bpy.ops.render.render(write_still=True)
    (root / 'camera.json').write_text(json.dumps(dict(matrix=[list(row) for row in scene.camera.matrix_world],
        scale=scene.camera.data.ortho_scale, samples=scene.cycles.samples, resolution=[512, 512])))


render(Path(sys.argv[sys.argv.index('--') + 1]))
