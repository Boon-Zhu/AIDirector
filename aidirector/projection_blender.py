"""Measure evaluated vertices after rendering, without saving pose overrides."""
import math

import bpy
import numpy as np


def measure(scene, face, armature, head, eyes, names, preview):
    mesh = face.data
    regions = {}
    for name, token in preview['regions'].items():
        slots = {i for i, mat in enumerate(mesh.materials) if mat and token in mat.name}
        ids = sorted({v for poly in mesh.polygons if poly.material_index in slots for v in poly.vertices})
        if not ids:
            raise ValueError(f'empty region: {name}')
        regions[name] = ids

    graph = bpy.context.evaluated_depsgraph_get()
    camera = scene.camera
    width, height = scene.render.resolution_x, scene.render.resolution_y
    projection = camera.calc_matrix_camera(graph, x=width, y=height,
                                           scale_x=scene.render.pixel_aspect_x,
                                           scale_y=scene.render.pixel_aspect_y)
    view = projection @ camera.matrix_world.normalized().inverted()
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)

    def project(transform):
        bpy.context.view_layer.update()
        obj = face.evaluated_get(graph)
        if len(obj.data.vertices) != len(mesh.vertices):
            raise ValueError('diagnostic regions require unchanged mesh topology')
        obj.data.vertices.foreach_get('co', coords)
        matrix = np.array(transform @ obj.matrix_world)
        result = {}
        for name, ids in regions.items():
            clip = coords.reshape(-1, 3)[ids] @ matrix.T[:3] + matrix[:, 3]
            result[name] = clip[:, :2] / clip[:, 3:] * [width / 2, height / 2]
        return result

    first, last = preview['range']
    rows = []
    previous = None
    for frame in range(max(0, first - 1), last + 1):
        scene.frame_set(frame + 1)
        world = armature.matrix_world
        orientation = (world @ head.matrix).to_quaternion()
        local = view @ world @ head.bone.matrix_local @ head.matrix.inverted() @ world.inverted()
        poses = {}
        if regions:
            poses['screen'] = project(view)
            poses['local'] = project(local)
            # Temporarily override the keyed pose. frame_set restores all keyed values.
            gaze = [eye.rotation_euler.copy() for eye in eyes]
            for eye in eyes:
                eye.rotation_euler = (0, 0, 0)
            poses['shapes'] = project(local)
            for eye, angles in zip(eyes, gaze):
                eye.rotation_euler = angles
            for name in names[1:]:
                mesh.shape_keys.key_blocks[name].value = 0
            poses['eyes'] = project(local)
        row = dict(frame=frame, head_step_deg=None, regions={})
        if previous is not None:
            step = previous.rotation_difference(orientation)
            row['head_step_deg'] = math.degrees(2 * math.atan2(math.hypot(step.x, step.y, step.z), abs(step.w)))
            for name, ids in regions.items():
                metrics = row['regions'][name] = dict(vertices=len(ids))
                for mode, points in poses.items():
                    delta = points[name] - prior[mode][name]
                    metrics[mode] = dict(max_px=float(np.linalg.norm(delta, axis=1).max()),
                                         center_px=float(np.linalg.norm(delta.mean(axis=0))))
        if frame >= first:
            rows.append(row)
        previous, prior = orientation, poses
    return rows
