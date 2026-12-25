"""Inspect the public .blend artifact from a known-pose render."""
import json
import sys
import bpy
from mathutils import Vector

scene = bpy.context.scene
face = bpy.data.objects['Face']
armature = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
head = armature.pose.bones['J_Bip_C_Head']
camera = scene.camera
material = next(i for i, mat in enumerate(face.data.materials) if 'EyeIris' in mat.name)
vertices = {i for polygon in face.data.polygons if polygon.material_index == material for i in polygon.vertices}
group = face.vertex_groups['J_Adj_L_FaceEye'].index
indices = [i for i in vertices if any(g.group == group and g.weight > .5 for g in face.data.vertices[i].groups)]
frames = []
baseline = None
for frame in range(scene.frame_start, scene.frame_end + 1):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    evaluated = face.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    center = sum((mesh.vertices[j].co for j in indices), Vector()) / len(indices)
    iris = camera.matrix_world.inverted() @ evaluated.matrix_world @ center
    evaluated.to_mesh_clear()
    head_pos = camera.matrix_world.inverted() @ armature.matrix_world @ head.head
    world_rotation = (armature.matrix_world @ head.matrix).to_3x3().normalized()
    if baseline is None:
        baseline = world_rotation.copy()
    camera_rotation = camera.matrix_world.to_3x3().normalized()
    relative = camera_rotation.inverted() @ world_rotation @ baseline.inverted() @ camera_rotation
    rotated_right = relative @ Vector((1, 0, 0))
    frames.append({'neck_angle': head.parent.matrix_basis.to_quaternion().angle,
                   'shoulder': list(armature.pose.bones['J_Bip_L_Shoulder'].head),
                   'head_angle': (world_rotation @ head.bone.matrix_local.to_3x3().inverted()
                                  @ armature.matrix_world.to_3x3().normalized().inverted()).to_quaternion().angle,
                   'rotated_right': list(rotated_right), 'jaw': face.data.shape_keys.key_blocks['jawOpen'].value, 'head': list(head_pos), 'iris': list(iris), 'rotation': list(head.rotation_quaternion)})
print('INSPECT_JSON=' + json.dumps({'frames': frames, 'fps': scene.render.fps, 'end': scene.frame_end}))
