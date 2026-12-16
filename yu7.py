"""Xiaomi YU7 v7 | 2026 RWD Standard exterior and five-seat cabin, in metres. Run in a new Blender background session."""
import bpy, sys
from math import sin, cos, pi, sqrt, exp
from mathutils import Vector, Matrix, Euler
from pathlib import Path

out = Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = '01 · YU7 2026  |  整车'
scene.unit_settings.system = 'METRIC'
scene.render.engine = 'CYCLES'

# Enable Apple Metal GPU when available for fast high-sample rendering
try:
    cp = bpy.context.preferences.addons['cycles'].preferences
    cp.compute_device_type = 'METAL'
    cp.get_devices()
    has_gpu = False
    for d in cp.devices:
        use = (d.type == 'METAL')
        d.use = use
        has_gpu = has_gpu or use
    if has_gpu:
        scene.cycles.device = 'GPU'
except Exception:
    pass

scene.cycles.samples = 40
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.015
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 5
scene.cycles.transmission_bounces = 6
scene.cycles.transparent_max_bounces = 8
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.10
scene.render.resolution_x = 1920
scene.render.resolution_y = 1120
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.use_persistent_data = False

# Neutral fill keeps the headlamp internals and lower grille visible.
scene.world = bpy.data.worlds.new('Studio | Dark Cyclorama')
wn = scene.world.node_tree.nodes
bg = wn.get('Background')
bg.inputs['Color'].default_value = (0.115, 0.128, 0.145, 1.0)
bg.inputs['Strength'].default_value = 0.75

def group(name):
    global col
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)

def link(o):
    col.objects.link(o)
    return o

