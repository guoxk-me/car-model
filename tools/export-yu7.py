"""Run in a fresh Blender background process with xiaomi-yu7.blend loaded.

Example: blender -b xiaomi-yu7.blend --python-exit-code 1 -P tools/export-yu7.py
The original Blender file is never saved. Output is in metres, Y up, nose at -X.
"""

import json
import struct
from array import array
from collections import defaultdict
from pathlib import Path

import bpy

output = Path(__file__).resolve().parents[1] / 'assets' / 'yu7-raw.glb'
scenes = sorted(bpy.data.scenes, key=lambda scene: scene.name)
assert [scene.name[:2] for scene in scenes] == ['01', '02', '03', '04', '05']
assert bpy.context.scene == scenes[0], 'Export the complete car in scene 01'
vehicle = [obj for obj in scenes[0].objects if obj.type in {'MESH', 'CURVE', 'FONT'}
           and not any(group.name.startswith('05 ') for group in obj.users_collection)]

# AI modified: reduce tessellation of tiny seams, trim and fasteners, not the car's reflection surfaces.
for part in vehicle:
    if part.type == 'CURVE':
        part.data.bevel_resolution = min(part.data.bevel_resolution, 1 if part.data.bevel_depth > .003 else 0)
    elif part.type == 'FONT':
        part.data.resolution_u = 3
        part.data.bevel_resolution = 0
    else:
        for modifier in part.modifiers:
            if modifier.type == 'BEVEL':
                modifier.segments = min(modifier.segments, 2 if modifier.width > .0025 else 1)
        if len(part.data.vertices) == 762 and max(part.dimensions) < .12:
            part.modifiers.new('Sensor and bolt detail', 'DECIMATE').ratio = .15

# AI modified: preserve the five linked Blender scenes in a single shared mesh set.
masks = defaultdict(int)
for bit, scene in enumerate(scenes):
    for obj in scene.objects:
        masks[obj.name] |= 1 << bit

# Blender's custom glass and colour ramps need a portable metallic-roughness approximation.
glass = {
    '05a': ([.052, .079, .080], .35),
    '05b': ([.025, .045, .048], .51),
    '05c': ([.014, .023, .033], .72),
    '05d': ([.21, .28, .36], .16),
    '05e': ([.074, .080, .096], .24),
}


def captureFinish(finish, name):
    code = name.split()[0]
    rgb = list(finish.diffuse_color[:3])
    shader = next((node for node in finish.node_tree.nodes if node.type == 'BSDF_PRINCIPLED'), None)
    settings = {'name': name, 'doubleSided': True}
    alpha = 1
    if code in glass:
        rgb, alpha = glass[code]
        settings['alphaMode'] = 'BLEND'
        metal, rough = .26, .12
    elif code == '01':
        metal, rough = .63, .23
    else:
        metal = shader.inputs['Metallic'].default_value
        rough = shader.inputs['Roughness'].default_value
        strength = shader.inputs['Emission Strength'].default_value
        if strength > 0:
            settings['emissiveFactor'] = [min(1, channel * min(1, strength)) for channel in rgb]
    settings['pbrMetallicRoughness'] = {
        'baseColorFactor': [*rgb, alpha],
        'metallicFactor': metal,
        'roughnessFactor': rough,
    }
    return settings


materials = {}
# Index each group by its visibility and finish. Preserve split normals at bevels and sharp edges.
batches = defaultdict(lambda: (array('f'), array('f'), array('I')))
graph = bpy.context.evaluated_depsgraph_get()
for part in vehicle:
    evaluated = part.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    world = evaluated.matrix_world
    normalMatrix = world.to_3x3().inverted().transposed()
    wheel = any(group.name.startswith('04 ') for group in part.users_collection)
    mask = masks[part.name]
    slots = []
    for finish in mesh.materials:
        name = finish.name
        # Wheel controls must not tint the emblems, air vents or dashboard trim.
        if wheel and name.startswith('07 '):
            name = 'Wheel | Machined alloy'
        if wheel and name.startswith('08 '):
            name = 'Wheel | Graphite'
        if name not in materials:
            materials[name] = captureFinish(finish, name)
        slots.append(({}, batches[mask, name]))
    points = [world @ vertex.co for vertex in mesh.vertices]
    mesh.calc_loop_triangles()
    corners = mesh.corner_normals
    for triangle in mesh.loop_triangles:
        if triangle.area < 1e-15:
            continue
        local, (positions, normals, indices) = slots[triangle.material_index]
        for vertex, loop in zip(triangle.vertices, triangle.loops):
            direction = tuple(corners[loop].vector)
            key = (vertex, direction)
            if key not in local:
                local[key] = len(positions) // 3
                x, y, z = points[vertex]
                positions.extend((x, z, -y))
                normal = normalMatrix @ corners[loop].vector
                if normal.length_squared < 1e-14:
                    normal = normalMatrix @ triangle.normal
                nx, ny, nz = normal / normal.length
                normals.extend((nx, nz, -ny))
            indices.append(local[key])
    evaluated.to_mesh_clear()


# Write packed geometric streams so GLB consumers get one independently addressable node per batch.
binary = bytearray()
views, accessors, nodes, meshes = [], [], [], []


def appendStream(stream, kind):
    isIndex = kind == 'SCALAR'
    accessor = {
        'bufferView': len(views),
        'componentType': 5125 if isIndex else 5126,
        'count': len(stream) if isIndex else len(stream) // 3,
        'type': kind,
    }
    if not isIndex:
        accessor['min'] = [min(stream[i::3]) for i in range(3)]
        accessor['max'] = [max(stream[i::3]) for i in range(3)]
    views.append({'buffer': 0, 'byteOffset': len(binary), 'byteLength': len(stream) * 4,
                  'target': 34963 if isIndex else 34962})
    binary.extend(stream.tobytes())
    accessors.append(accessor)
    return len(accessors) - 1


usedNames = sorted({name for (_, name), (_, _, indices) in batches.items() if indices})
for (mask, name), (positions, normals, indices) in sorted(batches.items()):
    if not indices:
        continue
    title = f'{mask:02d} {name}'
    nodes.append({'name': title, 'mesh': len(meshes), 'extras': {'sceneMask': mask}})
    meshes.append({'name': title, 'primitives': [{
        'attributes': {'POSITION': appendStream(positions, 'VEC3'), 'NORMAL': appendStream(normals, 'VEC3')},
        'indices': appendStream(indices, 'SCALAR'), 'material': usedNames.index(name),
    }]})


doc = {
    'asset': {'version': '2.0', 'generator': 'Xiaomi YU7 v7 Web export'},
    'scene': 0,
    'scenes': [{'name': 'YU7', 'nodes': list(range(len(nodes)))}],
    'nodes': nodes, 'meshes': meshes, 'materials': [materials[name] for name in usedNames],
    'buffers': [{'byteLength': len(binary)}], 'bufferViews': views, 'accessors': accessors,
}
header = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
header += b' ' * (-len(header) % 4)
output.parent.mkdir(exist_ok=True)
with output.open('wb') as glb:
    glb.write(struct.pack('<4sIII4s', b'glTF', 2, len(header) + len(binary) + 28, len(header), b'JSON'))
    glb.write(header)
    glb.write(struct.pack('<I4s', len(binary), b'BIN\x00'))
    glb.write(binary)
print(output, output.stat().st_size, 'bytes', len(nodes), 'draws', len(usedNames), 'materials')
print('Triangles', sum(len(indices) for _, _, indices in batches.values()) // 3)
print(usedNames)
