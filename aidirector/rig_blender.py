"""Blender rig math. The caller supplies rest bases, pose bones and actor scales."""
import bpy
from mathutils import Matrix, Quaternion, Vector


def apply_gaze(eyes, pitch, yaw, frame):
    for eye in eyes:
        eye.rotation_euler = (pitch, yaw, 0)
        eye.keyframe_insert('rotation_euler', frame=frame)


def apply_head(head, neck, change, neck_change, neck_share, values, scale, frame):
    degenerate = []
    head.location = change @ Vector(values[52:55]) * scale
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
    if neck_share:
        # Take a fraction in camera space, then give the head only the residual.
        partial = Quaternion().slerp(rotation.to_quaternion(), neck_share).to_matrix()
        neck.rotation_quaternion = (neck_change @ partial @ neck_change.inverted()).to_quaternion()
        neck.keyframe_insert('rotation_quaternion', frame=frame)
        rotation = partial.transposed() @ rotation
    head.rotation_quaternion = (change @ rotation @ change.inverted()).to_quaternion()
    head.keyframe_insert('location', frame=frame)
    head.keyframe_insert('rotation_quaternion', frame=frame)
    return bool(degenerate)


def bind_vrm(scene, face, armature, head, eyes, payload):
    names, motion = payload['names'], payload['motion']
    keys = face.data.shape_keys.key_blocks
    missing = [name for name in names[1:] if name not in keys]
    if missing:
        raise RuntimeError('Missing shape keys: ' + ', '.join(missing))
    face.data.shape_keys.animation_data_clear()
    armature.animation_data_clear()
    head.rotation_mode = 'QUATERNION'
    for eye in eyes:
        eye.rotation_mode = 'XYZ'
    # Camera coordinates are x right, y up, z towards camera. Convert the
    # camera-space rotation and translation to the head bone's rest basis.
    cam = scene.camera.matrix_world.to_3x3().normalized()
    rest = (armature.matrix_world.to_3x3() @ head.bone.matrix_local.to_3x3()).normalized()
    change = rest.inverted() @ cam
    neck_share = payload.get('neck_share', 0)
    neck = neck_change = None
    if neck_share:
        neck = head.parent
        if neck is None or neck.name != 'J_Bip_C_Neck':
            raise ValueError('expected a direct neck parent for the calibrated actor')
        neck.rotation_mode = 'QUATERNION'
        neck_rest = (armature.matrix_world.to_3x3() @ neck.bone.matrix_local.to_3x3()).normalized()
        neck_change = neck_rest.inverted() @ cam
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
        if apply_head(head, neck, change, neck_change, neck_share, values,
                      payload['translation_scale'], frame):
            degenerate.append(frame)
        apply_gaze(eyes, values[61] * payload['gaze_scale'], values[62] * payload['gaze_scale'], frame)
    return clamped, degenerate


def configure_scene(scene, payload):
    motion = payload['motion']
    converted = []
    scene.frame_start, scene.frame_end = 1, len(motion)
    scene.render.fps, scene.render.fps_base = 30, 1.0
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1920, 1080, 100
    scene.cycles.samples = payload['samples']
    scene.render.image_settings.file_format = 'PNG'
    if payload.get('finish'):
        converted = convert_skin()
        for obj in scene.objects:
            if obj.type == 'LIGHT' and obj.data.type == 'AREA':
                obj.data.energy = 240 if obj.location.x < 0 else 48
                obj.data.size = 2.1 if obj.location.x < 0 else 3
        scene.render.use_persistent_data = True
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.image_settings.compression = 15
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 1
        if payload.get('cuda'):
            prefs = bpy.context.preferences.addons['cycles'].preferences
            prefs.compute_device_type = 'CUDA'
            prefs.get_devices()
            for device in prefs.devices:
                device.use = device.type == 'CUDA'
            if not any(d.use for d in prefs.devices):
                raise RuntimeError('CUDA requested but unavailable')
            scene.cycles.device = 'GPU'
    return converted


def convert_skin():
    # Convert the unlit VRM skin only, preserving texture and alpha connections.
    converted = []
    for material in bpy.data.materials:
        if not material.name.endswith('_SKIN') or not material.node_tree:
            continue
        tree = material.node_tree
        for node in list(tree.nodes):
            if node.type != 'EMISSION' or not node.inputs[0].is_linked:
                continue
            diffuse = tree.nodes.new('ShaderNodeBsdfDiffuse')
            tree.links.new(node.inputs[0].links[0].from_socket, diffuse.inputs[0])
            for link in list(node.outputs[0].links):
                tree.links.new(diffuse.outputs[0], link.to_socket)
            converted.append(material.name)
    if not any('Face' in name for name in converted):
        raise ValueError('expected unlit VRM face material')
    return converted