def mat(name, rgb, metal=0.0, rough=0.32, coat=0.0, coat_rough=0.02, emit=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    p = m.node_tree.nodes.get('Principled BSDF')
    for key, v in [
        ('Base Color', (*rgb, 1)),
        ('Metallic', metal),
        ('Roughness', rough),
        ('Coat Weight', coat),
        ('Coat Roughness', coat_rough),
        ('Emission Color', (*rgb, 1)),
        ('Emission Strength', emit),
    ]:
        if key in p.inputs:
            p.inputs[key].default_value = v
    return m

def emerald_paint(name):
    """Two-layer Xiaomi YU7 Emerald Green metallic with facing-angle colour shift and mirror clearcoat."""
    m = bpy.data.materials.new(name)
    m.diffuse_color = (0.008, 0.28, 0.10, 1.0)
    nt = m.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.38
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'B_SPLINE'
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.003, 0.269, 0.068, 1.0)
    e1 = ramp.color_ramp.elements.new(0.50)
    e1.color = (0.002, 0.156, 0.044, 1.0)
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.0005, 0.030, 0.010, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.80
    bsdf.inputs['Roughness'].default_value = 0.19
    bsdf.inputs['Coat Weight'].default_value = 1.0
    bsdf.inputs['Coat Roughness'].default_value = 0.015
    bsdf.inputs['Coat IOR'].default_value = 1.56
    nt.links.new(lw.outputs['Facing'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(bsdf.outputs['BSDF'], out_n.inputs['Surface'])
    return m

def thin_glass(name, tint_rgb, min_refl=0.14, max_refl=0.92, rough=0.015, refl_rgb=(0.95, 0.98, 1.0)):
    """Single-sheet automotive glass: clean see-through transparency + crisp Fresnel specular reflections."""
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*tint_rgb, 0.6)
    nt = m.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new('ShaderNodeOutputMaterial')
    mix_s = nt.nodes.new('ShaderNodeMixShader')
    trans = nt.nodes.new('ShaderNodeBsdfTransparent')
    trans.inputs['Color'].default_value = (*tint_rgb, 1.0)
    gloss = nt.nodes.new('ShaderNodeBsdfGlossy')
    gloss.inputs['Color'].default_value = (*refl_rgb, 1.0)
    gloss.inputs['Roughness'].default_value = rough
    fres = nt.nodes.new('ShaderNodeLayerWeight')
    fres.inputs['Blend'].default_value = 0.22
    map_r = nt.nodes.new('ShaderNodeMapRange')
    map_r.inputs['From Min'].default_value = 0.0
    map_r.inputs['From Max'].default_value = 1.0
    map_r.inputs['To Min'].default_value = min_refl
    map_r.inputs['To Max'].default_value = max_refl
    nt.links.new(fres.outputs['Fresnel'], map_r.inputs['Value'])
    nt.links.new(map_r.outputs['Result'], mix_s.inputs['Fac'])
    nt.links.new(trans.outputs['BSDF'], mix_s.inputs[1])
    nt.links.new(gloss.outputs['BSDF'], mix_s.inputs[2])
    # Looking out of the cabin, keep the dashboard reflection subtle and let
    # the windows pick up the bright studio wall beyond the exterior cameras.
    surface = mix_s.outputs['Shader']
    if name.startswith(('05a', '05b', '05c')):
        inside = nt.nodes.new('ShaderNodeMixShader')
        view_side = nt.nodes.new('ShaderNodeNewGeometry')
        clear = nt.nodes.new('ShaderNodeMixShader')
        clear.inputs[0].default_value = 0.019
        nt.links.new(trans.outputs[0], clear.inputs[1])
        nt.links.new(gloss.outputs[0], clear.inputs[2])
        nt.links.new(view_side.outputs['Backfacing'], inside.inputs[0])
        nt.links.new(surface, inside.inputs[1])
        nt.links.new(clear.outputs[0], inside.inputs[2])
        # A soft photographic backdrop is seen through the inside of the glass.
        # Limit it to camera rays so the inside of the glass never lights the car.
        facing = nt.nodes.new('ShaderNodeMath')
        facing.operation = 'MULTIPLY'
        nt.links.new(view_side.outputs['Backfacing'], facing.inputs[0])
        nt.links.new(nt.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray'], facing.inputs[1])
        wall = nt.nodes.new('ShaderNodeEmission')
        wall.inputs['Color'].default_value = (0.73, 0.83, 0.93, 1)
        gradient = nt.nodes.new('ShaderNodeVectorMath')
        gradient.operation = 'DOT_PRODUCT'
        gradient.inputs[1].default_value = (0, 0, -1)
        nt.links.new(view_side.outputs['Incoming'], gradient.inputs[0])
        sky = nt.nodes.new('ShaderNodeMapRange')
        for key, d in [
            ('From Min', -0.25),
            ('From Max', 0.29),
            ('To Min', 0.182),
            ('To Max', 1.62 if '05a' in name else 0.79),
        ]:
            sky.inputs[key].default_value = d
        nt.links.new(gradient.outputs['Value'], sky.inputs[0])
        nt.links.new(sky.outputs[0], wall.inputs['Strength'])
        both = nt.nodes.new('ShaderNodeAddShader')
        nt.links.new(inside.outputs[0],both.inputs[0])
        nt.links.new(wall.outputs[0],both.inputs[1])
        backing = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(facing.outputs[0],backing.inputs[0])
        nt.links.new(inside.outputs[0],backing.inputs[1])
        nt.links.new(both.outputs[0],backing.inputs[2])
        surface = backing.outputs[0]
    nt.links.new(surface, out_n.inputs['Surface'])
    return m

jade = emerald_paint('01  |  Emerald green metallic')
shadow = mat('02  |  Panel gaps', (0.002, 0.003, 0.004), 0.0, 0.62)
onyx = mat('03  |  Piano black', (0.004, 0.005, 0.007), 0.31, 0.082, 1.0, 0.015)
black = mat('04  |  Intake & trim', (0.008, 0.009, 0.011), 0.08, 0.34, 0.15, 0.12)
windscreen_glass = thin_glass('05a |  Windscreen glass', (0.161, 0.209, 0.19), 0.073, 0.63, 0.036, (0.82, 0.88, 0.90))
privacy_glass = thin_glass('05b |  Privacy glass', (0.085, 0.113, 0.117), 0.085, 0.62, 0.035, (0.68, 0.74, 0.78))
roof_glass = thin_glass('05c |  Panoramic glass', (0.068, 0.098, 0.116), 0.18, 0.82, 0.014, (0.80, 0.85, 0.90))
headlamp_glass = thin_glass('05d |  Headlamp lens', (0.76, 0.82, 0.86), 0.065, 0.72, 0.028)
taillamp_glass = thin_glass('05e |  Smoked tail lens', (0.66, 0.68, 0.71), 0.16, 0.86, 0.012)
tire = mat('06  |  Tyre rubber', (0.0045, 0.005, 0.006), 0.0, 0.44)
silver = mat('07  |  Diamond cut aluminium', (0.74, 0.78, 0.82), 0.94, 0.15, 0.35, 0.04)
steel = mat('08  |  Graphite metal', (0.085, 0.098, 0.115), 0.82, 0.24, 0.25, 0.06)
rotor = mat('09  |  Brake steel', (0.20, 0.195, 0.185), 0.84, 0.36)
gold = mat('10  |  Brembo yellow caliper', (0.98, 0.58, 0.010), 0.22, 0.15, 1.0, 0.02)
led = mat('11  |  Ice white DRL', (0.88, 0.96, 1.0), 0.0, 0.08, 0.5, 0.02, 12.0)
led_soft = mat('11b |  Subtle DRL accent', (0.76, 0.88, 0.95), 0.12, 0.14, 0.6, 0.02, 2.4)
ruby = mat('12  |  Halo tail LED', (1.0, 0.014, 0.016), 0.0, 0.10, 0.4, 0.03, 11.0)
reflector = mat('Reflective enamel',(.58,.009,.012),.22,.26,emit=.7)
wine = mat('13  |  Smoked ruby trim', (0.16, 0.003, 0.005), 0.22, 0.08, 0.9, 0.02)
lens = mat('14  |  Projector optics', (0.085, 0.10, 0.12), 0.85, 0.06, 1.0, 0.01)
cabin_dark = mat('15  |  Cabin charcoal', (0.022, 0.024, 0.028), 0.0, 0.72)
cabin_tan = mat('16  |  Warm ivory leather', (0.69, 0.56, 0.425), 0.0, 0.48, 0.1, 0.25)
hud_glow = mat('17  |  Cockpit display', (0.16, 0.32, 0.42), 0.0, 0.15, 0.5, 0.02, 0.65)

def mesh(name, vs, fs, m, smooth=True, mats=None, face_mats=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.update()
    if mats:
        for mt in mats:
            me.materials.append(mt)
        if face_mats is not None:
            me.polygons.foreach_set('material_index', face_mats)
    else:
        me.materials.append(m)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(fs))
    return link(bpy.data.objects.new(name, me))

def bev(o, r):
    if r:
        b = o.modifiers.new('Rounded edges', 'BEVEL')
        b.width = r; b.segments = 4; b.harden_normals = True
        o.modifiers.new('Surface normals', 'WEIGHTED_NORMAL')
    return o

def sweep(name, rows, m, flip=False, wrap=False, mats=None, face_mat_fn=None):
    n = len(rows[0])
    faces = []
    f_mats = [] if face_mat_fn else None
    for j in range(len(rows) - 1):
        for k in range(n if wrap else n - 1):
            a = j * n + k; b = j * n + (k + 1) % n
            face = (a, a + n, b + n, b)
            faces.append(face[::-1] if flip else face)
            if face_mat_fn:
                f_mats.append(face_mat_fn(j, k))
    return mesh(name, [v for row in rows for v in row], faces, m, mats=mats, face_mats=f_mats)

def box(name, c, d, m, b=0.0, rot=(0, 0, 0)):
    vs = [(x * d[0] / 2, y * d[1] / 2, z * d[2] / 2) for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    o = mesh(name, vs, [(3, 2, 1, 0), (4, 5, 6, 7)] + [(k, (k + 1) % 4, 4 + (k + 1) % 4, 4 + k) for k in range(4)], m, False)
    o.location = c; o.rotation_euler = Euler(rot)
    return bev(o, b)

def ball(name, c, r, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, location=c)
    o = bpy.context.object
    for collection in list(o.users_collection):
        collection.objects.unlink(o)
    link(o); o.name = name; o.scale = r; o.rotation_euler = Euler(rot); o.data.materials.append(m)
    for f in o.data.polygons:
        f.use_smooth = True
    return o

def line(name, ps, r, m, loop=False, res=4):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = res; cu.use_fill_caps=True
    sp = cu.splines.new('POLY')
    sp.points.add(len(ps) - 1)
    for p, v in zip(sp.points, ps):
        p.co = (*v, 1)
    sp.use_cyclic_u = loop
    cu.materials.append(m)
    return link(bpy.data.objects.new(name, cu))

def seq(a, b, n): return [a + (b - a) * k / n for k in range(n + 1)]
def mix(a, b, t): return a + (b - a) * t
def limit(t): return max(0.0, min(1.0, t))
def ease(t):
    u = limit(t)
    return u * u * (3.0 - 2.0 * u)
def gauss(t): return exp(-t * t)

def spline(pts, u, loop=False):
    n = len(pts)
    i = int(u) % n if loop else max(0, min(n - 2, int(u)))
    t = u - int(u) if loop else u - i
    def get(k): return pts[k % n if loop else max(0, min(n - 1, k))]
    return tuple(
        b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
        for a, b, c, d in zip(get(i - 1), get(i), get(i + 1), get(i + 2))
    )

def path(pts, loop=False, n=10):
    end = len(pts) if loop else len(pts) - 1
    return [spline(pts, i / n, loop) for i in range(end * n + int(not loop))]

def trace(name, fn, ps, r, m, loop=False, n=10):
    return line(name, [fn(*p) for p in path(ps, loop, n)], r, m, loop)

def patch(name, fn, ps, m, steps=12, flip=False):
    ring = path(ps, True)
    center = [sum(c) / len(ring) for c in zip(*ring)]
    rows = [[fn(*(mix(a, b, u) for a, b in zip(center, p))) for p in ring] for u in seq(0.0001, 1, steps)]
    return sweep(name, rows, m, flip=flip, wrap=True)

def profile(ps, x):
    i = next((k for k in range(len(ps) - 1) if ps[k + 1][0] >= x), len(ps) - 2)
    a, b, c, d = [ps[max(0, min(len(ps) - 1, k))] for k in range(i - 1, i + 3)]
    t = limit((x - b[0]) / (c[0] - b[0]))
    return tuple(
        mix(b[j], c[j], ease(t)) + (c[0] - b[0]) * t * (1 - t) * (
            (1 - t) * (c[j] - a[j]) / (c[0] - a[0]) - t * (d[j] - b[j]) / (d[0] - b[0])
        )
        for j in range(1, len(b))
    )

def poly_signed_dist(px, py, poly):
    """Exact 2D signed distance to a closed polygon (positive inside, negative outside)."""
    inside = False
    min_d2 = 1e9
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if ((y1 > py) != (y2 > py)) and (px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-12) + x1):
            inside = not inside
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 > 1e-12:
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
            ex, ey = x1 + t * dx - px, y1 + t * dy - py
        else:
            ex, ey = x1 - px, y1 - py
        d2 = ex * ex + ey * ey
        if d2 < min_d2:
            min_d2 = d2
    d = sqrt(min_d2)
    return d if inside else -d

# =============================================================================
# 01 | BODYWORK — YU7 exterior study, dimensions in metres
# =============================================================================
group('01   |   Bodywork')
# AI modified: sculpt the real YU7 shark-nose lip (protruding at q=4, sharp undercut
# below into the recessed lower grille) and keep the centre clamshell hood broad and flat.
sections = [
    (-2.352, 0.178, -2.145, 0.202, 0.888, 0),
    (-2.404, 0.242, -2.145, 0.254, 0.916, 0),
    (-2.418, 0.344, -2.145, 0.354, 0.938, 0),
    (-2.444, 0.460, -2.145, 0.466, 0.948, 0),
    (-2.49616, 0.562, -2.145, 0.566, 0.954, 0),
    (-2.466, 0.634, -2.145, 0.642, 0.953, 0.002),
    (-2.402, 0.688, -2.140, 0.704, 0.952, 0.010),
    (-2.308, 0.744, -2.105, 0.760, 0.953, 0.024),
    (-2.178, 0.804, -2.035, 0.800, 0.958, 0.045),
    (-2.012, 0.862, -1.915, 0.838, 0.964, 0.062),
    (-1.788, 0.915, -1.745, 0.876, 0.973, 0.066),
    (-1.500, 0.960, -1.500, 0.901, 0.977, 0.060),
    (-1.225, 0.998, -1.225, 0.909, 0.962, 0.047),
    (-0.940, 1.028, -0.940, 0.914, 0.938, 0.030),
    (-0.600, 1.052, -0.600, 0.927, 0.926, 0.015),
    (-0.080, 1.074, -0.080, 0.943, 0.923, 0.012),
    (0.450, 1.100, 0.450, 0.954, 0.930, 0.016),
    (0.920, 1.136, 0.920, 0.964, 0.958, 0.024),
    (1.320, 1.162, 1.320, 0.976, 0.984, 0.026),
    (1.560, 1.176, 1.560, 0.979, 0.992, 0.024),
    (1.830, 1.178, 1.830, 0.966, 0.985, 0.019),
    (2.055, 1.174, 1.999, 0.955, 0.961, 0.011),
    (2.268, 1.164, 2.111, 0.937, 0.944, 0.005),
    (2.426, 1.168, 2.162, 0.906, 0.932, 0),
    (2.490, 1.135, 2.175, 0.867, 0.928, 0),
    (2.455, 1.068, 2.175, 0.822, 0.927, 0),
    (2.445, 0.982, 2.175, 0.768, 0.930, 0),
    (2.473, 0.914, 2.175, 0.719, 0.942, 0),
    (2.467, 0.826, 2.175, 0.676, 0.950, 0),
    (2.494, 0.722, 2.175, 0.631, 0.954, 0),
    (2.51813, 0.628, 2.175, 0.574, 0.952, 0),
    (2.508, 0.540, 2.175, 0.508, 0.944, 0),
    (2.462, 0.448, 2.175, 0.446, 0.930, 0),
    (2.362, 0.336, 2.175, 0.368, 0.904, 0),
    (2.225, 0.248, 2.175, 0.282, 0.872, 0),
]

# AI modified: the 2026 RWD upper light guide and clamshell share the same control point.
Q_SCALE = 0.14
lid_corner = (0.663, 6.00)
HEAD_POLY_RAW = [
    (0.526, 4.91),
    (0.575, 5.42),
    lid_corner,
    (0.765, 6.71),
    (0.866, 7.27),
    (0.936, 7.33),
    (0.962, 6.47),
    (0.954, 5.36),
    (0.920, 4.62),
    (0.830, 4.32),
    (0.715, 4.27),
    (0.597, 4.48),
    (0.544, 4.69),
]
HEAD_POLY = [(t, q * Q_SCALE) for t, q in path(HEAD_POLY_RAW, True, 6)]
CURTAIN_POLY_RAW = [
    (0.858, 3.42),
    (0.905, 3.64),
    (0.946, 3.74),
    (0.960, 3.58),
    (0.950, 2.86),
    (0.930, 1.94),
    (0.910, 1.56),
    (0.892, 1.78),
    (0.876, 2.52),
]
CURTAIN_POLY = [(t, q * Q_SCALE) for t, q in path(CURTAIN_POLY_RAW, True, 4)]
# AI modified: use the same shoulder stations on the bumper cut and its black surround.
grilleEdge = [
    (0.0, 2.88), (0.32, 2.876), (0.459, 2.867), (0.523, 2.835), (0.565, 2.712),
    (0.618, 2.386), (0.716, 1.589), (0.792, 0.90), (0.817, 0.60),
]
GRILLE_POLY_RAW = [(-t, q) for t, q in grilleEdge[:0:-1]] + grilleEdge + [
    (0.78, 0.479), (0.7, 0.44), (0.36, 0.41), (0.0, 0.40), (-0.36, 0.41), (-0.7, 0.44), (-0.78, 0.479),
]
GRILLE_POLY = [(t, q * Q_SCALE) for t, q in path(GRILLE_POLY_RAW, True, 5)]

HOOD_VENT_RAW = [
    (0.615, 11.15),
    (0.635, 11.75),
    (0.695, 12.58),
    (0.752, 12.80),
    (0.768, 12.56),
    (0.744, 12.06),
    (0.692, 11.58),
]
HOOD_VENT_POLY = [(t, q * Q_SCALE) for t, q in path(HOOD_VENT_RAW, True, 3)]

TAIL_RECESS_RAW = [
    (-0.89, 24.70),
    (-0.72, 24.64),
    (0.0, 24.72),
    (0.72, 24.64),
    (0.89, 24.70),
    (0.965, 25.30),
    (0.965, 26.55),
    (0.89, 27.15),
    (0.74, 27.24),
    (0.0, 27.12),
    (-0.74, 27.24),
    (-0.89, 27.15),
    (-0.965, 26.55),
    (-0.965, 25.30),
]
TAIL_RECESS_POLY = [(t, q * Q_SCALE) for t, q in path(TAIL_RECESS_RAW, True, 3)]

PLATE_RECESS_RAW = [(-0.34, 31.35), (0.34, 31.35), (0.37, 33.15), (-0.37, 33.15)]
PLATE_RECESS_POLY = [(t, q * Q_SCALE) for t, q in PLATE_RECESS_RAW]

REAR_VENT_RAW = [(.907, 29.85), (.950, 29.50), (.972, 29.71), (.970, 30.51), (.961, 31.35), (.946, 31.45), (.917, 30.56)]
REAR_VENT_POLY = [(t, q * Q_SCALE) for t, q in path(REAR_VENT_RAW, True, 3)]


def recess_depth(q, t):
    """Return smooth inward carving depth (m) for recessed headlights, grilles, vents, and rear tail fascia."""
    at = abs(t)
    qs = q * Q_SCALE
    d = 0.0
    if 4.1 < q < 7.6 and 0.45 < at < 0.985:
        sd = poly_signed_dist(at, qs, HEAD_POLY)
        if sd > 0:
            upper_boost = 0.024 * ease((q - 5.55) / 0.45)
            return 0.068 + upper_boost
    if 1.3 < q < 4.1 and 0.80 < at < 0.985:
        sd = poly_signed_dist(at, qs, CURTAIN_POLY)
        if sd > 0:
            return 0.056
    if 0.2 < q < 3.2 and at < 0.86:
        sd = poly_signed_dist(t, qs, GRILLE_POLY)
        if sd > 0:
            return 0.084
    if 10.8 < q < 13.1 and 0.58 < at < 0.80:
        sd = poly_signed_dist(at, qs, HOOD_VENT_POLY)
        if sd > 0:
            return 0.026
    if 24.3 < q < 27.6:
        sd = poly_signed_dist(t, qs, TAIL_RECESS_POLY)
        if sd > 0:
            d = max(d, 0.024 * ease(sd / 0.040))
    if 31.0 < q < 33.4 and at < 0.42:
        sd = poly_signed_dist(t, qs, PLATE_RECESS_POLY)
        if sd > 0:
            d = max(d, 0.036 * ease(sd / 0.022))
    if 28.95 < q < 32.9 and 0.84 < at < 0.998:
        sd = poly_signed_dist(at, qs, REAR_VENT_POLY)
        if sd > 0:
            d = max(d, 0.028)
    return d


# AI modified: a cubic B-spline carries the bonnet into a broad shoulder without
# changing the radius abruptly at each longitudinal section.
def coach_section(q):
    i = min(33, int(q))
    u = q - i
    a, b, c, d = (sections[max(0, min(34, j))] for j in range(i - 1, i + 3))
    weights = ((1 - u) ** 3, 4 - 6 * u * u + 3 * u**3, 1 + 3 * u + 3 * u * u - 3 * u**3, u**3)
    return tuple(
        (wa * weights[0] + wb * weights[1] + wc * weights[2] + wd * weights[3]) / 6
        for wa, wb, wc, wd in zip(a, b, c, d)
    )


def station_at(target, column, start, stop):
    rising = coach_section(stop)[column] > coach_section(start)[column]
    for _ in range(30):
        mid = (start + stop) / 2
        if (coach_section(mid)[column] < target) == rising:
            start = mid
        else:
            stop = mid
    return (start + stop) / 2


axles = (-1.5, 1.5)
RX_OUT, RZ_OUT = 0.512, 0.494
RX_IN, RZ_IN = 0.430, 0.420
Z_ARCH = 0.380
FRONT, TAIL = 6.0, 24.0
x_front, x_tail = (coach_section(q)[2] for q in (FRONT, TAIL))
belt_samples = [coach_section(q)[2:5] for q in seq(FRONT, TAIL, 360)]


def belt(x):
    # The same stations define the shoulder and the doors.
    lo, hi = 0, len(belt_samples) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if belt_samples[mid][0] <= x:
            lo = mid
        else:
            hi = mid
    left, right = belt_samples[lo], belt_samples[hi]
    u = limit((x - left[0]) / (right[0] - left[0]))
    return mix(left[1], right[1], u), mix(left[2], right[2], u)


def flank(x, z, d=0.0):
    top, width = belt(x)
    v = limit((top - z) / (top - 0.205))
    door = gauss((x + 0.06) / 1.03)
    # AI modified: use one long concave door skin between the shoulder and the rising sill return.
    waist = (0.017 + 0.005 * door) * sin(pi * v) ** 2 + 0.045 * v**3
    crease_x = -1.013 + 0.295 * ease((0.817 - z) / 0.45)
    setback = x - crease_x
    floor_z = 0.372 + 0.060 * (x + 0.73)
    scoop = (0.021 * ease((setback + 0.027) / 0.098) * gauss((setback - 0.03) / 0.87)
             * ease((z - floor_z + 0.018) / 0.149) * ease((0.853 - z) / 0.19))
    return width - waist - scoop + d


def low(x):
    return 0.205 + 0.043 * ease((x + 0.95) / 1.9) * ease((1.05 - x) / 0.20) + 0.100 * ease((x - 1.85) / 0.31)


def side(s, x, z, d=0.0):
    return (x, s * flank(x, z, d), z)


def skin(q, t):
    x, z, xx, zz, w, h = coach_section(q)
    f = abs(t)
    xx = min(x_tail, max(x_front, xx))
    if q < FRONT or q > TAIL:
        w = flank(xx, zz)
    sweep_x = 0.28 * f * f + 0.72 * (1 - sqrt(max(0, 1 - f**6)))
    lx = mix(x, xx, sweep_x)
    # AI modified: raise the leading crease up to the inboard lamp tips. Let it die out at the lenses.
    ridge = q - 4.1
    span = 1 - ease((f - 0.36) / 0.24)
    z += 0.036 * gauss(ridge / 1.26) * span
    lx += 0.012 * (1 - gauss(ridge / 0.43)) * gauss(ridge / 1.25) * span
    # The bonnet and vent share one valley, avoiding the second pinch above each light.
    wing = h * (1.02 * gauss((f - 0.792) / 0.217) - 0.078 * gauss((f - 0.54) / 0.095))
    vent = 0.009 * gauss((f - 0.635 - 0.048 * (q - 11.1)) / 0.069) * gauss((q - 11.1) / 1.55)
    crown = z - 0.015 * f * f + wing - vent
    lz = zz + (crown - zz) * sqrt(max(0, 1 - f**10))
    # Subtle outer chin tuck at bumper bottom corners so the wide front tyres read planted from head-on
    if q < 1.2:
        lz += 0.022 * ease((1.2 - q) / 1.2) * ease((f - 0.78) / 0.22)
    # AI modified: recess the tailgate below the light bar and sharpen the bumper shoulder.
    if 27.1 < q < 30.3:
        ridge = 0.008 * gauss((q - 29.24) / (0.52 if q < 29.24 else 0.25))
        lx += (ridge - 0.009 * gauss((q - 28.12) / 0.65)) * (1 - f ** 10)
    return Vector((lx, w * t, lz))


def body(q, t, d=0.0):
    p = skin(q, t)
    if d:
        a = skin(min(34.0, q + 0.001), t) - skin(max(0.0, q - 0.001), t)
        b = skin(q, min(1.0, t + 0.0002)) - skin(q, max(-1.0, t - 0.0002))
        p = p + a.cross(b).normalized() * d
    return p


# AI modified: share indices around the entire shoulder and both bumper returns.
# Dense end stations also keep the recess bevels away from the adjacent painted faces.
upper_count, lower_count = 48, 18


def bumper_rows(q1, q2):
    top = coach_section(q1)[3]
    bottom = coach_section(q2)[3]
    heights = seq(top, Z_ARCH, upper_count)[:-1] + seq(Z_ARCH, bottom, lower_count)
    return [q1] + [station_at(z, 3, min(q1, q2), max(q1, q2)) for z in heights[1:-1]] + [q2]


def arch_curve(xc, rx, rz, n=104):
    return [(xc - rx * cos(a), Z_ARCH + rz * sin(a)) for a in seq(0, pi, n)]


stations = [(x, Z_ARCH) for x in seq(x_front, -1.5 - RX_OUT, 20)[:-1]]
stations += arch_curve(-1.5, RX_OUT, RZ_OUT)
stations += [(x, Z_ARCH) for x in seq(-1.5 + RX_OUT, 1.5 - RX_OUT, 124)[1:-1]]
stations += arch_curve(1.5, RX_OUT, RZ_OUT)
stations += [(x, Z_ARCH) for x in seq(1.5 + RX_OUT, x_tail, 22)[1:]]
mid_rows = [FRONT] + [station_at(x, 2, FRONT, TAIL) for x, _ in stations[1:-1]] + [TAIL]
front_rows = bumper_rows(FRONT, 0)
tail_rows = bumper_rows(TAIL, 34)
Q_GRID = front_rows[:0:-1] + mid_rows + tail_rows[1:]
T_GRID = [sin(a) for a in seq(-pi / 2, pi / 2, 244)]
columns = len(T_GRID)
shell_points, shell_faces, finishes = [], [], []
depths = []
# Carry the cowl and the rear glass arcs along complete rows. This keeps
# the perimeter smooth when the removable greenhouse is hidden for inspection.
startRow = min(range(len(Q_GRID)), key=lambda i: abs(coach_section(Q_GRID[i])[0] + 0.963))
endRow = min(range(len(Q_GRID)), key=lambda i: abs(coach_section(Q_GRID[i])[0] - 2.19))
rimIndex = min(range(columns), key=lambda k: abs(T_GRID[k] + 0.841))
for q in Q_GRID:
    depth_row = []
    for t in T_GRID:
        depth = recess_depth(q, t)
        depth_row.append(depth)
        panelPoint = body(q, t, -depth)
        if 12.77 < q < 23.4 and abs(t) < 1:
            # Move the sampling stations along the skin, never across its
            # normals. This preserves the smooth rear haunch beside the cut.
            x = panelPoint.x
            sideRatio = abs(t) / abs(T_GRID[rimIndex])
            shoulderBlend = 1 - ease((sideRatio - 1) / 0.177)
            offset = 0.290 * gauss((q - 13.02) / 0.39) * ease((q - 12.835) / 0.17) - 0.34 * gauss((q - 21.62) / 0.71)
            qEdge = q + offset * min(1, sideRatio) ** 2 * shoulderBlend
            tEdge = t * (1 - 0.137 * ease((x - 1.39) / 0.695) * shoulderBlend * ease((23.37 - q) / 1.51))
            panelPoint = body(qEdge, tEdge, -depth)
        shell_points.append(panelPoint)
    depths.append(depth_row)
# AI modified: intersect each crossing grid edge once. Adjacent faces share the
# exact cut, so the dark returns follow the outline instead of the grid steps.
crossings = {}
walls = []


def cut_edge(a, b):
    key = (min(a, b), max(a, b))
    if key not in crossings:
        ja, ka = divmod(a, columns)
        jb, kb = divmod(b, columns)
        lo, hi = (0, 1) if depths[ja][ka] == 0 else (1, 0)
        for _ in range(14):
            u = (lo + hi) / 2
            q = mix(Q_GRID[ja], Q_GRID[jb], u)
            t = mix(T_GRID[ka], T_GRID[kb], u)
            depth = recess_depth(q, t)
            if depth > 0:
                hi = u
            else:
                lo = u
        idx = len(shell_points)
        shell_points.extend((skin(q, t), body(q, t, -max(depths[ja][ka], depths[jb][kb]))))
        crossings[key] = (idx, idx + 1)
    return crossings[key]


# AI modified: remove the former solid deck across the cabin. Keep a shared
# folded return around the cut so the shoulder normals stay uninterrupted.
aperture = {}
for j in range(len(Q_GRID) - 1):
    for k in range(columns - 1):
        a = j * columns + k
        quad = (a, a + columns, a + columns + 1, a + 1)
        if startRow <= j < endRow and rimIndex <= k < columns - 1 - rimIndex:
            for i, start in enumerate(quad):
                end = quad[(i + 1) % 4]
                if (end, start) in aperture:
                    del aperture[end, start]
                else:
                    aperture[start, end] = True
            continue
        cuts = (depths[j][k], depths[j + 1][k], depths[j + 1][k + 1], depths[j][k + 1])
        # AI modified: share the front duct edge treatment to keep the rear vents free of grid steps.
        sideVent = Q_GRID[j] > 28.9 and abs(T_GRID[k]) > .84
        if (Q_GRID[j] < 14 or sideVent) and min(cuts) == 0 and max(cuts) > 0:
            painted, lining, ends = [], [], []
            for i, index in enumerate(quad):
                (lining if cuts[i] > 0 else painted).append(index)
                after = (i + 1) % 4
                if (cuts[i] > 0) != (cuts[after] > 0):
                    outer, inner = cut_edge(index, quad[after])
                    painted.append(outer)
                    lining.append(inner)
                    ends.append((outer, inner))
            assert len(ends) == 2
            first, last = ends if not cuts[0] else ends[::-1]
            # Reverse the shared edge on the return to keep the paint and lining normals consistent.
            walls.append(len(shell_faces) + 2)
            shell_faces.extend([painted, lining, (*first, last[1], last[0])])
            finishes.extend([0, 1, 1])
        else:
            shell_faces.append(quad)
            finishes.append(int(sum(cuts) > 0.0072 and not 23.8 < Q_GRID[j] < 28.2))


def extend_panel(row, points):
    for p in points:
        row.append(len(shell_points))
        shell_points.append(p)


for s in (-1, 1):
    rim = 0 if s < 0 else columns - 1
    prev = []
    for j, (x, base) in enumerate(stations):
        idx = (j + len(front_rows) - 1) * columns + rim
        top = shell_points[idx].z
        row = [idx]
        if j == 0 or j == len(stations) - 1:
            direction = -1 if j == 0 else 1
            row.extend(idx + direction * i * columns for i in range(1, upper_count + lower_count + 1))
        else:
            extend_panel(row, (side(s, x, z) for z in seq(top, base, upper_count)[1:]))
            if abs(base - Z_ARCH) < 1e-6:
                extend_panel(row, (side(s, x, z) for z in seq(Z_ARCH, low(x), lower_count)[1:]))
        for k in range(min(len(prev), len(row)) - 1):
            face = (prev[k], row[k], row[k + 1], prev[k + 1])
            shell_faces.append(face if s > 0 else face[::-1])
            finishes.append(0)
        prev = row
return_ring = {}
for a, b in aperture:
    for index in (a, b):
        if index not in return_ring:
            x, y, z = shell_points[index]
            return_ring[index] = len(shell_points)
            shell_points.append((x, y, .815))
    walls.append(len(shell_faces))
    shell_faces.append((a, b, return_ring[b], return_ring[a]))
    finishes.append(1)
# Drop unused grid points too, so the opening remains clear in edit mode.
used_points = sorted({p for face in shell_faces for p in face})
compact = {p:i for i,p in enumerate(used_points)}
shell_points = [shell_points[i] for i in used_points]
shell_faces = [tuple(compact[i] for i in face) for face in shell_faces]
shell = mesh(
    'Continuous bonnet • fenders • tailgate', shell_points, shell_faces, jade, mats=[jade, black], face_mats=finishes
)
# Keep the perpendicular returns from pulling the paint normals into the recess.
for index in walls:
    shell.data.polygons[index].use_smooth = False

for s in (-1, 1):
    # AI modified: carry the bumper lip into the wheel opening instead of ending at the corner.
    for start, finish, isFront in [(x_front, -1.5 - RX_IN, True), (x_tail, 1.5 + RX_IN, False)]:
        rows = []
        for x in seq(start, finish, 28):
            base = low(x)
            if isFront:
                base += 0.017 * (1 - ease((x - start) / 0.12))
            rows.append([side(s, x, base + dz, offset) for dz, offset in
                         [(0.026,-0.003), (0.022,0.003), (0.015,0.007),
                          (-0.012,0.002), (-0.024,-0.015), (-0.028,-0.139)]])
        sweep('Bumper side return', rows, onyx, (s < 0) == isFront)
    # Return the arch trims into the sill at each end of the wheel opening.
    for xc in axles:
        outer_pts = arch_curve(xc, RX_OUT, RZ_OUT, 96)
        inner_pts = arch_curve(xc, RX_IN, RZ_IN, 96)
        for arc in (outer_pts, inner_pts):
            for end in (0, -1):
                x_end = arc[end][0]
                arc.insert(0 if end == 0 else len(arc), (x_end, low(x_end)))
        flare_rows = []
        for (xo, zo), (xi, zi) in zip(outer_pts, inner_pts):
            xm1, zm1 = mix(xo, xi, 0.14), mix(zo, zi, 0.14)
            xm2, zm2 = mix(xo, xi, 0.88), mix(zo, zi, 0.88)
            flare_rows.append(
                [
                    side(s, xo, zo, -0.002),
                    side(s, xo, zo, 0.006),
                    side(s, xm1, zm1, 0.01228),
                    side(s, xm2, zm2, 0.01158),
                    side(s, xi, zi, 0.004),
                    side(s, xi, zi, -0.016),
                    side(s, xi, zi, -0.026),
                    (xi, s * 0.707, zi),
                ]
            )
        # AI modified: split the glossy lip from the matte liner to avoid a white reflection inside the wheel well.
        sweep('Wheel arch • gloss black flare', [row[:6] for row in flare_rows], onyx, s == 1)
        sweep('Arch liner', [row[5:] for row in flare_rows], shadow, s == 1)
        line('Wheel arch seam', [side(s, x, z, 0.0018) for x, z in outer_pts], 0.0016, shadow)
        mesh('Wheel house', [(x, s * 0.707, z) for x, z in inner_pts], [tuple(range(len(inner_pts)))], shadow)

    sill_ps = [(-1.02, 0.229), (-0.84, 0.239), (-0.22, 0.304), (0.27, 0.342), (0.67, 0.309), (1.02, 0.261)]
    sweep(
        'Gloss black swept side skirt',
        [
            [
                (x, s * (flank(x, z) - 0.012), z + 0.010),
                (x, s * (flank(x, z) + 0.008), z + 0.004),
                (x, s * (flank(x, z) + 0.014), mix(0.185, z, 0.55)),
                (x, s * (flank(x, z) + 0.010), 0.178),
                (x, s * 0.865, 0.156),
                (x, s * 0.76, 0.154),
            ]
            for x, z in path(sill_ps, False, 14)
        ],
        onyx,
        s < 0,
    )
    line('Sill upper highlight edge', [(x, s * (flank(x, z) + 0.010), z + 0.004) for x, z in path(sill_ps, False, 14)], 0.0020, steel)

box('Flat undertray', (-.06, 0, 0.212), (4.12, 1.34, 0.12), black, 0.04)

# =============================================================================
# 02 | PANORAMIC ROOF, GLAZING & SLEEK COUPE-SUV FASTBACK PROFILE
# =============================================================================
group('02   |   Panoramic roof & glazing')

roof = [
    (-1.125, .966, -.895),
    (-.975,  1.074, -.795),
    (-.685,  1.268, -.540),
    (-.365,  1.440, -.268),
    (-.115,  1.538, -.075),
    (.120,   1.584, .135),
    (.350,   1.60001, .350),
    (.750,   1.585, .740),
    (1.150,  1.555, 1.122),
    (1.500,  1.476, 1.438),
    (1.755,  1.379, 1.645),
    (2.015,  1.263, 1.850),
    (2.275,  1.158, 2.045),  # Meets tighter rear deck cleanly
]

def window(x, z):
    h = z - 1.050
    return 0.844 - 0.280 * h - 0.236 * h * h - 0.045 * ((x - 0.40) / 1.55) ** 2

def canopy(q, t, d=0.0):
    x, z, xx = spline(roof, q)
    f = abs(t)
    k = 1.0 - sqrt(max(0.0, 1.0 - f ** 12))
    zedge = z - 0.066
    return (mix(x, xx, 0.85 * f * f + 0.15 * k), t * window(xx, zedge), z - 0.034 * f * f - 0.032 * k + d)

def pane(s, x, z, d=0.0):
    return (x, s * (window(x, z) + d), z)

for q1, q2, m, name in [
    (0.0, 4.55, windscreen_glass, 'Wraparound windscreen'),
    (4.55, 4.92, onyx, 'Windscreen header'),
    (4.92, 9.35, roof_glass, 'Panoramic glass'),
    (9.35, 9.72, onyx, 'Roof header'),
    (9.72, 12.0, privacy_glass, 'Rear glass'),
]:
    sweep(name, [[canopy(q, 0.91 * t) for t in seq(-1, 1, 64)] for q in seq(q1, q2, 54)], m)

for s in (-1, 1):
    line('Windscreen frit', [canopy(q, s * 0.90) for q in seq(0.3, 4.6, 48)], 0.012, onyx)

for s in (-1, 1):
    sweep('A-pillar & roof frame', [[canopy(q, s * sin(a)) for a in seq(1.143285, pi / 2, 22)] for q in seq(0, 12, 144)], jade, s < 0)
    upper = [(-.725, 1.088), (-.56, 1.196), (-.295, 1.356), (-.08, 1.452), (.15, 1.498), (.41, 1.505), (.77, 1.487), (1.10, 1.455), (1.40, 1.404), (1.58, 1.343), (1.70, 1.262), (1.725, 1.236)]
    lower = [(-.725, 1.046), (-.56, 1.066), (-.295, 1.076), (-.08, 1.084), (.15, 1.093), (.41, 1.104), (.77, 1.122), (1.10, 1.146), (1.40, 1.174), (1.58, 1.196), (1.70, 1.218), (1.725, 1.226)]
    up_p = path(upper, False, 10)
    lo_p = path(lower, False, 10)

    # AI modified: start the painted sail at the trailing edge of the quarter light, leaving the glass clear.
    canopy_edge = [(canopy(q, s)[0], canopy(q, s)[2]) for q in seq(1.0, 12.0, 132)]
    sweep('C-pillar & sail', [[pane(s, x, z) for z in seq(0.97, profile(canopy_edge, x)[0], 28)]
                              for x in seq(upper[-1][0] - .003, canopy_edge[-1][0], 44)], jade, s > 0)
    # Fill the base of the windscreen frame where it narrows into the first door.
    sweep('A-pillar foot', [[pane(s, x, z) for z in seq(.991, profile(canopy_edge, x)[0], 10)]
                            for x in seq(-.805, upper[0][0], 20)], jade, s > 0)
    sweep('Beltline garnish', [[pane(s, x, z) for z in seq(0.94, z0 + 0.008, 12)] for x, z0 in lo_p], jade, s > 0)
    sweep('Roof rail trim', [[pane(s, x, z) for z in seq(z1 - 0.005, profile(canopy_edge, x)[0], 10)] for x, z1 in up_p], jade, s > 0)

    line('Roof seal', [canopy(q, s * 0.91) for q in seq(0.4, 11.75, 118)], 0.0055, onyx)

    def glass_pt(x, z): return pane(s, x, z, 0.006)
    def glassedge(x, z): return pane(s, x, z, 0.009)
    sweep('Side windows', [[glass_pt(x, z) for z in seq(z0, z1, 18)] for (x, z0), (_, z1) in zip(lo_p, up_p)], privacy_glass, s > 0)
    line('Black window surrounds', [glassedge(x, z) for x, z in up_p + lo_p[::-1]], 0.012, onyx, True)
    line('Window top brightwork', [pane(s, x, z + 0.008, 0.013) for x, z in up_p], 0.0022, steel)

    for a, b, z0, z1, w in [(.234, .303, 1.095, 1.500, .118), (1.195, 1.115, 1.150, 1.454, .026), (-.675, -.582, 1.064, 1.170, .026)]:
        sweep('Black glazing pillar', [[pane(s, mix(a, b, u) + v, mix(z0, z1, u), 0.011) for v in (-w / 2, w / 2)] for u in seq(0, 1, 20)], onyx, s < 0)
        line('Glass joint', [pane(s, mix(a, b, t), mix(z0, z1, t), 0.013) for t in seq(0, 1, 24)], 0.0015, shadow)

    for x, xt, z1 in [(-.852, -.732, 1.056), (.235, .232, 1.096), (1.235, 1.215, 1.152)]:
        end = x if x < 1 else 0.988
        pts = [(xt, z1), (x, belt(x)[0]), (x - 0.030, 0.82), (x - 0.042, 0.65), (end - 0.030, 0.44), (end, low(end) + 0.01)]
        if x > 1:
            pts = [(xt, z1), (x + 0.028, 0.985), (1.235, 0.895), (1.125, 0.780), (1.028, 0.560)]
        def gap(xg, zg):
            top, _ = belt(xg)
            if zg <= top:
                return side(s, xg, zg, 0.0012)
            q = station_at(xg,2,FRONT,TAIL)
            l, h = 0.68, 1.0
            for _ in range(18):
                t = (l + h) / 2
                if skin(q, t).z > zg: l = t
                else: h = t
            point = body(q, s * (l + h) / 2, 0.0012)
            if xg >= -.805 and abs(point.y) < window(xg, zg):
                return pane(s, xg, zg, 0.0015)
            return point
        line('Door shutline', [gap(xp, zp) for xp, zp in path(pts, n=32)], 0.0018, shadow)

    for x, z in [(.047, .911), (1.048, .944)]:
        # AI modified: a rolled perimeter catches light on each flush handle without a raised rectangular pad.
        pts = [(x + u, z + v + u * .05) for u, v in [(-.080, .011), (-.069, .018), (.066, .018),
               (.081, .014), (.073, -.004), (.054, -.017), (-.068, -.017), (-.081, -.012)]]
        border = path(pts, True, 5)
        sweep('Flush door handle', [
            [side(s, mix(x, u, k), mix(z, v, k), d) for u, v in border]
            for k, d in [(0.001, .0024), (.80, .0024), (.95, .0022), (1, .0008)]], jade, s > 0, True)
        line('Handle hairline gap', [side(s, u, v, .001) for u,v in border], .0012, shadow, True)

    vent = [(-1.014, .808), (-.969, .859), (-.906, .867), (-.657, .876), (-.684, .825), (-.771, .818)]
    patch('Fender air outlet', lambda xv, zv: side(s, xv, zv, 0.004), vent, onyx, steps=8, flip=(s > 0))
    trace('Vent blade', lambda xv, zv: side(s, xv, zv, 0.009), [(-.958, .834), (-.895, .848), (-.730, .860)], 0.0045, steel)
    # AI modified: the forward camera sits in a recessed gloss pod ahead of the door joint.
    pod = [(-.972,.815), (-.964,.844), (-.940,.860), (-.866,.864), (-.871,.815)]
    patch('Side camera housing', lambda x,z: side(s,x,z,.013), pod, onyx, steps=5, flip=s>0)
    trace('Side camera seal', lambda x,z: side(s,x,z,.013), pod, .0014, shadow, True)
    for d, r, m in [(.014,.010,steel), (.016,.008,black), (.018,.0055,lens), (.020,.0024,shadow)]:
        ball('Side camera lens', side(s,-.952,.838,d), (r,.0028,r), m)
    line('Fender sensor', [side(s,-.903,z,.014) for z in (.831,.846)], .003, shadow)


    # Pillar camera and compact vertical unlock panel, as on the current RWD trim.
    if s<0:
        ball('Pillar | camera',pane(s,.271,1.359,.016),(.015,.004,.015),steel)
        ball('Pillar | lens',pane(s,.271,1.359,.019),(.009,.003,.009),lens)
        sweep('Pillar | control panel', [[pane(s,.241+.19*(z-1.14)+u,z,.015) for u in [-.021,.021]]
               for z in seq(1.125,1.224,18)],onyx,True)
        for z in (1.144,1.171,1.199):
            ball('Pillar | key symbol',pane(s,.241+.19*(z-1.14),z,.017),(.005,.002,.004),steel)
    # AI modified: loft the mirror from the front cap to the rear glass with a separate lower camera foot.
    arm = [(.831, .062, .025), (.886, .054, .022), (.964, .048, .020),
           (.990, .039, .017), (1.012, .022, .009), (1.018, .002, .002)]
    sweep('Mirror camera foot', [
        [(-.594 + rx*cos(a), s*y, 1.018 + rz*sin(a)) for a in seq(0, 2*pi, 28)[:-1]]
        for y, rx, rz in path(arm, n=5)], onyx, flip=s<0, wrap=True)
    ball('Mirror support', (-.567, s*.994, 1.052), (.043, .029, .036), onyx)
    for y, z, r, m in [(.996,1.009,.012,steel), (1.001,1.006,.009,shadow), (1.004,1.004,.006,lens)]:
        ball('Mirror underside camera', (-.600,s*y,z), (r,r*.68,r), m)

    outline = [(-.098,-.020),(-.080,-.042),(-.025,-.047),(.062,-.044),(.091,-.032),
               (.099,-.012),(.090,.026),(.052,.056),(-.019,.071),(-.061,.064),(-.090,.033)]
    def mirrorSurface(y,z,u=1.0):
        return (-.501 + .17*y - .153*(1-u) - .007*(y/.10)**2 - .004*(z/.07)**2,
                s*(1.025 + y), 1.118 + z)

    outer = path(outline, True, 6)
    pod = [(0,.003),(.016,.245),(.09,.568),(.24,.806),(.47,.979),
           (.72,1.045),(.92,1.032),(.99,1.012),(1,1),(.989,.951)]
    sweep('Mirror painted cap', [[mirrorSurface(w*y, w*z, t) for y,z in outer]
                                  for t,w in path(pod, n=4)], onyx, flip=s>0, wrap=True)
    patch('Mirror glass', lambda y,z: mirrorSurface(y*.962,z*.962,.990), outline, steel, flip=s<0)
    trace('Mirror bezel', mirrorSurface, outline, .003, onyx, True)
    # A smoked turn signal follows the curved seam separating the two shell halves.
    for sign in (-1,1):
        lip = [mirrorSurface(sign*w*.098, -.005, t) for t,w in path(pod[:7], n=6)]
        line('Mirror seam', lip, .0026, shadow)
        if sign > 0:
            line('Mirror indicator lens', [(x, y+s*.001, z) for x,y,z in lip[5:]], .0018, steel)

pts_flap = [(1.785, .912), (1.855, .938), (1.960, .925), (1.980, .882), (1.955, .808), (1.820, .814)]
trace('Charging flap', lambda xf, zf: side(-1, xf, zf, 0.0012), pts_flap, 0.0014, shadow, True)

for a in (-1, 1):
    trace('Windscreen wiper', lambda q, t: canopy(q, t, 0.005), [(.76, a * .81), (.70, a * .44), (.74, a * .03)], 0.005, onyx)

# AI modified: wrap a single continuous scanner shell around the curved header.
# The optical face and cap share vertices at the reveal, including the front corners.
lidarProfile = [
    (3.54, -.005, .060), (3.60, .001, .093), (3.66, .005, .134), (3.72, .012, .141),
    (3.76, .037, .138), (3.84, .047, .137), (4.02, .044, .131), (4.28, .033, .121),
    (4.65, .014, .100), (4.97, .003, .086), (5.13, -.005, .066)
]
lidarRows = []
for q, lift, width in path(lidarProfile, n=5):
    row = []
    for u in seq(-1, 1, 48):
        corner = abs(u) ** 3
        shoulder = sqrt(max(0, 1 - u ** 6))
        station = q + .19 * corner * gauss((q - 3.78) / .56)
        row.append(canopy(station, u * width / window(canopy(station, 1)[0], canopy(station, 1)[2]),
                          lift * shoulder - .004 * corner))
    lidarRows.append(row)
scanGlass = mat('Scanner | optical band', (.0035, .005, .009), .38, .118, .7, .085)
sweep('LiDAR pebble fairing', lidarRows, onyx, mats=[onyx, scanGlass],
      face_mat_fn=lambda i,j: int(15 <= i < 22 and 3 <= j < 45))
line('LiDAR | window seal', lidarRows[22][3:46], .0012, black)

# Sculpted flowing hollow roof spoiler
for s in (-1, 1):
    sp_rows = []
    for u in seq(0.0, 1.0, 40):
        t_y = 0.663 * u
        outer_blend = ease((u - 0.68) / 0.32)
        x_shift = -0.085 * (u ** 2.4) - 0.10 * outer_blend
        z_drop = .035 -0.066 * (t_y ** 2) - 0.034 * outer_blend
        leading_x = 1.60 - 0.18 * outer_blend
        prof = [
            (leading_x, 1.445),
            (1.76, 1.430),
            (1.91, 1.400),
            (1.925, 1.385),
            (1.87, 1.382),
            (leading_x + 0.05, 1.415),
            (leading_x, 1.445),
        ]
        sp_rows.append([(x + x_shift, s * t_y, z + z_drop) for x, z in prof])
    sweep('Hollow roof spoiler', sp_rows, onyx, s < 0)
line('High-mount stop light', [(1.916 - 0.085 * (abs(t) / 0.66) ** 2.4, t, 1.424 - 0.066 * t * t) for t in seq(-0.23, 0.23, 28)], 0.0042, ruby)

# =============================================================================
# 02b | Modelled passenger and luggage spaces
# =============================================================================
def lettering(name, caption, c, normal, up, size, m, spacing=1.0):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = caption; cu.size = size
    cu.space_character = spacing; cu.extrude = 0.0010; cu.bevel_depth = 0.00035; cu.bevel_resolution = 2
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.materials.append(m)
    o = link(bpy.data.objects.new(name, cu))
    u = Vector(up).normalized(); n = Vector(normal).normalized()
    o.matrix_world = Matrix.Translation(c) @ Matrix((u.cross(n), u, n)).transposed().to_4x4()

def mi_glyph(c, n, u, size):
    R = Matrix((Vector(u).cross(Vector(n)), Vector(u), Vector(n))).transposed()
    for x, y, w, h in [(-.29, 0, .103, .49), (-.1, .191, .384, .105), (.086, -.037, .104, .405), (-.10, -.062, .10, .349), (.296, 0, .104, .49)]:
        o = box('mi | inlay', (0, 0, 0), (w * size, h * size, 0.0015), onyx, 0.00045)
        o.matrix_world = Matrix.Translation(Vector(c) + R @ Vector((x * size, y * size, 0.0012))) @ R.to_4x4()


# AI modified: build a continuous floor and separate door trims. The inspection
# scene can lift off the exterior and near door without duplicating any seats.
group('06A  |  Footwells · 地板')
carpet = mat('Floor | graphite carpet', (0.017, 0.022, 0.024), rough=0.91)
piping = mat('Cabin | soft stitching', (0.38, 0.298, 0.224), rough=0.6)
soft_black = mat('Cabin | dark padded trim', (0.014, 0.022, 0.021), rough=0.51)
satin = mat('Cabin | anodised edge', (0.41, 0.403, 0.389), 0.64, 0.29)
ambient = mat('Cabin | ice blue trim', (0.11, 0.37, 0.47), 0.16, 0.32, emit=0.64)
box('Passenger floor', (0.18, 0, 0.303), (2.20, 1.603, 0.074), carpet, 0.029)
box('Rear seat riser', (0.977, 0, 0.398), (0.642, 1.45, 0.134), black, 0.032)
box('Toe board', (-0.822, 0, 0.516), (0.155, 1.555, 0.459), carpet, 0.053, (0, -0.21, 0))
for sign in (-1, 1):
    for cx, span in [(-0.353, 0.653), (0.448, 0.407)]:
        box('Inset floor mat', (cx, sign * 0.407, 0.344), (span, 0.564, 0.012), cabin_dark, 0.005)
        path_edges = []
        for xdir, ydir, start in [(1, 1, 0), (-1, 1, 0.5), (-1, -1, 1), (1, -1, 1.5)]:
            for arc in seq(start * pi, (start + 0.5) * pi, 8):
                path_edges.append(
                    (
                        cx + xdir * (span / 2 - 0.051) + 0.039 * cos(arc),
                        sign * 0.407 + ydir * 0.234 + 0.039 * sin(arc),
                        0.351,
                    )
                )
        line('Mat | piping', path_edges, 0.002, steel, True)
    box('Passenger sill', (0.108, 0.767 * sign, 0.332), (1.884, 0.112, 0.095), black, 0.029)
    for cx, span in [(-0.282, 0.559), (0.585, 0.346)]:
        box('Brushed entry sill', (cx, 0.766 * sign, 0.379), (span, 0.065, 0.006), satin, 0.003)
        lettering('Sill badge', 'XIAOMI', (cx, sign * 0.766, 0.382), (0, 0, 1), (0, -sign, 0), 0.021, black, 1.3)

# Each door has an upholstered inner panel, recessed storage, grilles, releases and switches.
for sign in (-1, 1):
    group('06B  |  Driver doors · 左门板' if sign < 0 else '06C  |  Passenger doors · 右门板')
    for front, x0, x1 in [(True, -0.84, 0.22), (False, 0.233, 1.187)]:
        span = x1 - x0

        def doorPoint(t, z, inset=0):
            x = x0 + span * t - 0.147 * ease((0.788 - z) / 0.36) * ease((t - 0.74) / 0.26) * (not front)
            # AI modified: angle the leading edge under the A-pillar so the door card cannot pierce the paint.
            curve = 0.018 * (2 * t - 1) ** 4
            if front:
                curve -= .038 * (1 - ease(t / .25)) * ease((z - .864) / .155)
            return (x, sign * (0.769 + curve - inset), z)

        def rail(t):
            x = x0 + t * span
            return 1.065 + .041 * x + .021 * x*x - .029 * (1 - ease((x + .84) / .135))

        def panel(t):
            return 0.688 + 0.033 * (1 - t) + 0.123 * ease((0.50 - t) / 0.395)

        doorSections = []
        for t in seq(0, 1, 60):
            z = rail(t)
            doorSections.append(
                [
                    doorPoint(t, h, d)
                    for h, d in [
                        (0.331, -0.05),
                        (0.363, 0.002),
                        (0.466, 0.008),
                        (0.567, -0.009),
                        (0.697, -0.014),
                        (z - 0.142, -0.011),
                        (z - 0.039, 0.004),
                        (z - 0.022, 0.011),
                        (z, 0.003),
                        (z + 0.004, -0.047),
                        (z - 0.034, -0.057),
                        (0.347, -0.063),
                    ]
                ]
            )
        sweep('Door | inner shell', doorSections, soft_black, sign < 0, True)
        sweep(
            'Door | upholstered belt',
            [
                [
                    doorPoint(t, z, d)
                    for z, d in [
                        (panel(t) + 0.069, -0.015),
                        (panel(t) + 0.082, 0.003),
                        (rail(t) - 0.105, 0.009),
                        (rail(t) - 0.076, 0.007),
                        (rail(t) - 0.067, -0.01),
                    ]
                ]
                for t in seq(0.002, 0.998, 52)
            ],
            cabin_tan,
            sign < 0,
        )
        line(
            'Door | ambient strip',
            [doorPoint(t, rail(t) - 0.065, 0.007) for t in seq(0.016, 0.98, 48)],
            0.0024,
            ambient,
        )
        line('Door | seam', [doorPoint(t, rail(t) - 0.088, 0.011) for t in seq(0.03, 0.97, 48)], 0.0013, piping)
        sweep(
            'Door | pulled armrest',
            [
                [
                    doorPoint(t, panel(t) + h, d * ease(t / 0.119) * ease((1 - t) / 0.098))
                    for h, d in [
                        (-0.02, -0.015),
                        (-0.011, 0.016),
                        (0.024, 0.069),
                        (0.069, 0.079),
                        (0.087, 0.066),
                        (0.091, 0.009),
                        (0.068, -0.013),
                    ]
                ]
                for t in seq(0.002, 0.998, 60)
            ],
            cabin_tan,
            sign < 0,
        )
        line(
            'Door | armrest stitching',
            [doorPoint(t, panel(t) + 0.069, 0.079) for t in seq(0.132, 0.901, 32)],
            0.00125,
            piping,
        )
        # Front release is recessed into the rising edge of the pull.
        tx = 0.31 if front else 0.26
        for dz, dx, inset, finish in [(0.018, 0.041, 0.081, satin), (0.012, 0.032, 0.083, onyx)]:
            box(
                'Door | oval release',
                doorPoint(tx, panel(tx) + 0.049, inset),
                (dx * 2, 0.005, dz * 2),
                finish,
                0.002,
                (0, 0.235, 0),
            )
        count = 4 if sign < 0 and front else 1
        for j in range(count):
            t = 0.533 + (j % 2) * 0.046
            depth = 0.02 + 0.031 * (j // 2)
            box(
                'Window switch surround',
                doorPoint(t, panel(t) + 0.09, depth),
                (0.042, 0.027, 0.006),
                steel,
                0.0028,
                (0, 0.036, 0),
            )
            box(
                'Window rocker',
                doorPoint(t, panel(t) + 0.094, depth),
                (0.026, 0.019, 0.006),
                satin,
                0.0028,
                (0, 0.12, 0),
            )
        sweep(
            'Door | lower pocket',
            [
                [
                    doorPoint(t, z, d * ease((t - 0.2) / 0.13) * ease((0.913 - t) / 0.13))
                    for z, d in [
                        (0.392, 0.003),
                        (0.411, 0.033),
                        (0.5, 0.045),
                        (0.531, 0.033),
                        (0.53, 0.022),
                        (0.417, 0.015),
                    ]
                ]
                for t in seq(0.2, 0.913, 42)
            ],
            cabin_dark,
            sign < 0,
        )

        def speaker(u, v):
            return doorPoint(0.153 + 0.103 * u, 0.522 + 0.096 * v, 0.017)

        contour = [
            (-0.86, -0.64),
            (-0.88, 0.64),
            (-0.53, 0.93),
            (0.30, 0.88),
            (0.861, 0.07),
            (0.882, -0.66),
            (0.52, -0.82),
            (-0.52, -0.836),
        ]
        patch('Door | speaker grille', speaker, contour, steel, flip=sign < 0)
        trace('Door | speaker bead', speaker, contour, 0.003, satin, True)
        for i in range(-8, 9):
            t = 0.153 + 0.009 * i
            line(
                'Door | speaker groove',
                [doorPoint(t, 0.455, 0.018), doorPoint(t, 0.59 - 0.052 * ease((i - 1) / 7), 0.018)],
                0.0014,
                black,
            )
    # Belts run between pillars and the outer edge of each cushion, not through the torso.
    for x0 in [0.266, 1.267]:
        front = x0 < 1
        pts = [
            (x0 + 0.018, 0.657, 1.315),
            (x0, 0.683, 1.196),
            (x0 - 0.048, 0.7, 1.071),
            (x0 - 0.1, 0.713, 0.751),
            (x0 - 0.15, 0.721, 0.482),
        ]
        if not front:
            pts = [
                (1.362, 0.611, 1.128),
                (1.287, 0.608, 1.158),
                (1.206, 0.613, 1.080),
                (1.071, 0.588, 0.757),
                (1.026, 0.573, 0.61),
            ]
        sweep(
            'Three point shoulder belt',
            [
                [(x + (offset if front else 0), sign * (y if front else y + offset), z) for offset in [-0.023, 0.023]]
                for x, y, z in path(pts)
            ],
            black,
        )
        box('Seat belt | guide', (pts[0][0], sign * pts[0][1], pts[0][2]), (0.079, 0.049, 0.041), cabin_dark, 0.016)
        x, y, z = pts[2]
        box('Seat belt | tongue', (x, sign * y, z), (0.055, 0.022, 0.043), steel, 0.007)

sweep(
    'Rear middle belt',
    [
        [(x, y, z) for y in (-0.255, -0.212)]
        for x, z in path([(1.383, 1.098), (1.312, 1.155), (1.229, 1.122), (1.118, 0.832), (1.036, 0.63)])
    ],
    black,
)
group('06D  |  Headlining · 顶棚与立柱')
for door in [c for c in scene.collection.children if c.name.startswith(('06B', '06C'))]:
    for part in list(door.objects):
        if (
            part.name.startswith(('Three point shoulder belt', 'Seat belt | guide', 'Seat belt | tongue'))
            and part.location.x < 0.6
        ):
            if part.type == 'MESH' or part.data.splines[0].points[0].co.x < 0.60:
                col.objects.link(part)
                door.objects.unlink(part)

for sign in [-1, 1]:
    sweep(
        'A pillar | fabric wrap',
        [
            [
                canopy(q, sign * t, d)
                for t, d in [(0.843, 0), (0.848, -0.023), (0.90, -0.045), (0.982, -0.043), (1, -0.013)]
            ]
            for q in seq(0.63, 4.94, 70)
        ],
        cabin_dark,
        sign < 0,
    )
    sweep(
        'Roof lining rails',
        [
            [
                canopy(q, sign * t, d)
                for t, d in [(0.807, -0.001), (0.81, -0.035), (0.848, -0.062), (0.967, -0.063), (0.996, -0.021)]
            ]
            for q in seq(4.88, 9.76, 70)
        ],
        cabin_dark,
        sign < 0,
    )
    sweep(
        'B pillar | inner trim',
        [
            [
                pane(sign, 0.268 + 0.06 * (z - 1.08) + x, z, d)
                for x, d in [
                    (-0.094, -0.005),
                    (-0.069, -0.055),
                    (-0.053, -0.064),
                    (0.055, -0.064),
                    (0.078, -0.053),
                    (0.095, 0),
                ]
            ]
            for z in seq(0.837, 1.50, 32)
        ],
        cabin_dark,
        sign < 0,
    )
    sweep(
        'Rear quarter liner',
        [
            [
                pane(sign, mix(1.183, 1.93, t), z, -0.056)
                for z in seq(0.875, 1.151 + 0.058 * t + 0.071 * ease((t - 0.46) / 0.33) * (1 - t), 24)
            ]
            for t in seq(0, 1, 52)
        ],
        cabin_dark,
        sign < 0,
    )
    sweep(
        'C pillar | liner',
        [
            [canopy(q, sign * t, d) for t, d in [(0.819, -0.01), (0.864, -0.06), (0.97, -0.105), (0.99, -0.092)]]
            for q in seq(9.62, 11.89, 50)
        ],
        cabin_dark,
        sign < 0,
    )
    box('Sun visor', (-0.061, sign * 0.385, 1.49), (0.185, 0.364, 0.025), soft_black, 0.012, (0, -0.237, 0))
    for cx, z in [(0.12, 1.474), (0.866, 1.453)]:
        trace(
            'Roof assist grip',
            lambda x, y, h: (x, sign * y, h),
            [
                (cx - 0.098, 0.641, z + 0.009),
                (cx - 0.079, 0.616, z - 0.02),
                (cx, 0.613, z - 0.026),
                (cx + 0.079, 0.616, z - 0.02),
                (cx + 0.098, 0.643, z + 0.01),
            ],
            0.0105,
            steel,
        )
for a, b in [(4.39, 4.99), (9.30, 9.92)]:
    sweep(
        'Headliner | cross beam',
        [[canopy(q, t, -0.044) for t in seq(-0.925, 0.925, 54)] for q in seq(a, b, 10)],
        soft_black,
        True,
    )
box('Roof | switch panel', (0.03, 0, 1.516), (0.081, 0.209, 0.024), black, 0.011)
for k in (-1, 1):
    box('Cabin | map lamp', (0.03, 0.069 * k, 1.503), (0.033, 0.045, 0.004), hud_glow, 0.002)

group('06E  |  Luggage · 前后备厢')
# Raised load floor and built-up arch covers follow the envelope behind the bench.
box('Boot | rear seat plinth', (1.245, 0, 0.53), (0.2, 1.397, 0.137), black, 0.018)
box('Boot | load floor', (1.807, 0, 0.661), (1.226, 1.31, 0.085), carpet, 0.028)
box('Boot | carpet insert', (1.793, 0, 0.702), (0.978, 1.056, 0.008), cabin_dark, 0.004)
box('Boot | loading sill', (2.282, 0, 0.791), (0.156, 1.222, 0.161), black, 0.027)
box('Boot | threshold plate', (2.29, 0, 0.872), (0.096, 1.068, 0.007), steel, 0.003)
for sign in [-1, 1]:
    rows = []
    for x in seq(1.194, 2.29, 52):
        w = 0.601 - 0.074 * gauss((x - 1.59) / 0.302)
        z = 1.118 + 0.017 * gauss((x - 1.754) / 0.42)
        rows.append(
            [
                (x, sign * y, h)
                for y, h in [
                    (w, 0.651),
                    (w, 0.824),
                    (w + 0.04, 0.933),
                    (0.598, z - 0.047),
                    (0.656, z),
                    (0.705, z - 0.02),
                    (0.716, 0.669),
                ]
            ]
        )
    sweep('Boot | wheel housing liner', rows, carpet, sign < 0, True)
    for edgeRow in [rows[0], rows[-1]]:
        mesh('Boot | end trim', edgeRow, [tuple(range(len(edgeRow)))], carpet, False)
    box('Boot | lamp module', (1.956, sign * 0.584, 0.91), (0.134, 0.018, 0.041), black, 0.008)
    box('Boot | cargo light', (1.95, sign * 0.573, 0.911), (0.062, 0.004, 0.019), led_soft, 0.002)
    for x in [1.464, 2.122]:
        line(
            'Boot | anchor loop',
            [(x + 0.025 * cos(a), sign * 0.488, 0.716 + 0.013 * sin(a)) for a in seq(0, pi * 2, 36)[:-1]],
            0.003,
            steel,
            True,
        )
box('Boot | handle', (2.106, 0, 0.707), (0.065, 0.142, 0.009), black, 0.004)
box('Boot | pull bar', (2.121, 0, 0.712), (0.014, 0.123, 0.005), satin, 0.002)
for i in range(-17, 18):
    box('Boot | sill rib', (2.29, i * 0.029, 0.876), (0.063, 0.004, 0.003), black, 0.001)


# The dished front tub remains under the bonnet and is exposed in the linked layout scene.
def binPoint(a, rx, ry, h):
    c, s = cos(a), sin(a)
    contour = (abs(c) ** 3.35 + abs(s) ** 3.35) ** (-1 / 3.35)
    return (-1.723 + rx * c * contour, ry * s * contour * (1 + 0.104 * c), h + 0.103 * c * contour)


tub_sections = [
    (0.321, 0.454, 0.451),
    (0.348, 0.502, 0.48),
    (0.402, 0.541, 0.726),
    (0.406, 0.549, 0.755),
    (0.417, 0.561, 0.762),
    (0.453, 0.593, 0.762),
    (0.461, 0.597, 0.749),
    (0.431, 0.573, 0.404),
    (0.320, 0.451, 0.398),
]
sweep(
    'Frunk | moulded tub',
    [[binPoint(a, *section) for a in seq(0, 2 * pi, 104)[:-1]] for section in tub_sections],
    black,
    True,
    True,
)
mesh(
    'Frunk | ribbed floor',
    [binPoint(a, *tub_sections[0]) for a in seq(0, 2 * pi, 104)[:-1]],
    [tuple(range(104))],
    cabin_dark,
)
line(
    'Frunk | opening gasket',
    [binPoint(a, 0.419, 0.565, 0.766) for a in seq(0, 2 * pi, 104)[:-1]],
    0.009,
    soft_black,
    True,
)
for i in range(-10, 11):
    line('Frunk | rib', [(-1.723 + t, i * 0.038, 0.454 + 0.321 * t) for t in (-0.229, 0.229)], 0.004, steel)
# The tub flange runs into the front bulkhead beneath the cowl.
for sign in (-1, 1):
    box('Frunk | carrier', (-1.154, sign * 0.422, 0.517), (0.319, 0.158, 0.282), black, 0.065)
    box('Boot | lower side support', (1.699, sign * 0.494, 0.487), (1.08, 0.173, 0.302), black, 0.047)
    box('Boot | wheel arch return', (2.277, sign * 0.650, 0.897), (0.071, 0.127, 0.390), carpet, 0.034)
    box('Boot | recliner lever', (1.797, sign * 0.572, 0.922), (0.077, 0.022, 0.052), black, 0.010)
    box('Boot | recliner trim', (1.797, sign * 0.559, 0.922), (0.042, 0.006, 0.017), steel, 0.002)
box('Frunk | rear bulkhead', (-0.965, 0, 0.610), (0.186, 1.321, 0.431), black, 0.073)
box('Frunk | service cover', (-1.124, 0, 0.807), (0.289, 1.165, 0.15), soft_black, 0.049)
for i in range(-8, 9):
    box('Frunk | service louvre', (-1.114, i * 0.059, 0.882), (0.124, 0.011, 0.009), black, 0.004)

for s in (-1, 1):
    cheek = [
        (-0.896, 0.965),
        (-0.745, 1.017),
        (-0.514, 1.006),
        (-0.421, 0.982),
        (-0.354, 0.878),
        (-0.387, 0.734),
        (-0.508, 0.576),
        (-0.737, 0.479),
        (-0.851, 0.566),
    ]
    patch('Dashboard | end cover', lambda x, z: (x, 0.772 * s, z), cheek, cabin_dark, flip=s > 0)
    trace('Dashboard | end seam', lambda x, z: (x, 0.773 * s, z), cheek, 0.003, black, True)


group('06F  |  Cockpit · 仪表台')


# AI modified: model visible controls and their supporting structure from the current YU7 cabin views.
def createCockpit():
    pine = mat('Cockpit | deep green leather', (0.013, 0.028, 0.026), 0, 0.48)
    pearl = mat('Cockpit | warm satin aluminium', (0.47, 0.406, 0.354), 0.68, 0.29)
    edge = mat('Cockpit | shaded piping', (0.22, 0.169, 0.121), 0, 0.63)
    thread = mat('Cockpit | leather stitch', (0.46, 0.363, 0.272), 0, 0.69)
    suede = mat('Cockpit | charging pad suede', (0.375, 0.296, 0.216), 0, 0.85)
    white = mat('Displays | ice white', (0.84, 0.94, 1), 0, 0.44, emit=1.65)
    violet = mat('Displays | amethyst', (0.29, 0.068, 0.70), 0, 0.45, emit=1.25)
    blue = mat('Displays | electric blue', (0.01, 0.25, 0.92), 0, 0.45, emit=1.55)
    teal = mat('Displays | mint', (0.003, 0.69, 0.52), 0, 0.45, emit=1.17)
    red = mat('Cockpit | red dial', (0.68, 0.023, 0.006), 0.2, 0.35, emit=0.22)

    # A shared local frame sets the rake of every button, screen marking and trim ring.
    def frame(c, pitch):
        basis = Matrix.Rotation(-pitch, 3, 'Y')
        origin = Vector(c)

        def point(x, y, z):
            return origin + basis @ Vector((x, y, z))

        return point

    def legend(label, origin, size, pitch=0, finish=white):
        lettering(
            'Cabin | ' + label, label, origin, (cos(pitch), 0, sin(pitch)), (-sin(pitch), 0, cos(pitch)), size, finish
        )
        font = col.objects[-1].data
        font.extrude = 0.000042
        font.bevel_depth = 0.000012
        font.resolution_u = 4
        font.bevel_resolution = 0

    def ellipse(center, axis1, axis2, power=2, steps=64):
        points = []
        for a in seq(0, 2 * pi, steps)[:-1]:
            k = (abs(cos(a)) ** power + abs(sin(a)) ** power) ** (-1 / power)
            points.append(Vector(center) + Vector(axis1) * (k * cos(a)) + Vector(axis2) * (k * sin(a)))
        return points

    # The top pad tapers under the windscreen and turns towards both front doors.
    def dash(x, y, z):
        t = y / 0.785
        return (x + 0.082 * t**4 + 0.017 * t * t, y, z - 0.043 * t**4 - 0.009 * t * t)

    def fascia(name, section, finish):
        curve = path(section, n=5)
        sweep(name, [[dash(x, y, z) for x, z in curve] for y in seq(-0.785, 0.785, 64)], finish, flip=True)

    fascia(
        'Dash | padded top',
        [
            (-0.965, 0.967),
            (-0.903, 1.042),
            (-0.794, 1.061),
            (-0.61, 1.066),
            (-0.529, 1.057),
            (-0.505, 1.048),
            (-0.505, 1.037),
            (-0.549, 1.027),
            (-0.619, 1.021),
        ],
        pine,
    )
    fascia('Dash | wraparound air outlet', [(-0.588, 1.035), (-0.562, 1.013), (-0.552, 0.983), (-0.52, 0.969)], shadow)
    fascia(
        'Dash | ivory leather',
        [
            (-0.545, 0.977),
            (-0.511, 0.987),
            (-0.47, 0.967),
            (-0.444, 0.923),
            (-0.429, 0.852),
            (-0.445, 0.792),
            (-0.496, 0.776),
            (-0.566, 0.777),
        ],
        cabin_tan,
    )
    fascia(
        'Dash | knee pad',
        [
            (-0.461, 0.789),
            (-0.49, 0.756),
            (-0.536, 0.625),
            (-0.637, 0.554),
            (-0.807, 0.541),
            (-0.873, 0.41),
            (-0.875, 0.325),
        ],
        cabin_dark,
    )
    for x, z, radius, finish in [
        (-0.52, 1.055, 0.00095, edge),
        (-0.512, 1.052, 0.00055, thread),
        (-0.521, 1.032, 0.002, steel),
        (-0.547, 1.009, 0.0018, black),
        (-0.544, 0.997, 0.0018, black),
        (-0.492, 0.982, 0.0011, edge),
    ]:
        line('Dash | seam', [dash(x, y, z) for y in seq(-0.78, 0.78, 72)], radius, finish)
    for sign in (-1, 1):
        for r, m in [(0.041, pearl), (0.038, shadow), (0.029, steel)]:
            line(
                'Dash | side grille',
                [dash(-0.609 + r * cos(a), sign * 0.675 + r * sin(a), 1.066) for a in seq(0, 2 * pi, 48)[:-1]],
                0.00155,
                m,
                True,
            )
        for j in range(-7, 8):
            half = sqrt(0.036**2 - (0.0049 * j) ** 2)
            line(
                'Dash | speaker slot',
                [dash(-0.609 + d, sign * 0.675 + 0.0049 * j, 1.066) for d in seq(-half, half, 8)],
                0.00116,
                shadow,
            )
    for y in (-0.683, 0.683):
        ball('Dash | side button', dash(-0.448, y, 0.926), (0.007, 0.013, 0.011), pearl)
    line('Passenger | glove box seam', [dash(-0.455, y, 0.784) for y in seq(0.21, 0.732, 44)], 0.0013, shadow)
    for y, w, h, x, z in [
        (-0.557, 0.112, 0.22, -0.688, 0.46),
        (-0.403, 0.098, 0.054, -0.614, 0.47),
        (-0.284, 0.047, 0.169, -0.628, 0.438),
    ]:
        box('Driver | pedal', (x, y, z), (0.023, w, h), steel, 0.01, (0, -0.4, 0))
        line('Driver | pedal mount', [(x - 0.1, y, z - 0.035), (x - 0.01, y, z)], 0.012, black)
        for i in range(-3, 4):
            box(
                'Driver | grip',
                (x + 0.011, y + i * w / 8, z + 0.004),
                (0.005, 0.0035, h * 0.8),
                black,
                0.001,
                (0, -0.4, 0),
            )

    # Keep all three fields of the reflected instrument strip inside the curved windscreen.
    def hud(x, y, z):
        return (-0.739 + 0.168 * (y / 0.72) ** 2 + x - 0.52 * z, y, 1.099 - 0.043 * (y / 0.72) ** 4 + z)

    sweep(
        'HyperVision | dark frit',
        [[hud(0, y, z) for z in (-0.054, 0.009, 0.035 - 0.015 * (y / 0.72) ** 6)] for y in seq(-0.73, 0.73, 84)],
        black,
    )

    def stroke(points, color, r=0.00075):
        line('HyperVision | graphic', [hud(0.002, y, z) for y, z in points], r, color, res=1)

    for j in range(-11, 12):
        t = j / 11
        if abs(j) > 1:
            stroke([(-0.409 + 0.05 * t, -0.021), (-0.409 + 0.089 * t, 0.017 - 0.012 * t * t)], violet, 0.00055)
        stroke([(0.412 + 0.0048 * j, -0.017), (0.412 + 0.0048 * j, -0.001 + 0.009 * cos(j * 0.58))], teal, 0.0011)
    for i in (0, 1, 2):
        stroke([(t * 0.076, 0.014 - 0.03 * t * t - 0.0025 * i) for t in seq(-1, 1, 36)], blue, 0.0006)
    for label, y, z, size in [
        ('P', -0.409, 0, 0.03),
        ('541 km', -0.526, 0, 0.011),
        ('READY', -0.298, 0.003, 0.009),
        ('08:16', -0.119, 0.002, 0.021),
        ('23°', 0.105, 0.002, 0.012),
        ('Dream with You', 0.292, 0, 0.011),
    ]:
        legend(label, hud(0.005, y, z), size, 0.48)

    # The flat lower rim, two-tone grip and lower spoke share a tilted plane.
    tilt = 0.371
    sw = frame((-0.258, -0.403, 0.929), tilt)
    rotation = (0, -tilt, 0)

    def wheelRing(x, y, z, w, h, power=2):
        return [sw(x, p.y + y, p.z + z) for p in ellipse((0, 0, 0), (0, w, 0), (0, 0, h), power, 96)]

    rim = [
        (-0.110, 0.128),
        (-0.064, 0.151),
        (0, 0.157),
        (0.064, 0.151),
        (0.110, 0.128),
        (0.151, 0.079),
        (0.17, 0.007),
        (0.153, -0.071),
        (0.112, -0.126),
        (0.074, -0.142),
        (0, -0.146),
        (-0.074, -0.142),
        (-0.112, -0.126),
        (-0.153, -0.071),
        (-0.17, 0.007),
        (-0.151, 0.079),
    ]
    grip = path(rim, True, 9)
    line('Wheel | leather wrap', [sw(-0.003, y, z) for y, z in grip], 0.0188, pine, True, 7)
    line('Wheel | ivory grip', [sw(0.001, y * 0.974, z * 0.972) for y, z in grip], 0.0175, cabin_tan, True, 7)
    line('Wheel | inside seam', [sw(0.012, y * 0.899, z * 0.895) for y, z in grip], 0.00077, thread, True, 2)
    for y in (-0.0025, 0, 0.0025):
        line(
            'Wheel | centre stripe',
            [sw(-0.001 + 0.021 * cos(a), y, 0.155 + 0.021 * sin(a)) for a in seq(0, 2 * pi, 36)[:-1]],
            0.00155,
            pearl,
            True,
        )
    box('Driver | column', (-0.407, -0.403, 0.878), (0.224, 0.111, 0.107), cabin_dark, 0.034, rotation)
    for sign in (-1, 1):
        box(
            'Wheel | control bridge', sw(-0.004, sign * 0.105, 0.009), (0.036, 0.105, 0.061), cabin_tan, 0.016, rotation
        )
        box(
            'Wheel | thumb switch panel', sw(0.014, sign * 0.119, 0.012), (0.007, 0.068, 0.039), pearl, 0.0034, rotation
        )
        box('Wheel | roller socket', sw(0.019, sign * 0.12, 0.013), (0.006, 0.024, 0.013), shadow, 0.0028, rotation)
        box('Wheel | knurled roller', sw(0.022, sign * 0.12, 0.013), (0.009, 0.019, 0.01), silver, 0.0043, rotation)
        for dy in (-0.022, 0.022):
            legend('+' if dy > 0 else '-', sw(0.0177, sign * 0.119 + dy, 0.012), 0.008, tilt, black)
        p = sw(0.016, sign * 0.079, -0.054)
        line('Wheel | mode dial', [sw(-0.025, sign * 0.070, -0.050), p], 0.016, pearl)
        line(
            'Wheel | dial accent',
            wheelRing(0.0166, sign * 0.079, -0.054, 0.013, 0.013),
            0.0013,
            red if sign > 0 else steel,
            True,
        )
        line('Wheel | dial face', [sw(0.0164, sign * 0.079, -0.054), sw(0.017, sign * 0.079, -0.054)], 0.0114, black)
        if sign > 0:
            legend('DRIVE', sw(0.0173, 0.079, -0.051), 0.0058, tilt)
            legend('MODE', sw(0.0173, 0.079, -0.057), 0.0058, tilt)
        else:
            line('Wheel | assistance control', wheelRing(0.0173, -0.079, -0.054, 0.006, 0.006), 0.00058, white, True)
            legend('A', sw(0.0174, -0.079, -0.054), 0.009, tilt)
        line('Driver | column lever', [sw(-0.11, sign * 0.049, 0.014), sw(-0.095, sign * 0.17, 0.012)], 0.009, black)
        box('Driver | column control', sw(-0.094, sign * 0.164, 0.012), (0.033, 0.077, 0.03), black, 0.013, rotation)
        line('Wheel | lower spoke', [sw(0, sign * 0.036, -0.05), sw(0.002, sign * 0.022, -0.136)], 0.0095, pearl)
    box('Wheel | bottom trim', sw(0.002, 0, -0.136), (0.018, 0.056, 0.014), pearl, 0.005, rotation)
    sweep(
        'Wheel | airbag module',
        [
            wheelRing(x, 0, -0.004, r, r * 0.968, 2.76)
            for x, r in [
                (-0.05, 0.05),
                (-0.027, 0.072),
                (-0.006, 0.074),
                (0.018, 0.069),
                (0.025, 0.065),
                (0.027, 0.056),
                (0.028, 0.001),
            ]
        ],
        cabin_tan,
        flip=True,
        wrap=True,
    )
    line('Wheel | horn seam', wheelRing(0.027, 0, -0.004, 0.055, 0.053, 2.75), 0.00067, thread, True)
    legend('xiaomi', sw(0.0289, 0, 0.003), 0.0145, tilt, steel)
    legend('AIRBAG', sw(0.0289, 0, -0.029), 0.0053, tilt, edge)

    # A hollow bridge leaves the lower storage shelf open from either side.
    bridge = [
        (-0.58, 0.795, 0.204, 0.174),
        (-0.46, 0.787, 0.165, 0.132),
        (-0.368, 0.767, 0.147, 0.098),
        (-0.203, 0.726, 0.143, 0.078),
        (-0.108, 0.716, 0.143, 0.084),
        (-0.007, 0.718, 0.144, 0.126),
        (0.087, 0.728, 0.145, 0.241),
        (0.24, 0.73, 0.145, 0.27),
        (0.349, 0.716, 0.138, 0.29),
        (0.388, 0.66, 0.13, 0.242),
    ]
    shell = []
    for x, z, w, h in path(bridge, n=5):
        edges = [
            (-w + 0.014, z),
            (w - 0.014, z),
            (w - 0.005, z - 0.003),
            (w, z - 0.011),
            (w, z - h + 0.015),
            (w - 0.01, z - h),
            (-w + 0.01, z - h),
            (-w, z - h + 0.015),
            (-w, z - 0.011),
            (-w + 0.005, z - 0.003),
        ]
        shell.append([(x, y, height) for y, height in edges])
    sweep(
        'Console | floating bridge',
        shell,
        cabin_tan,
        wrap=True,
        mats=[cabin_tan, pine],
        face_mat_fn=lambda j, k: int(k in (4, 5, 6)),
    )
    for sign in (-1, 1):
        line(
            'Console | edge stitching',
            [(x, sign * (w - 0.011), z + 0.00025) for x, z, w, h in path(bridge, n=8)],
            0.00065,
            thread,
        )
        box('Console | rear vent', (0.386, sign * 0.061, 0.577), (0.016, 0.107, 0.053), shadow, 0.007)
        for k in range(-2, 3):
            box('Console | vent slat', (0.394, sign * 0.061, 0.577 + k * 0.009), (0.009, 0.099, 0.0025), steel, 0.0011)
        box('Console | armrest', (0.194, sign * 0.0705, 0.74), (0.316, 0.139, 0.064), cabin_tan, 0.022)
        line(
            'Console | armrest piping',
            ellipse((0.194, sign * 0.0705, 0.749), (0.1575, 0, 0), (0, 0.0696, 0), 12),
            0.00082,
            edge,
            True,
        )
    box('Console | storage base', (0.173, 0, 0.468), (0.421, 0.26, 0.235), pine, 0.036)
    box('Console | rear pedestal', (0.353, 0, 0.545), (0.069, 0.252, 0.238), pine, 0.024)
    box('Console | lower tray', (-0.252, 0, 0.404), (0.52, 0.251, 0.082), cabin_dark, 0.031)
    box('Console | rubber mat', (-0.251, 0, 0.445), (0.44, 0.213, 0.006), black, 0.0027)
    box('Console | rear controls', (0.389, 0, 0.49), (0.008, 0.174, 0.086), onyx, 0.003)
    legend('22.5°     AUTO      22.5°', (0.3934, 0, 0.496), 0.012)
    line('Console | rear climate indicator', [(0.3937, -0.061, 0.476), (0.3937, 0.061, 0.476)], 0.0011, blue)
    # The rear passenger control is a separate landscape touch panel above the air slots.
    box('Rear display | bevel', (0.402, 0, 0.63), (0.038, 0.221, 0.125), pearl, 0.017)
    box('Rear display | glass', (0.420, 0, 0.63), (0.009, 0.209, 0.113), onyx, 0.0044)
    box(
        'Rear display | UI',
        (0.425, 0, 0.638),
        (0.002, 0.196, 0.080),
        mat('Rear screen | midnight', (0.012, 0.038, 0.115), rough=0.31, emit=0.52),
        0.0009,
    )
    legend('13 : 11', (0.4267, 0, 0.642), 0.035)
    legend('22.5        AUTO        22.5', (0.4267, 0, 0.61), 0.0095)
    for j in range(2):
        box('Rear display | vent', (0.425, 0, 0.581 + j * 0.007), (0.005, 0.175, 0.003), steel, 0.001)
    box('Console | rear upper cover', (0.371, 0, 0.673), (0.039, 0.247, 0.084), cabin_tan, 0.017)
    box('Console | hinge trim', (0.022, 0, 0.735), (0.029, 0.284, 0.054), pearl, 0.012)
    box('Console | latch', (0.022, 0, 0.762), (0.014, 0.05, 0.004), steel, 0.0019)
    box('Console | charging surround', (-0.278, 0, 0.753), (0.211, 0.22, 0.017), pearl, 0.007, (0, 0.226, 0))
    for sign in (-1, 1):
        box(
            'Console | wireless charger',
            (-0.277, sign * 0.053, 0.763),
            (0.199, 0.102, 0.011),
            suede,
            0.004,
            (0, 0.226, 0),
        )
        for r in (0.006, 0.009):
            line(
                'Console | Qi glyph',
                ellipse((-0.276, sign * 0.053, 0.7688), (r, 0, -0.23 * r), (0, r, 0)),
                0.00036,
                edge,
                True,
            )
        box('Console | anti-slip curb', (-0.172, sign * 0.053, 0.744), (0.008, 0.102, 0.014), steel, 0.003)
        box('Console | charger lip', (-0.18, sign * 0.053, 0.735), (0.018, 0.103, 0.008), pearl, 0.003, (0, 0.226, 0))
        ball('Console | cupholder base', (-0.078, sign * 0.06, 0.718), (0.044, 0.044, 0.0018), suede)
        for r, z, depth, finish in [
            (0.047, 0.719, 0.0022, pearl),
            (0.044, 0.719, 0.0018, black),
            (0.041, 0.719, 0.0018, edge),
        ]:
            line(
                'Console | cupholder trim', ellipse((-0.078, sign * 0.06, z), (r, 0, 0), (0, r, 0)), depth, finish, True
            )
        for a in seq(pi / 4, 7 * pi / 4, 3):
            line(
                'Console | cup grip',
                [(-0.078 + r * cos(a), sign * 0.06 + r * sin(a), 0.720) for r in (0.028, 0.038)],
                0.0016,
                steel,
            )
    box('Console | phone divider', (-0.272, 0, 0.766), (0.171, 0.006, 0.018), pearl, 0.0029, (0, 0.226, 0))

    # The miniature YU7 and climate dock are editable geometry on the inclined screen.
    angle = 0.196
    screen = frame((-0.383, 0, 0.95), angle)
    box('Display | pivot', (-0.441, 0, 0.868), (0.083, 0.109, 0.075), black, 0.021)
    box('Display | aluminium frame', screen(0, 0, 0), (0.022, 0.35, 0.233), steel, 0.009, (0, -angle, 0))
    box('Display | black bezel', screen(0.011, 0, 0), (0.004, 0.346, 0.229), onyx, 0.0019, (0, -angle, 0))
    sky = mat('Display | dusk background', (0.11, 0.18, 0.30), 0, 0.51)
    tree = sky.node_tree
    coords = tree.nodes.new('ShaderNodeTexCoord')
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(coords.outputs['Generated'], split.inputs[0])
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    tree.links.new(split.outputs['Z'], ramp.inputs[0])
    ramp.color_ramp.elements[0].color = (0.021, 0.026, 0.033, 1)
    ramp.color_ramp.elements[1].color = (0.032, 0.082, 0.194, 1)
    for level, tone in [
        (0.28, (0.18, 0.16, 0.138, 1)),
        (0.405, (0.568, 0.521, 0.386, 1)),
        (0.68, (0.188, 0.273, 0.37, 1)),
    ]:
        ramp.color_ramp.elements.new(level).color = tone
    bsdf = tree.nodes.get('Principled BSDF')
    tree.links.new(ramp.outputs[0], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = 0.94
    bsdf.inputs['Base Color'].default_value = (0.002, 0.003, 0.006, 1)
    box('Display | landscape panel', screen(0.013, 0, 0), (0.001, 0.336, 0.219), sky, 0, (0, -angle, 0))

    def graphic(name, outline, depth, color):
        mesh('Display | ' + name, [screen(depth, y, z) for y, z in outline], [tuple(range(len(outline)))], color, False)

    def iconLine(coords, color=white, r=0.00065):
        line('Display | detail', [screen(0.0158, y, z) for y, z in coords], r, color, res=1)

    carColor = mat('Display | glacier blue', (0.021, 0.078, 0.128), 0.22, 0.35, emit=0.78)
    graphic(
        'cargo shadow',
        [(0.02 + 0.107 * cos(a), -0.051 + 0.006 * sin(a)) for a in seq(0, 2 * pi, 44)[:-1]],
        0.0137,
        black,
    )
    graphic(
        'vehicle',
        path(
            [
                (-0.083, -0.039),
                (-0.082, -0.023),
                (-0.069, -0.006),
                (-0.031, 0.002),
                (0.004, 0.023),
                (0.045, 0.027),
                (0.078, 0.022),
                (0.112, 0.005),
                (0.119, -0.009),
                (0.117, -0.038),
                (0.102, -0.043),
                (-0.028, -0.046),
                (-0.07, -0.045),
            ],
            True,
            4,
        ),
        0.014,
        carColor,
    )
    graphic('canopy', [(-0.024, 0.002), (0.008, 0.021), (0.041, 0.024), (0.065, 0.021), (0.098, 0.005)], 0.0143, black)
    graphic('windshield', [(-0.025, 0.002), (0.008, 0.021), (0.028, 0.022), (0.004, 0.003)], 0.0145, steel)
    graphic('intake', [(-0.080, -0.039), (-0.073, -0.028), (-0.038, -0.027), (-0.033, -0.038)], 0.0144, black)
    iconLine([(-0.039, -0.017), (-0.021, -0.012)], white, 0.00092)
    iconLine([(-0.081, -0.017), (-0.075, -0.018)], white, 0.00078)
    iconLine([(-0.018, -0.011), (0.017, -0.004), (0.104, -0.003)], hud_glow, 0.00094)
    iconLine([(0.11, -0.005), (0.118, -0.007)], red, 0.001)
    iconLine([(0.041, 0.003), (0.043, 0.022)], steel, 0.0012)
    for y, r in [(-0.012, 0.018), (0.093, 0.016)]:
        graphic('tire', [(y + r * cos(a), -0.035 + r * sin(a)) for a in seq(0, 2 * pi, 32)[:-1]], 0.015, shadow)
        for a in seq(0, 2 * pi, 5)[:-1]:
            iconLine([(y, -0.035), (y + 0.011 * cos(a), -0.035 + 0.011 * sin(a))], pearl, 0.00135)
    for txt, y, z, size in [
        ('08:16', -0.129, 0.068, 0.023),
        ('THU', -0.145, 0.048, 0.011),
        ('05 / 22', -0.137, 0.035, 0.013),
        ('P     R     N     D       541 km', -0.12, 0.099, 0.0068),
        ('5G      23°     08:16', 0.128, 0.099, 0.0069),
        ('23.5°', -0.134, -0.097, 0.009),
        ('23.5°', 0.14, -0.097, 0.009),
        ('Dream with You', 0.064, -0.096, 0.0067),
    ]:
        legend(txt, screen(0.015, y, z), size, angle)
    for j, finish in enumerate([white, blue, teal, violet, red, teal]):
        box(
            'Display | app tile',
            screen(0.0148, -0.069 + j * 0.019, -0.095),
            (0.001, 0.011, 0.011),
            finish,
            0.00045,
            (0, -angle, 0),
        )
        legend(['M', 'N', 'C', 'P', 'V', 'S'][j], screen(0.0156, -0.069 + j * 0.019, -0.095), 0.008, angle, black)
    group('06H  |  Windshield module · 内后视镜')
    box('Windscreen | camera housing', (-0.156, 0, 1.478), (0.226, 0.191, 0.063), black, 0.028, (0, -0.28, 0))
    # AI modified: mask the windshield camera mount with the dark upper ceramic band.
    sweep('Windscreen | camera mask', [[canopy(q, u * half, -.002) for u in seq(-1,1,28)]
          for q, half in path([(3.65,.155),(3.70,.179),(3.97,.205),(4.27,.279),(4.58,.325)],n=6)], black)
    # The forward cameras sit just below the ceramic band.
    for y in (-.028, .028):
        for x, radius, finish in [(-.266,.016,black),(-.271,.012,steel),(-.274,.010,lens),(-.276,.006,shadow)]:
            ball('Windscreen | camera optic', (x,y,1.450), (.004,radius,radius), finish)
    line('Mirror | mount', [(-0.169, 0, 1.459), (-0.131, 0, 1.395)], 0.014, black)
    box('Mirror | rear view', (-0.116, 0, 1.388), (0.029, 0.244, 0.068), black, 0.014, (0, -0.125, -0.13))
    box('Mirror | glass', (-0.101, 0, 1.39), (0.003, 0.233, 0.059), steel, 0.00145, (0, -0.125, -0.13))


createCockpit()


group('06G  |  Seating · 座椅')


# AI modified: use shaped seat sections in metres so the backrests, rails and
# integrated rear bench fit the footwells and the sloping roof independently.
def createSeats():
    # A linked dashboard photograph can omit just the two backrests in front of its lens.
    backs = bpy.data.collections.new('06J  |  Front backrests · 前排靠背')
    scene.collection.children.link(backs)
    welt = mat('Seats | Leather piping', (0.398, 0.290, 0.195), rough=0.57)
    seam = mat('Seats | Seam shadow', (0.160, 0.110, 0.068), rough=0.76)
    linen = mat('Seats | Linen thread', (0.87, 0.755, 0.625), rough=0.60)
    shroud = mat('Seats | Satin graphite shell', (0.026, 0.035, 0.037), rough=0.39)
    release = mat('Seats | Belt release', (0.47, 0.018, 0.010), rough=0.40)

    # Perforations are laid out on each cushion's two in-plane axes.
    def ventilatedLeather(axis):
        leather = mat('Seats | Perforated leather ' + axis, (0.63, 0.51, 0.395), rough=0.53)
        nt = leather.node_tree

        def node(kind):
            return nt.nodes.new('ShaderNode' + kind)

        def mathOp(op, a, b=None):
            n = node('Math')
            n.operation = op
            nt.links.new(a, n.inputs[0])
            if isinstance(b, float):
                n.inputs[1].default_value = b
            elif b is not None:
                nt.links.new(b, n.inputs[1])
            return n.outputs[0]

        xyz = node('SeparateXYZ')
        nt.links.new(node('TexCoord').outputs['Object'], xyz.inputs[0])

        def wave(direction):
            return mathOp('SINE', mathOp('MULTIPLY', xyz.outputs[direction], 2 * pi / 0.0046))

        spots = mathOp('MULTIPLY', wave('Y'), wave(axis))
        mask = mathOp('MINIMUM', mathOp('MULTIPLY', mathOp('SUBTRACT', spots, 0.77), 6.0), 1.0)
        tint = node('MixRGB')
        tint.inputs[1].default_value = (0.629, 0.504, 0.394, 1)
        tint.inputs[2].default_value = (0.091, 0.063, 0.044, 1)
        nt.links.new(mask, tint.inputs[0])
        bsdf = nt.nodes.get('Principled BSDF')
        nt.links.new(tint.outputs[0], bsdf.inputs['Base Color'])
        return leather

    padMat, backMat = ventilatedLeather('X'), ventilatedLeather('Z')

    def topstitch(name, points):
        # One curve carries the entire line of short stitches.
        curve = bpy.data.curves.new(name, 'CURVE')
        curve.dimensions = '3D'
        curve.bevel_depth = 0.00042
        curve.bevel_resolution = 1
        curve.materials.append(linen)
        for a, b in zip(points, points[1:]):
            a, b = Vector(a), Vector(b)
            count = max(1, round((b - a).length / 0.006))
            for i in range(count):
                thread = curve.splines.new('POLY')
                thread.points.add(1)
                thread.points[0].co = (*a.lerp(b, i / count), 1)
                thread.points[1].co = (*a.lerp(b, (i + 0.66) / count), 1)
        link(bpy.data.objects.new(name, curve))

    def padded(name, frame, stations, joins=(), backing=None, hasBack=False, hasBolsters=True):
        # Each station sets travel, half-width, face, underside, bolster lift
        # and the seam's share of the half-width. Close each ring at the back.
        sections = path(stations, n=4)
        runs = [-1, 1]
        front = []
        for side in runs:
            for weight in [0, 0.090, 0.135, 0.17, 0.2, 0.34, 0.56, 0.76, 0.91, 0.974, 1]:
                if side == 1 and weight == 0:
                    continue
                front.append(side * weight)
            for weight in [0.043, 0.12, 0.28, 0.48, 0.64, 0.78, 0.88, 0.95, 0.99, 1.0]:
                front.append(side * (weight + 1))
        front.sort()

        def face(section, u, lift=0):
            l, w, crest, base, wing, split = section
            strength = min(1, max(0, (crest - base) / 0.05))
            t = abs(u)
            r = split * t if t <= 1 else split + (t - 1) * (1 - split)
            groove = 0.0045 * gauss((t - 1) / 0.05) if hasBolsters else 0
            fold = sum(0.004 * gauss((l - join) / 0.007) for join in joins)
            crown = -0.0075 * r * r
            if joins and hasBolsters:
                # Twin stitched channels down the centre of the ventilated insert.
                cover = ease((l - joins[0]) / 0.026) * ease((joins[-1] - l) / 0.025)
                crown -= 0.0035 * gauss((t - 0.135) / 0.054) * cover
                if hasBack:
                    crown -= 0.0025 * gauss((l - joins[-1]) / 0.042) * t * t
            if t > 1:
                crown += wing * sin((t - 1) * pi * 0.90) ** 0.82
                fold *= ease((1.18 - t) / 0.18)
            depth = crest + (crown - groove - fold) * strength + lift
            shell = (1 - r**10) ** 0.40
            depth = mix((base + crest) / 2, depth, shell)
            return frame(l, w * (r if u >= 0 else -r), depth)

        rows = []
        for section in sections:
            l, w, crest, base, wing, split = section
            row = [face(section, u) for u in front]
            for a in seq(0, pi, 16)[1:-1]:
                r = cos(a)
                depth = mix((base + crest) / 2, base, (1 - r**8) ** 0.36)
                row.append(frame(l, w * r, depth))
            rows.append(row)
        n = len(rows[0])
        faces, matIds = [], []
        for j in range(len(rows) - 1):
            start = j * n
            l = sections[j][0]
            for k in range(n):
                a, b = start + k, start + (k + 1) % n
                faces.append((a, a + n, b + n, b))
                insert = (
                    joins and joins[0] <= l <= joins[-1] and k < len(front) - 1 and abs(front[k] + front[k + 1]) < 2
                )
                matIds.append(2 if backing and k >= len(front) - 1 else 1 if insert else 0)
        # Face loops run across the top from left to right as the section advances.
        faces += [tuple(range(n)), tuple(reversed(range((len(rows) - 1) * n, len(rows) * n)))]
        matIds += [0, 0]
        mesh(
            name,
            [p for row in rows for p in row],
            faces,
            cabin_tan,
            mats=[cabin_tan, backMat if hasBack else padMat, backing or cabin_tan],
            face_mats=matIds,
        )
        for side in runs:
            if hasBolsters:
                end = joins[-1] if joins and hasBack else stations[-1][0]
                border = [st for st in sections[1:-1] if st[0] < end]
                if hasBack:
                    border.append((end, *profile(stations, end)))
                line(name + ' | inset', [face(st, side, 0.0007) for st in border], 0.00115, seam, res=1)
                if joins:
                    centre = [st for st in sections if joins[0] < st[0] < joins[-1]]
                    line(name + ' | channel', [face(st, side * 0.135, 0.0005) for st in centre], 0.00089, welt, res=1)
                    topstitch(name + ' | twin seam', [face(st, side * 0.17, 0.0008) for st in centre])
                    if hasBack:
                        contour = [
                            (end - 0.050, 1.03),
                            (end + 0.018, 1.34),
                            (end + 0.069, 1.39),
                            (end + 0.091, 1.15),
                            (end + 0.105, 0.45),
                            (end + 0.105, 0),
                        ]
                        line(
                            name + ' | shoulder seam',
                            [face((l, *profile(stations, l)), side * u, 0.001) for l, u in path(contour, n=4)],
                            0.0012,
                            welt,
                            res=1,
                        )

                topstitch(name + ' | thread', [face(st, side * 1.105, 0.00135) for st in border[1:]])
            line(name + ' | welt', [face(st, side * 1.745, 0.00125) for st in sections[1:-1]], 0.00155, welt, res=2)
        if hasBack and joins and hasBolsters:
            end = joins[-1]
            st = (end, *profile(stations, end))
            line(name + ' | satin shoulder blade', [face(st, u, 0.0048) for u in seq(-0.63, 0.63, 24)], 0.0035, silver)
        for join in joins:
            st = (join, *profile(stations, join))
            line(name + ' | joint', [face(st, u, 0.0017) for u in seq(-1, 1, 26)], 0.0011, seam, res=2)

    def headrest(tag, x, y, z, w, h):
        for side in [-1, 1]:
            # Front supports curve forward from the integrated shoulder cradle.
            mount = 0.055 if x < 0.5 else 0.012
            line(
                tag + ' | stem',
                path(
                    [
                        (x + mount, y + side * 0.062, z - h - 0.023),
                        (x + 0.021, y + side * 0.062, z - h - 0.014),
                        (x + 0.012, y + side * 0.062, z - h + 0.004),
                        (x + 0.013, y + side * 0.062, z - h + 0.044),
                    ]
                ),
                0.0085,
                steel,
            )

        def frame(t, lateral, d):
            return x - d + 0.016 * t, y + lateral, z - h * (1 - t)

        padded(
            tag + ' | head restraint',
            frame,
            [
                (0, w * 0.63, 0.033, 0.012, 0, 0.73),
                (0.055, w * 0.85, 0.060, -0.022, 0.003, 0.73),
                (0.17, w * 0.96, 0.072, -0.041, 0.005, 0.73),
                (0.52, w, 0.074, -0.048, 0.007, 0.73),
                (0.83, w * 0.958, 0.083, -0.041, 0.004, 0.73),
                (0.958, w * 0.81, 0.075, -0.022, 0.001, 0.73),
                (1, w * 0.55, 0.038, 0.022, 0, 0.73),
            ],
            hasBack=True,
            hasBolsters=False,
        )

    def buckle(x, y, z):
        box('Seat belt | socket', (x, y, z), (0.057, 0.029, 0.086), shroud, 0.009, (0, -0.23, 0))
        box('Seat belt | red tab', (x - 0.016, y, z + 0.042), (0.035, 0.023, 0.007), release, 0.003, (0, -0.23, 0))
        box('Seat belt | slot', (x + 0.009, y, z + 0.047), (0.007, 0.016, 0.0025), shadow, 0.001, (0, -0.23, 0))

    for s in [-1, 1]:
        y = s * 0.405
        tag = 'Driver' if s < 0 else 'Passenger'
        for sign in [-1, 1]:
            box(tag + ' | rail', (-0.008, y + sign * 0.168, 0.357), (0.437, 0.040, 0.034), black, 0.006)
            box(tag + ' | guide', (0.017, y + sign * 0.168, 0.384), (0.343, 0.031, 0.025), steel, 0.005)
        box(tag + ' | plinth', (0.001, y, 0.443), (0.371, 0.410, 0.119), shroud, 0.036)
        box(tag + ' | bolster switch panel', (0.027, y + s * 0.203, 0.460), (0.278, 0.037, 0.086), black, 0.016)
        for x, angle in [(-0.040, -0.09), (0.034, 0.48)]:
            box(
                tag + ' | adjustment',
                (x, y + s * 0.225, 0.462),
                (0.056 if x < 0 else 0.015, 0.011, 0.017 if x < 0 else 0.043),
                silver,
                0.005,
                (0, angle, 0),
            )
        knob = Vector((0.081, y + s * 0.226, 0.462))
        for r, offset, finish in [(0.021, 0, steel), (0.017, 0.004, silver), (0.015, 0.007, black)]:
            line(
                tag + ' | rotary switch',
                [knob + Vector((r * cos(a), s * offset, r * sin(a))) for a in seq(0, 2 * pi, 36)[:-1]],
                0.0023,
                finish,
                True,
                res=2,
            )
        ball(tag + ' | adjustment dial', knob + Vector((0, s * 0.007, 0)), (0.014, 0.004, 0.014), silver)
        for skew in [-1, 1]:
            line(
                tag + ' | dial inset',
                [knob + Vector((t, s * 0.011, skew * t)) for t in [-0.008, 0.008]],
                0.001,
                steel,
                res=1,
            )
        # Ivory thigh extension and turned-up bolsters at the outer cushion edges.
        padded(
            tag + ' | seat base',
            lambda x, v, d: (x, y + v, d),
            [
                (-0.238, 0.148, 0.566, 0.530, 0.002, 0.74),
                (-0.229, 0.193, 0.598, 0.500, 0.005, 0.70),
                (-0.198, 0.227, 0.622, 0.482, 0.010, 0.68),
                (-0.135, 0.244, 0.632, 0.475, 0.026, 0.67),
                (-0.060, 0.247, 0.623, 0.474, 0.046, 0.637),
                (0.043, 0.245, 0.604, 0.471, 0.058, 0.615),
                (0.129, 0.243, 0.589, 0.468, 0.051, 0.606),
                (0.190, 0.226, 0.583, 0.468, 0.034, 0.60),
                (0.213, 0.193, 0.553, 0.483, 0.009, 0.62),
                (0.219, 0.155, 0.527, 0.511, 0, 0.65),
            ],
            (-0.133, 0.127),
            shroud,
        )
        restStart = len(col.objects)

        def frontBack(z, lateral, depth):
            return 0.158 + 0.272 * (z - 0.575) - depth, y + lateral, z

        padded(
            tag + ' | reclining back',
            frontBack,
            [
                (0.521, 0.154, 0.010, -0.008, 0.001, 0.68),
                (0.540, 0.210, 0.040, -0.032, 0.017, 0.69),
                (0.606, 0.233, 0.053, -0.050, 0.043, 0.68),
                (0.697, 0.244, 0.067, -0.055, 0.067, 0.65),
                (0.793, 0.244, 0.064, -0.058, 0.068, 0.647),
                (0.879, 0.238, 0.056, -0.060, 0.061, 0.637),
                (0.963, 0.229, 0.047, -0.060, 0.046, 0.62),
                (1.029, 0.212, 0.048, -0.056, 0.023, 0.625),
                (1.087, 0.188, 0.045, -0.050, 0.023, 0.65),
                (1.137, 0.169, 0.035, -0.044, 0.016, 0.72),
                (1.206, 0.142, 0.031, -0.040, 0.014, 0.72),
                (1.274, 0.116, 0.026, -0.029, 0.006, 0.72),
                (1.300, 0.087, 0.023, -0.016, 0.003, 0.73),
                (1.308, 0.059, 0.010, -0.005, 0, 0.73),
            ],
            (0.632, 0.997),
            shroud,
            True,
        )
        headrest(tag, 0.225, y, 1.319, 0.114, 0.190)
        # Bow the pocket away from the reclined backing, leaving a visible slot.
        pouch = []
        for t in seq(0, 1, 15):
            row = []
            for v in seq(-1, 1, 24):
                z = 0.61 + t * (0.242 - 0.016 * (1 - v * v))
                row.append(frontBack(z, v * (0.152 + 0.023 * t), -0.051 - 0.040 * t * (1 - v**6)))
            pouch.append(row)
        sweep(tag + ' | map pocket', pouch, shroud, flip=True)
        line(tag + ' | pocket lip', pouch[-1], 0.005, black)
        topstitch(tag + ' | pocket seam', [Vector(p) + Vector((0.001, 0, -0.009)) for p in pouch[-1]])
        for r, finish in [(0.030, steel), (0.024, black), (0.017, shadow)]:
            p = frontBack(1.071, 0, -0.053 - (0.030 - r) * 0.47)
            ball(tag + ' | accessory dock', p, (0.005, r, r), finish, (0, -0.255, 0))
        for panel in list(col.objects)[restStart:]:
            backs.objects.link(panel)
            col.objects.unlink(panel)
        buckle(0.113, s * 0.165, 0.603)

    # Rear row shares a seat pan and a sculpted, narrower centre cushion.
    box('Rear bench | lower valance', (0.918, 0, 0.503), (0.465, 1.352, 0.099), shroud, 0.032)
    box('Rear bench | bridge', (0.951, 0, 0.527), (0.503, 1.304, 0.084), cabin_tan, 0.040)
    for s in (-1, 0, 1):
        middle = s == 0
        y = s * 0.458
        tag = {-1: 'Rear left', 0: 'Rear middle', 1: 'Rear right'}[s]
        scale = 0.914 if middle else 1.0

        def bench(x, v, d):
            return x, y + scale * v, d

        padded(
            tag + ' | cushion',
            bench,
            [
                (0.674, 0.169, 0.560, 0.525, 0.002, 0.70),
                (0.683, 0.209, 0.598, 0.513, 0.009, 0.69),
                (0.716, 0.230, 0.627, 0.502, 0.018, 0.69),
                (0.788, 0.238, 0.635, 0.493, 0.022, 0.685),
                (0.905, 0.239, 0.620, 0.491, 0.030, 0.685),
                (1.039, 0.239, 0.596, 0.482, 0.034, 0.66),
                (1.118, 0.237, 0.594, 0.481, 0.031, 0.68),
                (1.170, 0.215, 0.573, 0.497, 0.011, 0.68),
                (1.185, 0.178, 0.551, 0.522, 0.001, 0.68),
            ],
            () if middle else (0.803, 1.074),
            shroud,
            hasBolsters=not middle,
        )

        def rearBack(z, v, d):
            return 1.163 + 0.324 * (z - 0.590) - d, y + scale * v, z

        padded(
            tag + ' | reclining back',
            rearBack,
            [
                (0.550, 0.191, 0.028, -0.003, 0.005, 0.74),
                (0.596, 0.226, 0.052, -0.024, 0.021, 0.736),
                (0.669, 0.239, 0.068, -0.041, 0.036, 0.73),
                (0.762, 0.239, 0.068, -0.045, 0.037, 0.72),
                (0.905, 0.238, 0.054, -0.045, 0.026, 0.725),
                (1.013, 0.237, 0.052, -0.042, 0.016, 0.73),
                (1.095, 0.230, 0.055, -0.039, 0.013, 0.72),
                (1.125, 0.204, 0.043, -0.026, 0.005, 0.72),
                (1.140, 0.179, 0.024, -0.005, 0, 0.72),
            ],
            () if middle else (0.65, 0.976),
            shroud,
            True,
            not middle,
        )
        headrest(tag, 1.305, y, 1.258 if middle else 1.313, 0.124 if middle else 0.143, 0.128 if middle else 0.175)
        if middle:
            outline = [
                (0.680, -0.127),
                (0.84, -0.130),
                (1.04, -0.128),
                (1.09, -0.100),
                (1.099, 0),
                (1.09, 0.100),
                (1.04, 0.128),
                (0.84, 0.130),
                (0.680, 0.127),
                (0.666, 0),
            ]

            # A stowed armrest has a convex padded face and a separate pull recess.
            def cushion(z, v):
                return rearBack(z, v, 0.079 - 0.012 * ease((z - 0.74) / 0.20) - 0.005 * (v / 0.13) ** 4)

            edge = [cushion(z, v) for z, v in path(outline, True)]
            centre = Vector(cushion(0.866, 0))
            shell = []
            for offset, scale in [(0.033, 0.875), (0.023, 0.99), (0.003, 1), (-0.001, 0.976), (-0.003, 0.90)]:
                shell.append([centre.lerp(Vector(p), scale) + Vector((offset, 0, 0)) for p in edge])
            n = len(edge)
            faces = [tuple(reversed(range(n))), tuple(range(4 * n, 5 * n))]
            for i in range(4 * n):
                j = i + 1 if i % n < n - 1 else i + 1 - n
                faces.append((i, j, j + n, i + n))
            mesh('Rear middle | armrest', [p for ring in shell for p in ring], faces, cabin_tan)
            line('Rear middle | armrest gap', edge, 0.0025, seam, True)
            buckle(1.060, 0.183, 0.603)
            box(
                'Rear middle | release bezel',
                rearBack(1.022, 0, 0.068),
                (0.017, 0.106, 0.041),
                seam,
                0.006,
                (0, 0.312, 0),
            )
            box('Rear middle | release', rearBack(1.015, 0, 0.073), (0.015, 0.096, 0.022), welt, 0.007, (0, 0.312, 0))
        else:
            buckle(1.060, s * 0.217, 0.601)
            for lateral in [-0.138, 0.138]:
                ball('Rear | seat anchor cap', rearBack(0.620, lateral, 0.066), (0.006, 0.012, 0.012), steel)
                ball('Rear | anchor mark', rearBack(0.620, lateral, 0.071), (0.003, 0.008, 0.008), silver)


createSeats()


group('03   |   Lighting • vents • emblems')
b_pos = body(7.22, 0.0, 0.0025)
b_n = (body(7.22, 0.0, 0.01) - skin(7.22, 0.0)).normalized()
b_u = Vector((0, 1, 0)).cross(b_n).normalized()
b_R = Matrix((b_u.cross(b_n), b_u, b_n)).transposed().to_4x4()
# AI modified: the badge has a soft square outline independent of its thin edge bevel.
rim = []
for angle in seq(0, 2 * pi, 64)[:-1]:
    x, y = cos(angle), sin(angle)
    radius = 0.036 / (abs(x) ** 3.6 + abs(y) ** 3.6) ** (1 / 3.6)
    rim.append((radius * x, radius * y))
count = len(rim)
badge_faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
for i in range(count):
    j = (i + 1) % count
    badge_faces.append((i, j, count + j, count + i))
badge_o = bev(
    mesh('Bonnet squircle badge', [(x, y, z) for z in (-0.00225, 0.00225) for x, y in rim], badge_faces, silver, False),
    0.0008,
)
badge_o.matrix_world = Matrix.Translation(b_pos) @ b_R
mi_glyph(b_pos + b_n * 0.0020, b_n, b_u, 0.068)


# AI modified: intersect the centre shutline with the exact lamp spline node,
# compensating the rising wing so there is no free end on the painted panel.
def bonnet_line(t):
    u = abs(t) / lid_corner[0]
    q = mix(6.29, lid_corner[1], u * u)
    return body(q, t, 0.002)


line('Bonnet front shutline', [bonnet_line(t) for t in seq(-lid_corner[0], lid_corner[0], 144)], 0.00165, shadow)

for s in (-1, 1):

    def face(d):
        return lambda t, q: body(q, t * s, d)

    # AI modified: keep the air passage open above the blade and glaze only the projector chamber.
    trace('Headlamp outer bezel', face(0.002), HEAD_POLY_RAW, 0.0034, onyx, True)
    patch('Headlamp inner housing', face(-0.056), HEAD_POLY_RAW, shadow, steps=10, flip=s < 0)

    def lightGuide(t):
        return 4.945 + (t - 0.54) * 2.98 + 0.055 * ease((t - 0.79) / 0.17)

    def guidePoint(t, height, lift):
        taper = min(0.34 + 0.66 * ease((t - 0.529) / 0.036), 1 - 0.31 * ease((t - 0.939) / 0.019))
        return body(lightGuide(t) + height * taper, t * s, lift)

    # A continuous dark shelf under the upper tunnel carries the separate prism.
    sweep(
        'Headlamp aero duct',
        [
            [guidePoint(t, h, d) for h, d in [(-0.19, -0.021), (0.136, -0.006), (0.22, -0.016), (0.52, -0.060)]]
            for t in seq(0.546, 0.953, 46)
        ],
        onyx, flip=s > 0,
    )
    for t in seq(0.762, 0.909, 20):
        sweep(
            'Tunnel • moulded strake',
            [[guidePoint(t + u, h, d) for u in (-0.001, 0.001)] for h, d in [(0.214, -0.013), (0.466, -0.046)]],
            black, flip=s < 0,
        )
    for start, width, depth, finish in [(0.798, 0.036, -0.026, onyx), (0.807, 0.017, -0.021, silver),
                                        (0.824, 0.003, -0.018, led_soft)]:
        sweep(
            'Upper duct • bevelled prism',
            [[body(q + 0.161 * u, s * (start + u * width + drift), depth + glint) for u, glint in
              [(0, -0.003), (0.09, 0), (0.77, 0.002), (0.96, 0), (1, -0.004)]]
             for q, drift in [(5.988, 0), (6.048, 0.001), (6.488, 0.009), (6.573, 0.011)]],
            finish, flip=s < 0,
        )
    # AI modified: the light guide has a narrow emitting edge and a ribbed diffuser below it.
    guideSection = [
        (-0.243, -0.024), (-0.228, -0.006), (-0.20, 0.000), (-0.172, 0.001),
        (-0.138, 0.001), (-0.016, 0.0016), (0.003, 0.002), (0.063, 0.002),
        (0.089, 0.001), (0.112, -0.001), (0.134, -0.004), (0.147, -0.017),
    ]
    sweep(
        'Main blade DRL',
        [[guidePoint(t, h, d) for h, d in guideSection] for t in seq(0.537, 0.958, 88)],
        onyx, flip=s > 0, mats=[onyx, steel, silver, led],
        face_mat_fn=lambda j, k: (0, 0, 1, 0, 1, 2, 3, 2, 0, 0, 1)[k] if 2 <= j <= 86 else 0,
    )
    flutes, facets = [], []
    for t in seq(0.557, 0.934, 173):
        start = len(flutes)
        for h in (-0.133, -0.023):
            flutes.extend(guidePoint(t + u, h, d) for u, d in [(0, 0.0018), (0.00051, 0.0022), (0.00103, 0.0018)])
        for k in (start, start + 1):
            quad = (k, k + 3, k + 4, k + 1)
            facets.append(quad if s > 0 else quad[::-1])
    mesh('DRL diffuser • microprisms', flutes, facets, lens, False)

    # Mount the optical axes towards the road, independently of the swept cover and bonnet curvature.
    for t, q, radius, height, depth, cant in [
        (0.659, 4.781, 0.012, 0.0072, 0.017, 0.19),
        (0.745, 4.748, 0.031, 0.017, 0.030, 0.18),
        (0.869, 5.115, 0.029, 0.0185, 0.036, 0.33),
    ]:
        centre = skin(q, t * s)

        def opticPoint(u, v, projection):
            return centre + Vector((depth + u * radius * cant - projection, s * u * radius, v * height))

        rings = []
        for scale, projection in [(1.27, -0.029), (1.27, -0.003), (1.15, 0.002), (1.06, 0.003),
                                  (1, 0.002), (0.92, -0.005), (0.81, -0.008), (0.69, -0.003),
                                  (0.54, 0.003), (0.31, 0.006), (0.008, 0.007)]:
            ring = []
            for angle in seq(0, 2 * pi, 40)[:-1]:
                u, v = cos(angle), sin(angle)
                r = scale / (u**6 + v**6)**(1 / 6)
                ring.append(opticPoint(u * r, v * r, projection))
            rings.append(ring)
        sweep(
            'Matrix projector • reflector, bezel and convex optic', rings, onyx, flip=s < 0, wrap=True,
            mats=[onyx, steel, silver, lens],
            face_mat_fn=lambda j, k: (0, 1, 1, 2, 1, 0, 2, 1, 3, 3)[j],
        )
        for u in (-0.30, 0, 0.30):
            sweep(
                'Projector • collimator cell',
                [[opticPoint(u + a, v, d) for a, d in [(-0.132, 0.0068), (-0.094, 0.008), (0.11, 0.008), (0.132, 0.0068)]]
                 for v in (-0.30, 0.18, 0.32)],
                silver, flip=s < 0, mats=[silver, led_soft, steel],
                face_mat_fn=lambda j, k: 1 if u == 0 and k == 1 and j == 0 else 2 if k == 2 else 0,
            )

    lowerRim = [
        (0.544, 4.792), (0.602, 4.766), (0.657, 4.681), (0.727, 4.48), (0.806, 4.457),
        (0.874, 4.593), (0.909, 4.811), (0.929, 5.286), (0.941, 5.759),
    ]
    outerRim = [
        (0.539, 4.773), (0.598, 4.495), (0.656, 4.366), (0.719, 4.296), (0.805, 4.308),
        (0.88, 4.469), (0.916, 4.661), (0.946, 5.096), (0.955, 5.846),
    ]
    bezelRows, lensRows = [], []
    for (t, q), (u, h) in zip(path(lowerRim), path(outerRim)):
        bezelRows.append([body(mix(q, h, w), s * mix(t, u, w), d) for w, d in
                          [(0, -0.024), (0, -0.005), (0.09, -0.0019), (0.77, -0.001), (1, -0.004)]])
        lensRows.append([body(mix(h, lightGuide(u) - 0.16, w), s * u, 0.0009 + 0.003 * sin(pi * w))
                         for w in seq(0, 1, 13)])
    sweep('Projector chamber • lower return', bezelRows, onyx, flip=s < 0)
    trace('Projector chamber • bright lip', face(-0.002), lowerRim, 0.00095, steel)
    sweep('Headlamp clear glass cover', lensRows, headlamp_glass, flip=s > 0)
    for t in (0.807, 0.817):
        sweep('Optical divider', [[body(q, (u + t) * s, depth) for depth in (-0.031, -0.013, -0.010)]
                                  for u, q in [(-0.006, 4.753), (0.009, 5.33), (0.012, 5.44)]], steel, flip=s > 0)

    # Outer clamshell fender seam continuing cleanly from headlamp upper outer edge into wing
    trace('Lamp shoulder joint', face(0.001), [(0.962, 6.173), (0.978, 6.279), (1.0, 6.441)], 0.00165, shadow)
    corner = skin(6.441, 1)
    trace(
        'Wing joint',
        lambda xw, zw: side(s, xw, zw, 0.001),
        [(corner.x, corner.z), (-2.013, 0.755), (-1.903, 0.785), (-1.752, 0.808)],
        0.00165,
        shadow,
    )

    trace('Air curtain bezel', face(0.001), CURTAIN_POLY_RAW, 0.0035, onyx, True)
    patch('Air curtain dark duct', face(-0.045), CURTAIN_POLY_RAW, shadow, steps=7, flip=s < 0)
    # A gloss inlet lip transitions to the matte recessed air guide on the wheel side.
    curtainSections = [
        (1.625, 0.905, 0.909, 0.916), (1.96, 0.889, 0.906, 0.928),
        (2.56, 0.875, 0.9, 0.94), (3.29, 0.86, 0.896, 0.954), (3.46, 0.877, 0.913, 0.955),
    ]
    sweep(
        'Sculpted air curtain return',
        [[body(q, s * t, d) for t, d in [
            (left, -0.029), (left, -0.004), (left + 0.002, -0.002), (centre, -0.009),
            (centre + 0.0012, -0.010), (right - 0.005, -0.036), (right, -0.044),
        ]] for q, left, centre, right in path(curtainSections, n=8)],
        onyx, flip=s < 0, mats=[onyx, black], face_mat_fn=lambda j, k: int(k > 3),
    )

    # AI modified: fit the sensor rings to the curved bumper rather than using protruding spheres.
    def sensor(t, q, offset, finish):
        centre = body(q, s * t)
        normal = (body(q, s * t, 1) - centre).normalized()
        right = Vector((0, 0, 1)).cross(normal).normalized()
        up = normal.cross(right)
        sweep(
            'Front parking sensor • inset ring',
            [[centre + normal * (offset + height) + radius * (right * cos(a) + up * sin(a))
              for a in seq(0, 2 * pi, 36)[:-1]] for radius, height in [
                  (0.011, -0.002), (0.011, 0.0005), (0.010, 0.0012),
                  (0.0091, 0.0012), (0.0086, 0.0006), (0.0001, 0.0006),
              ]],
            shadow, wrap=True, flip=True, mats=[shadow, steel, finish], face_mat_fn=lambda j, k: (0, 1, 0, 0, 2)[j],
        )

    sensor(0.726, 3.35, 0.00025, jade)
    sensor(0.318, 2.31, -0.009, black)
    trace('Bonnet vent rim', face(0.0018), HOOD_VENT_RAW, 0.0035, onyx, True)
    patch('Bonnet vent floor', face(-0.022), HOOD_VENT_RAW, shadow, steps=8, flip=s < 0)
    trace('Bonnet vent fin', face(-0.010), [(0.652, 11.62), (0.695, 12.04), (0.732, 12.576)], 0.0045, steel)

    # AI modified: loft a continuous painted return around each RWD shutter opening.
    intakeOuter = [
        (0.365, 2.30), (0.370, 2.51), (0.405, 2.571), (0.505, 2.568), (0.56, 2.416),
        (0.641, 1.744), (0.728, 0.977), (0.746, 0.821), (0.723, 0.754), (0.617, 0.697),
        (0.458, 0.654), (0.390, 0.65), (0.368, 0.75), (0.364, 1.18), (0.364, 1.788),
    ]
    intakeInner = [
        (0.41, 2.28), (0.426, 2.433), (0.451, 2.467), (0.507, 2.455), (0.549, 2.293),
        (0.610, 1.785), (0.661, 1.327), (0.671, 1.192), (0.655, 1.139), (0.589, 1.115),
        (0.464, 1.106), (0.429, 1.141), (0.411, 1.256), (0.397, 1.473), (0.396, 1.941),
    ]
    intakeRows = []
    for (t, q), (u, h) in zip(path(intakeOuter, True, 6), path(intakeInner, True, 6)):
        intakeRows.append([body(mix(q, h, w), s * mix(t, u, w), d) for w, d in [
            (-0.072, -0.036), (-0.065, -0.007), (-0.028, -0.004), (0, -0.003),
            (0.15, -0.002), (0.31, -0.003), (0.81, -0.009), (0.96, -0.016), (1, -0.024), (1, -0.051),
        ]])
    sweep(
        'Lower intake • painted lip and reveal', intakeRows + [intakeRows[0]], onyx, flip=s < 0,
        mats=[onyx, jade, black], face_mat_fn=lambda j, k: 0 if k < 3 else 1 if k < 8 else 2,
    )
    trace('Shutter aperture reveal', face(-0.0025), intakeOuter, 0.0019, onyx, True, n=6)
    patch('Active shutter backing', face(-0.036), intakeInner, black, steps=7, flip=s < 0)

    # The centre shutter bridges the painted surround. Its ridges return into the recess at both ends.
    for q, inner, outer in [(1.487, 0.362, 0.655), (1.955, 0.362, 0.604)]:
        sweep(
            'Active grille • shutter edge',
            [[body(q + 0.043 * u * u + h, s * mix(inner, outer, u), d - 0.012 * u)
              for h, d in [(-0.071, -0.041), (-0.047, -0.006), (-0.017, 0.0004),
                           (0.006, 0.0013), (0.018, -0.0005), (0.055, -0.042)]]
             for u in seq(0, 1, 28)],
            black, flip=s > 0, mats=[black, onyx], face_mat_fn=lambda j, k: int(1 <= k < 4),
        )
    sweep(
        'Active grille • centre vane',
        [[body(mix(1.48, 1.957, h) + 0.043 * u * u, s * mix(0.362, mix(0.656, 0.603, h), u), d - 0.015 * u)
          for h, d in [(0, -0.001), (0.09, 0.0001), (0.91, -0.0003), (1, -0.001)]]
         for u in seq(0, 1, 28)],
        black, flip=s > 0,
    )
    sweep(
        'Centre duct • dividing wall',
        [[body(q, s * t, d) for t, d in [(0.349, -0.07), (0.353, -0.008), (0.358, -0.005),
                                          (0.362, -0.005), (0.366, -0.011), (0.366, -0.055)]]
         for q in seq(0.638, 2.65, 24)],
        black, flip=s < 0,
    )
    innerLeg = [
        (0, 2.614), (0.32, 2.615), (0.455, 2.623), (0.51, 2.604), (0.549, 2.528),
        (0.59, 2.285), (0.675, 1.59), (0.747, 0.99), (0.761, 0.715),
    ]
    sweep(
        'Grille • piano black perimeter',
        [[body(mix(q, h, w), s * mix(t, u, w), d) for w, d in [
            (0, -0.011), (0.015, 0.0006), (0.082, 0.002), (0.74, -0.002), (0.92, -0.005),
            (1, -0.010), (1, -0.022), (1.045, -0.052),
        ]] for (t, q), (u, h) in zip(path(grilleEdge), path(innerLeg))],
        onyx, flip=s < 0,
    )

trace('Lower grille surround', lambda t, q: body(q, t, 0.001), GRILLE_POLY_RAW, 0.002, onyx, True)
patch('Central intake backing', lambda t, q: body(q, t, -0.072), GRILLE_POLY_RAW, shadow, steps=12)
sweep(
    'Front plate and sensor carrier',
    [[body(q, t, d) for q, d in [
        (1.879, -0.059), (1.92, -0.018), (1.94, -0.011), (2.583, -0.011), (2.622, -0.016), (2.686, -0.041),
    ]] for t in seq(-0.36, 0.36, 52)],
    black, flip=True,
)
sweep(
    'Cooling louvre',
    [[body(q, t, d) for q, d in [
        (1.246, -0.066), (1.278, -0.033), (1.325, -0.022), (1.355, -0.02), (1.373, -0.022), (1.406, -0.065),
    ]] for t in seq(-0.354, 0.354, 48)],
    black, flip=True,
)
for t in seq(-0.24, 0.24, 4):
    sweep('Cooling louvre support', [[body(q, t + w, d) for w, d in [
        (-0.003, -0.074), (-0.002, -0.038), (0.002, -0.038), (0.003, -0.074),
    ]] for q in seq(0.63, 1.96, 12)], black)

# Drop the central lip below the raised, body-coloured duct floors.
sweep(
    'Front splitter',
    [
        [
            body(q + 0.44 * ease((abs(t) - 0.76) / 0.14) * weight, t, d)
            for q, d, weight in [
                (0.55, 0, 1),
                (0.46, 0.011, 0.6),
                (0.35, 0.017, 0.34),
                (0.16, 0.012, 0.1),
                (0.04, 0, 0),
            ]
        ]
        for t in seq(-1, 1, 196)
    ],
    onyx,
)


# AI modified: both contours of each return are independent so the halo wraps the quarter
# panel with a nearly level lower edge and ends in a swept point at the top.
haloSections = [
    # Outer and inner edges, each given as (transverse fraction, body station).
    (0.000, 27.30, 0.000, 26.43),
    (0.258, 27.28, 0.258, 26.41),
    (0.516, 27.22, 0.516, 26.36),
    (0.690, 27.14, 0.690, 26.29),
    (0.768, 27.06, 0.768, 26.20),
    (0.845, 26.91, 0.810, 26.12),
    (0.907, 26.68, 0.848, 26.02),
    (0.943, 26.27, 0.861, 25.93),
    (0.957, 25.68, 0.865, 25.75),
    (0.954, 25.04, 0.860, 25.57),
    (0.929, 24.65, 0.845, 25.44),
    (0.875, 24.54, 0.817, 25.36),
    (0.768, 24.54, 0.768, 25.36),
    (0.661, 24.55, 0.666, 25.34),
    (0.565, 24.54, 0.592, 25.31),
    (0.504, 24.51, 0.555, 25.24),
    (0.476, 24.51, 0.527, 25.02),
    (0.471, 24.58, 0.479, 24.71),
    (0.471, 24.61, 0.472, 24.63),
]


def rearLamp(sideSign):
    sections = path(haloSections, n=8)

    def lampPoint(pair, fraction, depth):
        a, q, b, r = pair
        return body(mix(q, r, fraction), sideSign * mix(a, b, fraction), depth)

    def lightBar(name, contour, finish, end=None):
        bands = [[lampPoint(pair, u, d) for u, d in contour] for pair in sections[:end]]
        sweep(name, bands, finish, flip=sideSign < 0)

    lightBar('Halo | moulded black surround', [
        (0, -.026), (0, .0005), (.020, .004), (.058, .006), (.103, .004),
        (.142, .002), (.786, .001), (.935, .001), (.980, .004), (1, .002), (1, -.027),
    ], onyx)
    lightBar('Halo | inner reflector', [(.091, .005), (.19, .004), (.683, .002), (.77, .002)], steel)
    lightBar('Halo | light pipe', [(.210, .005), (.235, .007), (.368, .007), (.398, .005)], ruby, -7)
    lightBar('Halo | bright bevel', [(.149, .005), (.167, .006), (.18, .005)], silver, -5)
    lightBar('Halo | optic divider', [(.40, .004), (.431, .006), (.484, .005), (.56, .003)], lens, -3)
    lightBar('Halo | lower collector', [(.788, .003), (.80, .005), (.826, .005), (.836, .003)], steel, -8)
    lightBar('Halo | smoked cover', [
        (.056, .006), (.078, .010), (.13, .012), (.35, .014), (.68, .013), (.915, .009), (.96, .003),
    ], taillamp_glass)
    # The central reflector contains closely spaced angled prisms, behind the cover.
    prisms, faces = [], []
    for u in seq(.004, .858, 164):
        # Use equal transverse pitch along the straight span despite unequal spline intervals.
        strip = profile([(.0, 27.30, 26.43), (.258, 27.28, 26.41), (.516, 27.22, 26.36),
                         (.690, 27.14, 26.29), (.768, 27.06, 26.20), (.820, 26.96, 26.10), (.858, 26.86, 26.0)], u)
        start = len(prisms)
        for du, depth in ((-.0018, .004), (0, .007), (.0018, .004)):
            for width in (.595, .765):
                prisms.append(body(mix(*strip, width), sideSign * (u + du + .011 * (width - .68)), depth))
        for a in (start, start + 2):
            face = (a, a + 2, a + 3, a + 1)
            faces.append(face if sideSign > 0 else face[::-1])
    mesh('Halo | prismatic reflector', prisms, faces, lens, smooth=False)
    for station in (4, 12):
        line('Halo | split at tailgate', [lampPoint(haloSections[station], u, d)
            for u, d in [(0, .004), (.08, .010), (.35, .014), (.68, .013), (.91, .009), (1, .004)]],
            .0027, shadow)


# AI modified: use the opening and body flange as the two edges of the rear scuff plate.
# This lets the panel fold under the bumper and leaves room for the separate side reflectors.
valanceSections = [
    (.347, .278, .400, .278),
    (.344, .392, .405, .355),
    (.344, .495, .417, .375),
    (.357, .540, .445, .383),
    (.395, .556, .497, .385),
    (.532, .562, .562, .387),
    (.668, .560, .678, .390),
    (.758, .539, .770, .390),
    (.832, .482, .817, .383),
    (.867, .427, .835, .361),
    (.882, .293, .845, .293),
]


def rearValance(sideSign):
    def bumper(y, z, d):
        x = 2.502 - .188 * (y * y - .16) - .049 * ease((y - .695) / .228) - .23 * (.55 - z)
        return Vector((x + d, sideSign * y, z))

    def crossSection(name, contour, finish):
        bands = []
        for a, h, b, k in path(valanceSections, n=8):
            bands.append([bumper(mix(a, b, u), mix(h, k, u), d) for u, d in contour])
        sweep(name, bands, finish, flip=sideSign > 0)

    crossSection('Rear valance | satin perimeter', [
        (0, -.195), (0, -.012), (.018, -.003), (.042, .001), (.102, .002),
        (.215, .001), (.249, -.002), (.26, -.007), (.295, -.007),
    ], onyx)
    crossSection('Rear valance | painted return', [
        (.272, -.006), (.29, -.003), (.341, -.002), (.492, -.004), (.695, -.011),
        (.867, -.019), (.931, -.027), (.978, -.036), (1, -.044),
    ], jade)
    crossSection('Rear valance | reflector housing', [(1, -.044), (1, -.105)], black)
    for y, z in [(.38, .525), (.702, .533)]:
        p = bumper(y, z, .002)
        turn = (0, -.215, sideSign * .376 * y)
        ball('Park assist | sensor ring', p, (.004, .0125, .0125), steel, turn)
        ball('Park assist | ultrasonic sensor', p + Vector((.003, 0, 0)), (.003, .009, .009), black, turn)

    # Carry the black shelf out to the front edge under the recessed reflector.
    sweep('Rear valance | foot', [
        [bumper(y, z + .012 * (y / .88) ** 3, d) for z, d in [
            (.276, -.235), (.253, -.065), (.256, -.019), (.267, -.006),
            (.283, .001), (.296, 0), (.298, -.004), (.298, -.078), (.345, -.077),
        ]] for y in seq(0, .883, 68)], black, flip=sideSign < 0)
    sweep('Rear valance | insert', [
        [bumper(y, z, -.048) for z in [.291, .396]]
        for y in seq(.392, .856, 36)], black, flip=sideSign < 0)
    for name, r, d, finish in [('frame', .026, -.043, black), ('lens', .010, -.038, wine),
                                ('reflective insert', .0075, -.034, reflector)]:
        sweep('Reflector | ' + name, [
            [bumper(y, .339 + .008 * (y - .436) + r * v * c, depth + d) for v, depth in
                [(-1, -.014), (-1, -.003), (-.86, 0), (.78, 0), (1, -.004), (1, -.014)]]
            for y, c in [(.429, .2), (.433, .78), (.438, 1)] +
                [(y, 1) for y in seq(.45, .788, 28)] + [(.798, 1), (.803, .78), (.807, .21)]
        ], finish, flip=sideSign < 0)


for s in (-1, 1):
    rearLamp(s)
    rearValance(s)
    trace('Tailgate gap', lambda t, q: body(q, s * t, .0016 - recess_depth(q, t)),
          [(.675, 20.6), (.692, 22.2), (.753, 23.8), (.768, 24.55), (.768, 25.36), (.768, 26.2),
           (.768, 27.06), (.759, 28.32), (.751, 29.25), (.744, 30.42)], .0018, shadow)
    # Carry the rear quarter joint across the corner and into the wheel arch flare.
    quarter = [body(24.22 + 1.91 * u - .486 * u * u, s * (1 - .044 * u * u), .0007)
               for u in seq(1, 0, 20)]
    joint = [(x_tail, quarter[-1].z), (2.06, .794), (1.95, .730), (1.88, .696)]
    line('Rear quarter joint', quarter + [side(s, x, z, .0007) for x, z in path(joint, n=6)[1:]], .0014, shadow)
    trace('Rear vent rim', lambda t, q: body(q, s * t, .0018), REAR_VENT_RAW, .0028, onyx, True)
    patch('Rear vent cavity', lambda t, q: body(q, s * t, -.022), REAR_VENT_RAW, shadow, steps=6, flip=s > 0)

line('Tailgate | upper joint', [body(24.59 - .01 * t * t, t, .001) for t in seq(-.471, .471, 60)], .0018, shadow)
sweep('Rear ducktail lip', [
    [body(q, t, d * (1 - .48 * (t / .755) ** 4)) for q, d in [
        (23.15, -.001), (23.45, .006), (23.78, .019), (23.95, .023),
        (24.06, .021), (24.12, .016), (24.14, -.003),
    ]] for t in seq(-.755, .755, 124)], onyx, flip=True)
sweep(
    'Diffuser surround',
    [
        [body(q, t, 0.00368 - recess_depth(q, t)) for q in seq(30.42 + 1.87 * ease((abs(t) - 0.776) / 0.186), 34.0, 48)]
        for t in seq(-1, 1, 180)
    ],
    onyx,
    flip=True,
)
for s in (-1, 1):
    for x, y in [(2.335, .376), (2.281, .617)]:
        box('Diffuser fin', (x, s * y, .256), (.188, .030, .043), black, .006, (0, -.08, 0))

# Lower crease and central release are separate from the gloss-black plate carrier.
sweep('Rear bumper | recessed sill', [
    [(x - .10 * y * y, y, z) for x, z in [
        (2.340, .314), (2.424, .324), (2.446, .345), (2.453, .374), (2.451, .381), (2.415, .423),
    ]] for y in seq(-.35, .35, 32)], onyx)
box('Rear bumper | lower release', (2.451, 0, .364), (.010, .175, .024), black, .005, (0, -.23, 0))
box('Rear bumper | release face', (2.457, 0, .365), (.006, .143, .012), steel, .003, (0, -.23, 0))

ball('Front parking optic bezel', body(3.365, 0, 0.002), (0.005, 0.012, 0.012), black)
ball('Front parking optic', body(3.365, 0, 0.007), (0.003, 0.008, 0.008), lens)
p_front = body(2.50, 0.0, 0.005)
box('Front plate frame', (p_front.x - 0.002, 0, p_front.z), (0.016, 0.46, 0.132), onyx, 0.006)
box('Front plate face', (p_front.x - 0.009, 0, p_front.z), (0.005, 0.44, 0.118), onyx, 0.002)
lettering(
    'Front plate text', 'XIAOMI  YU7', (p_front.x - 0.014, 0, p_front.z), (-1, 0, 0), (0, 0, 1), 0.042, silver, 1.15
)

p_rear = body(31.93, 0.0, 0.007)
rn = Vector((cos(0.18), 0, -sin(0.18))).normalized()
ru = Vector((sin(0.18), 0, cos(0.18))).normalized()
box('Rear plate frame', tuple(p_rear + rn * 0.008), (0.018, 0.47, 0.138), onyx, 0.006, (0, 0.18, 0))
box('Rear plate face', tuple(p_rear + rn * 0.016), (0.005, 0.45, 0.124), onyx, 0.002, (0, 0.18, 0))
lettering('Rear plate text', 'XIAOMI  YU7', tuple(p_rear + rn * 0.0230), tuple(rn), tuple(ru), 0.044, satin, 1.15)

ball('Rear view camera housing', body(31.12, 0, 0.006), (0.009, 0.026, 0.015), black)
ball('Rear view optic', body(31.12, 0, 0.015), (0.002, 0.010, 0.010), lens)
p_tail_txt = body(25.75, 0.0, -0.020)
lettering(
    'Tail signature', 'x ı a o m ı', (p_tail_txt.x + 0.0002, 0, p_tail_txt.z), (1, 0, 0), (0, 0, 1), 0.062, silver, 0.985
)
p_yu7_txt = body(29.91, 0.648, 0.004)
lettering(
    'Model badge', 'YU7', (p_yu7_txt.x, p_yu7_txt.y, p_yu7_txt.z), (1, 0.244, 0), (0, 0, 1), 0.039, silver, 1.05
)


# AI modified: use bevelled, raised strokes fitted to the hatch.
for contour in [
    [(-50, 12), (-42, 12), (-46, -14), (-54, -14)],
    [(-35, 15), (-27, 15), (-27, -10), (-28, -13), (-31, -16), (-39, -16), (-40, -9), (-35, -9)],
    [(-21, 12), (-13, 12), (-8, -14), (-16, -14)],
    [(-1, 14), (7, 14), (10, 6), (2, 6)],
    [(27, 14), (35, 14), (32, 6), (24, 6)],
    [(-2, 4), (13, 4), (13, 15), (21, 15), (21, 4), (36, 4), (36, -3), (31, -3),
     (38, -16), (29, -16), (23, -3), (21, -3), (21, -16), (13, -16), (13, -3),
     (11, -3), (5, -16), (-4, -16), (3, -3), (-2, -3)],
]:
    width = len(contour)
    verts = [body(29.91 - z / 92, -.613 + y / 920, d) for d in [-.001, .0035] for y, z in contour]
    sides = [(i, i + width, (i + 1) % width + width, (i + 1) % width) for i in range(width)]
    sides.extend([tuple(range(width)), tuple(reversed(range(width, 2 * width)))])
    bev(mesh('Xiaomi | tail script', verts, sides, silver, False), .00045)

# =============================================================================
# 04 | 21" PHANTOM BLADE WHEELS — Track 1694 / 1700 mm | Tyre 245/45 & 275/40 R21
# =============================================================================
R_TYRE = 0.377
sidewall = mat('Tyre | Satin sidewall', (.014, .015, .017), rough=.51)
rubberPrint = mat('Tyre | Raised lettering', (.038, .041, .047), rough=.58)
wheelFace = mat('07  |  Brushed wheel face', (.71, .73, .76), .77, .27, .35, .075)

def createWheel(xc, s):
    isFront = xc < 0
    yCenter = .847 if isFront else .850
    width = .245 if isFront else .275
    rim = yCenter + width / 2 - .008
    group('04   |   ' + ('Front' if isFront else 'Rear') + (' left' if s < 0 else ' right'))

    def wheel(a, r, h):
        return (xc + r * cos(a), s * (rim + h), R_TYRE + r * sin(a))

    def spin(name, section, finish, count=112):
        angles = seq(0, 2 * pi, count)[:-1]
        return sweep(name, [[wheel(a, r, h) for a in angles] for r, h in section], finish, s > 0, True)

    # AI modified: the shoulder grooves open into the outer rain channels, leaving
    # a continuous crown and a wider contact band on the 275 mm rear tyres.
    inner = .008 - width
    spin('Outer sidewall • rim protector', [
        (.271, -.005), (.279, .002), (.284, .006), (.29, .007), (.297, .005),
        (.306, .006), (.32, .008), (.349, .006), (.355, .004), (.36, .001)
    ], sidewall, 144)
    for r, h in [(.289, .007), (.3, .0054), (.331, .0074), (.353, .005)]:
        spin('Sidewall moulding', [(r-.0008, h-.0003), (r, h+.00065), (r+.0008, h-.0003)], tire)
    band = width - .088
    crown = [(.376, -.036)]
    for f in (.18, .40, .61, .82):
        h = -.036 - f * band
        crown.extend([(.377, h+.006), (.376, h+.0048), (.37, h+.0033),
                      (.37, h-.0033), (.376, h-.0048), (.377, h-.006)])
    crown.append((.376, inner+.044))
    spin('Four longitudinal rain grooves', crown, tire, 144)
    spin('Inner sidewall', [(.36, inner+.007), (.349, inner+.002), (.32, inner),
                           (.295, inner+.003), (.27, inner+.014)], tire)
    for isOuter in (True, False):
        rows = []
        for r, h, skew, depth in [
            (.36, .001, .0, .0), (.364, -.002, .003, .0019), (.371, -.011, .008, .0035),
            (.375, -.023, .016, .0037), (.376, -.034, .027, .0028), (.376, -.036, .031, .0)
        ]:
            rows.append([wheel((n + phase) * pi / 36 + skew, r - depth * cut,
                               h if isOuter else inner+.008-h)
                         for n in range(72) for phase, cut in [(0,1), (.047,0), (.87,0), (.925,1)]])
        sweep('Tread • transverse drainage', rows, tire, isOuter == (s > 0), True)

    # AI modified: bend the bundled typeface around the sidewall. No external
    # font or decal textures are needed when the mesh is exported to the web.
    def imprint(caption, angle, size, spacing):
        font = bpy.data.curves.new('Sidewall type', 'FONT')
        font.body = caption
        font.size = size
        font.align_x = font.align_y = 'CENTER'
        font.space_character = spacing
        font.shear = .18
        font.offset = .00025
        font.resolution_u = 3
        font.extrude = .0007
        label = link(bpy.data.objects.new('Tyre • ' + caption, font))
        bpy.context.view_layer.update()
        letters = bpy.data.meshes.new_from_object(label.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(label, do_unlink=True)
        bpy.data.curves.remove(font)
        for v in letters.vertices:
            x, y, z = v.co
            v.co = wheel(angle + s * x / .342, .342 + y, .007 - .069 * y + z)
        letters.materials.append(rubberPrint)
        letters.update()
        link(bpy.data.objects.new('Tyre • ' + caption, letters))

    for angle in (pi/2, -pi/2):
        imprint('MICHELIN', angle - s*.22, .025, 1.19)
        imprint('PRIMACY 5 ENERGY', angle + s*.34, .013, 1.12)
        imprint('245/45 R21' if isFront else '275/40 R21', angle - s*.74, .013, 1.07)
        ribs = []
        faces = []
        for j in range(19):
            a = angle + 1.26 + j*.018
            i = len(ribs)
            ribs.extend([wheel(a, .333, .0077), wheel(a+.009, .333, .0077),
                         wheel(a+.022, .352, .0056), wheel(a+.013, .352, .0056)])
            faces.append((i, i+3, i+2, i+1) if s < 0 else (i, i+1, i+2, i+3))
        mesh('Moulded shoulder ribs', ribs, faces, tire, False)

    spin('Gloss black barrel', [
        (.245, inner+.022), (.25, -.05), (.259, -.009), (.263, .003),
        (.268, .008), (.275, .008), (.278, .004), (.278, inner+.022), (.245, inner+.022)
    ], onyx)
    # AI modified: keep a clean swept band between the perforations and hub.
    disc = .183 if isFront else .173
    spin('Brake disc', [(.073, -.069), (.101, -.069), (.104, -.066),
                        (disc-.003, -.066), (disc, -.069), (disc, -.1), (.073, -.1)], rotor)
    spin('Rotor bell', [(.001, -.048), (.083, -.048), (.091, -.051), (.098, -.066), (.104, -.068)], black, 72)
    for radius in (.111, .114, disc-.011, disc-.006):
        spin('Brake track', [(radius, -.0657), (radius+.0007, -.0657)], black, 80)
    holes, faces = [], []
    for a in seq(0, 2*pi, 16)[:-1]:
        for j, r in enumerate([.12, .14, disc-.027, disc-.014]):
            i = len(holes)
            holes.extend([wheel(a + j*.049 + s*.00225/r*cos(k), r+.00225*sin(k), -.0655)
                          for k in seq(0, 2*pi, 8)[:-1]])
            faces.append(tuple(range(i, i+8)))
    mesh('Ventilated disc • perforations', holes, faces, shadow, False)

    # The smaller rear casting sits ahead of the axle.
    side = 1 if isFront else -1
    def brake(x, y, z):
        return (xc + side*x, s*(rim+y), R_TYRE+z)

    height = .129 if isFront else .093
    rows = []
    for t in seq(-1, 1, 24):
        shoulder = sqrt(max(0, 1 - t*t))
        innerEdge = disc-.065 - .041*t*t
        outerEdge = disc+.031 - .038*t*t
        face = -.041 + .013*shoulder + .003*cos(2*pi*t)
        rows.append([brake(x, h, height*t) for x, h in [
            (innerEdge, -.055), (innerEdge+.006, face-.004), (innerEdge+.017, face),
            (outerEdge-.018, face), (outerEdge-.005, face-.005), (outerEdge, face-.015),
            (outerEdge, -.108), (outerEdge-.012, -.117), (innerEdge, -.117)
        ]])
    sweep('Brake caliper • forged bridge', rows, gold, side*s < 0, True)
    for row in (rows[0], rows[-1]):
        reverse = (row is rows[0]) == (s*side < 0)
        face = tuple(range(len(row)))
        mesh('Brake caliper • end', row, [face[::-1] if reverse else face], gold, False)
    for sign in (-1, 1):
        box('Caliper • piston shoulder', brake(disc-.029,-.046,sign*height*.68), (.065,.035,.049),
            gold, .011, (0, .25*side*sign, 0))
        box('Caliper bridge', brake(disc-.012,-.075,sign*height*.71), (.063,.085,.033),
            gold, .008, (0, .32*side*sign, 0))
        box('Brake pad clip', brake(disc+.019,-.049,sign*height*.49), (.014,.027,.022),
            rotor, .003, (0, .3*side*sign, 0))
        box('Brake clip • latch', brake(disc+.011,-.033,sign*height*.48), (.013,.015,.014),
            rotor, .004, (0, .3*side*sign, 0))
        box('Brake caliper • casting joint', brake(disc-.003,-.043,sign*height*.82), (.061,.012,.003),
            black, .0009, (0, .3*side*sign, 0))
    if isFront:
        lettering('Caliper • brembo', 'brembo', brake(.171,-.023,.016), (0,s,0), (-s,0,0), .023, black)

    # AI modified: the five machined faces are offset tangentially. Each ends
    # in a tapered point beside a lug and leaves a gap in the polished rim.
    def blade(a, points, level, thickness, finish, bevel):
        vertices = []
        for h in (level-thickness, level):
            for r, w in points:
                dish = .018 * (1 - limit((r - .032) / .211))**2
                vertices.append((xc + r*cos(a) + s*w*sin(a), s*(rim+h-dish),
                                 R_TYRE + r*sin(a) - s*w*cos(a)))
        n = len(points)
        faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
        faces.extend([(j, (j+1)%n, (j+1)%n+n, j+n) for j in range(n)])
        bev(mesh('Phantom blade • bevelled spoke', vertices, faces, finish, False), bevel)

    def stud(name, a, distance, profile, finish, steps):
        rings = [[tuple(Vector(wheel(a, distance, h)) + Vector((r*cos(k), 0, r*sin(k))))
                  for k in seq(0, 2*pi, steps)[:-1]] for r,h in profile]
        return sweep(name, rings, finish, s > 0, True)

    spin('Centre hub', [(.001, -.003), (.042, -.003), (.067, -.008), (.078, -.023), (.071, -.063)], onyx, 80)
    for j in range(5):
        a = (pi if s > 0 else 0) - s * (j * .4*pi + .717)
        blade(a, [(.033,.006), (.236,-.012), (.269,.003), (.277,.035),
                  (.265,.081), (.026,.079), (.019,.069)], .006, .032, onyx, .004)
        blade(a, [(.085,.026), (.095,.009), (.238,-.004), (.257,.006), (.263,.028)],
              .008, .008, steel, .002)
        blade(a, [(.031,.065), (.054,.039), (.065,.035), (.273,.032), (.266,.074),
                  (.032,.074), (.028,.071)], .010, .005, wheelFace, .0014)
        sweep('Diamond turned rim', [
            [wheel(a - s*u, r, h) for u in seq(.298, 1.348, 25)]
            for r, h in [(.265,.006), (.267,.009), (.268,.0094), (.273,.0094), (.274,.009), (.276,.006)]
        ], wheelFace, wrap=False)
        lug = a - s*.225
        stud('Bolt recess', lug, .057, [(.0001,-.003), (.012,-.003), (.016,.0004), (.019,-.002), (.020,-.012)], onyx, 24)
        stud('Wheel bolt • hex', lug, .057, [(.0001,.0002), (.008,.0002), (.011,-.002), (.011,-.006)], steel, 6)
    spin('Centre cap bezel', [(.001,.002), (.028,.002), (.03,.001), (.032,-.006)], steel, 64)
    spin('Centre cap • gloss black', [(.001,.003), (.028,.003), (.03,.001)], onyx, 64)
    spin('Centre emblem', [(.0001,.005), (.018,.005), (.02,.003)], silver, 64)
    mi_glyph(wheel(0, 0, .005), (0, s, 0), (0, 0, 1), .031)
    valve = (pi if s > 0 else 0) - s * (-1.06 if isFront else .07)
    stud('Valve seal', valve, .249, [(.001,-.014), (.009,-.014), (.012,-.02), (.013,-.064)], black, 16)
    stud('Valve stem', valve, .249, [(.001,-.001), (.005,-.001), (.006,-.003), (.006,-.016)], rotor, 12)
    stud('Valve cap', valve, .249, [(.001,.003), (.005,.003), (.006,.001), (.006,-.006)], black, 12)

    hub = link(bpy.data.objects.new('Wheel pivot', None))
    hub.empty_display_size = .05
    hub.location = (xc, yCenter*s, R_TYRE)
    bpy.context.view_layer.update()
    for o in list(col.objects):
        if o != hub:
            o.parent = hub
            o.matrix_parent_inverse = hub.matrix_world.inverted()


for xc in axles:
    for s in (-1, 1):
        createWheel(xc, s)

group('00   |   Xiaomi YU7')
vehicle = link(bpy.data.objects.new('YU7   |   Exterior', None))
vehicle.empty_display_size = 0.15
for part in list(scene.objects):
    if part != vehicle and part.parent is None:
        part.parent = vehicle
        # The 2026 RWD body sits 8 mm higher. Keep all four contact patches fixed.
        if not part.name.startswith('Wheel pivot'):
            part.location.z += 0.008

# =============================================================================
# 05 | AUTOMOTIVE STUDIO CYCLORAMA, SCULPTED LIGHTBANKS & CAMERAS
# =============================================================================
group('05   |   Photography')

floor = mat('Studio • dark slate', (0.021, 0.025, 0.031), 0.0, 0.56, 0.0, 0.4)
floor.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value = .07
sweep(
    'Cyclorama',
    [[(r * cos(a), r * sin(a), z - 0.0005) for a in seq(0, 2 * pi, 144)[:-1]]
     for r, z in [(0.0001, 0), (7.5, 0)] + [(9.5 + 4.5 * sin(t), 4.5 - 4.5 * cos(t)) for t in seq(0, pi / 2, 48)] + [(14, 14)]],
    floor,
    wrap=True,
)

def aim(o, c):
    o.rotation_euler = (Vector(c) - o.location).to_track_quat('-Z', 'Y').to_euler()

def area(name, c, target, w, h, power, color, glossy=True, spread=2.4):
    l = bpy.data.lights.new(name, 'AREA')
    l.shape = 'RECTANGLE'; l.size = w; l.size_y = h; l.energy = power; l.color = color
    l.spread = spread
    o = link(bpy.data.objects.new(name, l)); o.location = c; aim(o, target)
    o.visible_glossy = glossy
    return o

# AI modified: broad, low-contrast studio cards trace the shoulders without
# putting a bright rectangular highlight across the windscreen.
area('Overhead key ribbon', (-0.7, -1.2, 6.1), (0, 0, 0.8), 7.6, 3.15, 1080, (0.98, 1, 1), False)
area('Upper side shoulder fill', (1.1, -4.8, 5.1), (0, 0, 0.85), 6.8, 2.4, 275, (0.94, 0.98, 1), False)
area('Subtle waist accent', (1.3, -3.4, 4.5), (0, 0, 0.9), 7.0, 1.4, 165, (0.88, 0.96, 1), False)
area('Soft side fill', (0.1, -6.2, 1.85), (0, 0, 0.78), 7.0, 1.6, 188, (0.95, 0.98, 1), False)
area('Front 3/4 softbox', (-5.6, -1.6, 2.8), (-1.2, 0, 0.65), 4.6, 2.1, 470, (1, 0.98, 0.95), False)
area('Rear rim ribbon', (1.6, 4.4, 3.85), (0.3, 0, 0.95), 6.4, 2.4, 520, (0.88, 0.94, 1), False)
area('Rear 3/4 kicker', (5.6, -2.8, 2.85), (1.8, 0, 0.72), 3, 1.25, 300, (1, 0.97, 0.92), False)
area('Valance fill', (4.45, -.13, .73), (2.4, 0, .49), 3.71, .58, 115, (.86,.94,1), False)
area('Low wheel fill', (-0.2, -5.5, 0.65), (0, 0, 0.42), 5.6, 0.65, 84, (0.95, 0.98, 1), False)
area('Edge ribbon', (0.25, 3.0, 5.4), (0, 0, 0.84), 7.4, 0.52, 110, (0.95, 1, 0.98), False)
area('Nose fill', (-4.85, 1.9, 1.13), (-2.45, 0, 0.45), 2.0, 1, 112, (0.91, 0.98, 1), False)

scene.objects['Cyclorama'].visible_glossy = False
links = scene.world.node_tree.links
direction = wn.new('ShaderNodeTexCoord')
horizon = wn.new('ShaderNodeVectorMath')
horizon.operation = 'DOT_PRODUCT'
horizon.inputs[1].default_value = (0.12, 0.02, 1.0)
links.new(direction.outputs['Generated'], horizon.inputs[0])
bands = wn.new('ShaderNodeMapRange')
bands.inputs['From Min'].default_value = -1
links.new(horizon.outputs['Value'], bands.inputs['Value'])
wall = wn.new('ShaderNodeValToRGB')
links.new(bands.outputs[0], wall.inputs[0])
wall.color_ramp.interpolation = 'B_SPLINE'
for index, (z, power) in enumerate(
    [
        (-1.0, 0.026),
        (1.0, .50),
        (-0.20, 0.016),
        (0.06, 0.035),
        (0.24, 0.21),
        (0.36, 1.78),
        (0.46, 0.16),
        (0.63, 0.075),
        (0.80, .795),
        (0.94, 3.55),
    ]
):
    band = wall.color_ramp.elements[index] if index < 2 else wall.color_ramp.elements.new(0.5 + 0.5 * z)
    band.color = (0.88 * power, power, 0.94 * power, 1)
ray = wn.new('ShaderNodeLightPath')
fill = wn.new('ShaderNodeMixRGB')
fill.inputs[1].default_value = (0.084, 0.096, 0.11, 1)
links.new(ray.outputs['Is Glossy Ray'], fill.inputs[0])
links.new(wall.outputs[0], fill.inputs[2])
links.new(fill.outputs[0], bg.inputs[0])


def camera(name, c, lens_mm=65, target=(0.0, 0.0, 0.76)):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens_mm
    o = link(bpy.data.objects.new(name, cam))
    o.location = c
    aim(o, target)
    return o


cams = [
    camera('01 • Front', (-7.75, -6.48, 1.60), 65, (-0.33, 0.0, 0.75)),
    camera('02 • Tail', (7.73, -6.53, 1.66), 65, (0.23, 0.0, 0.75)),
    camera('03 • Profile', (0.02, -16.5, 1.03), 100, (0.02, 0.0, 0.76)),
    camera('04 • Head-on', (-11.0, 0, 1.025), 96, (-1.70, 0, 0.78)),
]
cams[2].data.clip_start = 8.0
# AI modified: the close-ups and the lift-off layout share the actual vehicle geometry.
# Camera near planes make room for the photographer in the occupied two-row cabin.
cams.extend(
    [
        camera('05 • Straight rear', (11, 0, 1.045), 96, (1.7, 0, 0.785)),
        camera('06 • Cockpit', (0.666, 0, 1.34), 20.35, (-0.545, 0, 0.951)),
        camera('07 • Rear seats', (-0.18, -0.072, 1.24), 21, (1.10, 0, 0.90)),
        camera('08 • Space', (2.18, -5.586, 4.12), 45, (0.025, 0, 0.693)),
        camera('09 • Luggage', (3.72, -0.19, 1.952), 38, (1.70, 0, 0.866)),
        camera('10 • Plan', (0.026, 0, 6.9), 44, (0.026, 0, 0.64)),
        camera('11 • Cutaway', (1.0, -2.42, 7.40), 36.8, (0.0, 0, 0.746)),
        camera('12 • Open cabin', (-0.41, -2.86, 1.555), 38, (0.217, 0, 0.781)),
    ]
)
cams[5].data.clip_start = 0.03
cams[6].data.clip_start = 0.70
cams[9].data.type = 'ORTHO'
cams[9].data.ortho_scale = 5.14
cams[9].rotation_euler = (0, 0, 0)
area('Cabin • overhead bounce', (0.10, 0, 1.448), (-0.26, 0.11, 0.803), 0.88, 0.796, 7.2, (1, 0.946, 0.904), False)
area('Cabin • map bounce', (-0.475, -0.024, 1.269), (-0.10, 0, 0.841), 0.44, 0.463, 3.2, (0.88, 0.936, 1), False)
area('Cabin • reading bounce', (0.903, 0, 1.371), (1.00, 0, 0.749), 0.819, 0.466, 5.1, (1, 0.950, 0.91), False)
area('Cabin • hatch bounce', (1.772, 0, 1.193), (1.66, 0, 0.737), 0.638, 0.421, 2.11, (0.90, 0.951, 1), False)
scene.camera = cams[0]
bpy.context.view_layer.update()
for studio_object in col.objects:
    studio_object.hide_set(True)
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type == 'VIEW_3D':
            v = a.spaces.active
            v.overlay.show_overlays = False
            v.shading.color_type = 'MATERIAL'
            v.shading.light = 'STUDIO'
            v.shading.show_cavity = True
            v.shading.cavity_type = 'WORLD'
            v.clip_start = 0.01
            v.region_3d.view_distance = 7.58
            v.region_3d.view_location = (0.02, 0, 0.80)
            v.region_3d.view_rotation = cams[0].rotation_euler.to_quaternion()

bpy.ops.object.select_all(action='DESELECT')
scene.render.filepath = '//yu7-front.png'
layout = scene.copy()
layout.name = '02 · Interior  |  内部空间'
for assembly in list(layout.collection.children):
    if not assembly.name.startswith(('00 ', '05 ', '06A', '06C', '06E', '06F', '06G', '06J')):
        layout.collection.children.unlink(assembly)
layout.camera = cams[7]
layout.render.filepath = '//yu7-layout.png'
layout.view_settings.exposure = -0.88
for obj in col.objects:
    obj.hide_set(True, view_layer=layout.view_layers[0])
# Keep a second scene for the complete cabin with the rear hatch and canopy removed.
loading = scene.copy()
loading.name = '03 · Storage  |  储物空间'
for assembly in list(loading.collection.children):
    if not assembly.name.startswith(('00 ', '05 ', '06A', '06B', '06C', '06E', '06F', '06G', '06J')):
        loading.collection.children.unlink(assembly)
loading.camera = cams[8]
loading.render.filepath = '//yu7-storage.png'
loading.view_settings.exposure = -0.52
for obj in col.objects:
    obj.hide_set(True, view_layer=loading.view_layers[0])
cutaway = scene.copy()
cutaway.name = '04 · Cutaway  |  去顶整车'
for assembly in list(cutaway.collection.children):
    if assembly.name.startswith(('02 ', '06D', '06H')):
        cutaway.collection.children.unlink(assembly)
cutaway.camera = cams[10]
cutaway.render.filepath = '//yu7-cutaway.png'
cutaway.view_settings.exposure = -0.53
for obj in col.objects:
    obj.hide_set(True, view_layer=cutaway.view_layers[0])
dashView = scene.copy()
dashView.name = '05 · Dashboard  |  驾驶台特写'
dashView.collection.children.unlink(next(c for c in dashView.collection.children if c.name.startswith('06J')))
dashView.camera = cams[5]
dashView.render.filepath = '//yu7-cockpit.png'
for obj in col.objects:
    obj.hide_set(True, view_layer=dashView.view_layers[0])
# One list drives the timeline, still filenames and initial scene cameras.
shots = [
    (scene, 'front'),
    (scene, 'rear'),
    (scene, 'side'),
    (scene, 'nose'),
    (scene, 'back'),
    (dashView, 'cockpit'),
    (scene, 'row2'),
    (layout, 'layout'),
    (loading, 'storage'),
    (loading, 'plan'),
    (cutaway, 'cutaway'),
    (layout, 'seats'),
]
for i, (owner, label) in enumerate(shots):
    mark = owner.timeline_markers.new(cams[i].name, frame=1 + i * 10)
    mark.camera = cams[i]

for owner in (scene, layout, loading, cutaway, dashView):
    owner.use_fake_user = True
    markers = sorted(owner.timeline_markers, key=lambda marker: marker.frame)
    owner.frame_start, owner.frame_end = markers[0].frame, markers[-1].frame
    owner.frame_set(owner.frame_start)
    owner.camera = markers[0].camera
    owner['Reference'] = '2026 YU7 RWD | 4999 x 1996 x 1608 mm. 3,000 mm wheelbase. Estimated interior packaging.'
bpy.context.window.scene = scene
guide = bpy.data.texts.new('先读我 · YU7 v7')
guide.write("""小米 YU7 · 2026 款后驱标准版 | v7
右上角切换场景，在时间轴上输入下列帧号。小键盘 0 进入相机视图，F12 渲染。
01  整车     1 前侧 / 11 后侧 / 21 正侧 / 31 正前 / 41 正后 / 61 后排
02  内部空间 71 侧面拆视 / 111 座椅近景
03  储物空间 81 后备厢 / 91 顶视布局（前备厢位于左侧）
04  去顶整车 101 保留四轮和车身的座舱剖视
05  驾驶台   51 仅在此场景移去前排靠背，以便观察仪表台
场景共用模型。06A 至 06J 集合可分别控制地板、门板、顶棚、行李厢、座椅及仪表台。
参考 2026 后驱标准版实拍及小米汽车官网普通 YU7。沿用宝石绿和 21 英寸幻刃造型，采用浅色座舱。
本模型按照片推估内饰和储物空间，屏幕为静态示意。不包含机械开合、整车工程结构或原厂安装尺寸。
""")


def render_views(test):
    for i, (owner, angle) in enumerate(shots):
        if test:
            owner.render.resolution_percentage = 52
            owner.cycles.samples = 6
        bpy.context.window.scene = owner
        owner.frame_set(1 + i * 10)
        owner.camera = cams[i]
        owner.render.filepath = str(out / ('.work' if test else '') / ('yu7-' + angle + '.png'))
        bpy.ops.render.render(write_still=True, scene=owner.name)


if 'draft' in sys.argv:
    (out / '.work').mkdir(exist_ok=True)
    render_views(True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'xiaomi-yu7.blend'), compress=True)
    if 'final' in sys.argv:
        render_views(False)
