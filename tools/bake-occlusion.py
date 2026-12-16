"""Bake short-range ambient occlusion for export-yu7.py's uncompressed GLB.

blender -b --factory-startup --python-exit-code 1 -P tools/bake-occlusion.py -- assets/yu7-raw.glb occlusion.json
One linear, unsigned byte per POSITION, indexed by the original mesh number.
"""

import base64
import json
import math
import struct
import sys
from pathlib import Path

from mathutils import Vector
from mathutils.bvhtree import BVHTree


def bakeOcclusion(source, destination):
    glb = source.read_bytes()
    magic, version, size, jsonSize = struct.unpack_from('<4sIII', glb)
    if magic != b'glTF' or version != 2 or size != len(glb):
        raise ValueError('Expected a glTF 2.0 binary')
    header = json.loads(glb[20:20 + jsonSize])
    payload = memoryview(glb)[28 + jsonSize:]

    def stream(index, kind):
        accessor = header['accessors'][index]
        section = header['bufferViews'][accessor['bufferView']]
        if 'byteStride' in section or accessor['componentType'] != (5126 if kind == '3f' else 5125):
            raise ValueError('Bake the raw, tightly packed export before Meshopt compression')
        start = section['byteOffset']
        return struct.iter_unpack('<' + kind, payload[start:start + section['byteLength']])

    # AI modified: skip all light sources, glass and hairline stitching as blockers.
    # The latter sit directly on the leather and can leave an aliasing stripe when sampled sparsely.
    points, faces, receivers = [], [], {}
    shades = {}
    for i, mesh in enumerate(header['meshes']):
        primitive, = mesh['primitives']
        finish = header['materials'][primitive['material']]
        material = finish['name']
        position = primitive['attributes']['POSITION']
        if (finish.get('alphaMode') == 'BLEND' or any(finish.get('emissiveFactor', []))
                or material.startswith(('13 ', '14 ')) or 'stitch' in material or 'thread' in material):
            shades[i] = bytes([255]) * header['accessors'][position]['count']
            continue
        offset = len(points)
        points.extend(Vector(xyz) for xyz in stream(position, '3f'))
        first = len(faces)
        indices = (offset + idx for idx, in stream(primitive['indices'], 'I'))
        faces.extend(zip(indices, indices, indices, strict=True))
        receivers[i] = (offset, len(points), first, len(faces), primitive['attributes']['NORMAL'], material)

    # Each concentric ring represents the area of its corresponding disc annulus.
    # A shared pattern keeps the large painted surfaces noise-free under a moving camera.
    rays = []
    for count, phase in [(4, 0), (8, 0.5), (12, 0.25)]:
        radius = math.sqrt((len(rays) + count / 2) / 24)
        for j in range(count):
            a = math.tau * (j + phase) / count
            rays.append(Vector((radius * math.cos(a), radius * math.sin(a), math.sqrt(1 - radius * radius))))

    tree = BVHTree.FromPolygons(points, faces, all_triangles=True)
    castRay = tree.ray_cast
    pole = Vector((0, 0, 1))
    print(f'Baking {len(points)} vertices against {len(faces)} triangles', flush=True)
    for i, (start, end, first, last, normalIndex, material) in receivers.items():
        # Centimetre-scale falloff prevents ghost shadows from the removed roof in the cutaway.
        isPaint = material.startswith('01 ')
        radius = 0.105 if isPaint else 0.17
        strength = 0.42 if isPaint else 0.73
        occlusion = []
        for index, xyz in enumerate(stream(normalIndex, '3f'), start):
            normal = Vector(xyz)
            origin = points[index] + normal * 0.0012
            basis = pole.rotation_difference(normal).to_matrix()
            coverage = 0.0
            for ray in rays:
                distance = castRay(origin, basis @ ray, radius)[3]
                if distance is not None:
                    coverage += (1 - distance / radius) ** 2
            occlusion.append(coverage / len(rays))

        # Relax only shared vertices on the same surface. Sharp split normals remain separate.
        sums = [0.0] * len(occlusion)
        counts = [0] * len(occlusion)
        for triangle in faces[first:last]:
            a, b, c = (v - start for v in triangle)
            total = occlusion[a] + occlusion[b] + occlusion[c]
            for v in (a, b, c):
                sums[v] += total
                counts[v] += 3
        shades[i] = bytes(round(255 * (1 - strength * (0.5 * blocked + 0.5 * total / max(1, count))))
                          for blocked, total, count in zip(occlusion, sums, counts))
        if end - start > 10000:
            print(i, material, len(shades[i]), round(sum(shades[i]) / len(shades[i]), 1), flush=True)

    encoded = {i: base64.b64encode(shades[i]).decode('ascii') for i in range(len(header['meshes']))}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(encoded, separators=(',', ':')))
    print('Baked', len(encoded), 'meshes to', destination)


if __name__ == '__main__':
    sourceFile, outputFile = sys.argv[sys.argv.index('--') + 1:]
    bakeOcclusion(Path(sourceFile), Path(outputFile))
