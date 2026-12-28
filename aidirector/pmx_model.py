"""Read the geometry, rig and morph sections of PMX 2.0/2.1."""
import io
import struct
from types import SimpleNamespace

import numpy as np


def parse(data):
    stream = io.BytesIO(data)

    def take(size):
        if size < 0 or size > len(data) - stream.tell():
            raise ValueError(f'invalid PMX length at byte {stream.tell()}')
        return stream.read(size)

    def number(fmt='i'):
        return struct.unpack('<' + fmt, take(struct.calcsize('<' + fmt)))[0]

    def count():
        n = number()
        if not 0 <= n <= len(data):
            raise ValueError(f'invalid PMX count at byte {stream.tell()}')
        return n

    if take(4) != b'PMX ' or round(number('f'), 3) not in (2., 2.1) or number('B') != 8:
        raise ValueError('expected PMX 2.0 or 2.1')
    encoding, uv, vertex, texture, material, bone, morph, rigid = take(8)
    if encoding > 1 or uv > 4 or set((vertex, texture, material, bone, morph, rigid)) - {1, 2, 4}:
        raise ValueError('unsupported PMX header')

    def string():
        return take(count()).decode('utf8' if encoding else 'utf-16le')

    def index(size):
        return number({1: 'b', 2: 'h', 4: 'i'}[size])

    for _ in range(4):
        string()
    points, skin = [], []
    for _ in range(count()):
        points.append(take(32))
        take(16 * uv)
        kind = number('B')
        if kind > 4:
            raise ValueError('invalid PMX skinning type')
        ids = [index(bone) for _ in range((1, 2, 4, 2, 4)[kind])]
        weights = [1.] if not kind else [number('f') for _ in range(4 if len(ids) == 4 else 1)]
        if len(ids) == 2:
            weights.append(1 - weights[0])
        skin.append(list(zip(ids, weights)))
        take(40 if kind == 3 else 4)
    points = np.frombuffer(b''.join(points), '<f4').reshape(-1, 8)
    faces = np.frombuffer(take(count() * vertex), f'<u{vertex}').astype('int64')
    if len(faces) % 3 or np.any(faces >= len(points)) or not np.isfinite(points).all():
        raise ValueError('invalid vertex data or triangle index')
    textures = [string() for _ in range(count())]
    materials = []
    for _ in range(count()):
        name = string()
        string()
        take(12)
        alpha = number('f')
        take(49)
        tex = index(texture)
        take(texture + 1)
        take(1 if number('B') else texture)
        string()
        size = count()
        if size % 3 or not -1 <= tex < len(textures):
            raise ValueError(f'invalid material range or texture index: {name}')
        materials.append((name, tex, size, alpha))
    if sum(row[2] for row in materials) != len(faces):
        raise ValueError('material ranges do not cover mesh')
    bones, parents = [], []
    for _ in range(count()):
        name = string()
        string()
        bones.append((name, struct.unpack('<3f', take(12))))
        parents.append(index(bone))
        take(4)
        flags = number('H')
        take(bone if flags & 1 else 12)
        for mask, size in [(768, bone + 4), (1024, 12), (2048, 24), (8192, 4)]:
            if flags & mask:
                take(size)
        if flags & 32:
            take(bone + 8)
            for _ in range(count()):
                take(bone)
                if number('B'):
                    take(24)
    for start in range(len(bones)):
        seen = set()
        i = start
        while i != -1:
            if i in seen or not 0 <= i < len(bones):
                raise ValueError(f'invalid bone hierarchy at {start}')
            seen.add(i)
            i = parents[i]
    for i, row in enumerate(skin):
        if any(not np.isfinite(w) or not 0 <= w <= 1 or (w and not 0 <= b < len(bones)) for b, w in row):
            raise ValueError(f'invalid bone weight at vertex {i}')
    deltas, types = {}, {}
    sizes = [morph + 4, vertex + 12, bone + 28, *([vertex + 16] * 5),
             material + 113, morph + 4, rigid + 25]
    for _ in range(count()):
        name = string()
        string()
        panel, kind = take(2)
        n = count()
        if kind >= len(sizes) or name in types:
            raise ValueError(f'unsupported or duplicate morph: {name}')
        types[name] = (panel, kind, n)
        buf = take(n * sizes[kind])
        if kind == 1:
            rows = np.frombuffer(buf, [('index', f'<u{vertex}'), ('xyz', '<f4', 3)])
            if np.any(rows['index'] >= len(points)) or not np.isfinite(rows['xyz']).all():
                raise ValueError(f'invalid vertex index or displacement: {name}')
            deltas[name] = (rows['index'], rows['xyz'])
    return SimpleNamespace(points=points, faces=faces, skin=skin, textures=textures,
                           materials=materials, bones=bones, parents=parents, types=types, deltas=deltas)


def brow_change(points, moved, indices):
    """Mean vertical displacement at inner and outer thirds in PMX units."""
    x = np.abs(points[indices, 0])
    if len(x) < 2 or np.ptp(x) == 0:
        return None
    y = moved[indices, 1] - points[indices, 1]
    offset = (x - x.min()) / np.ptp(x)
    inner, outer = offset <= 1/3, offset >= 2/3
    return dict(inner=float(y[inner].mean()), outer=float(y[outer].mean()),
                samples=[int(inner.sum()), int(outer.sum())])
