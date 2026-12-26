"""Build the Premier League trophy in Blender and export it for the website.

Run with: blender --background --python blender/trophy.py
Add "-- preview.png" at the end to also render a preview picture.

Everything is made from code, using measurements taken from photos of the
real trophy. The trophy stands on z = 0, is 5.2 units tall and faces -Y.
The champions' names and the ribbon colours are added by the website.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "public" / "models" / "trophy.glb"
SEGMENTS = 96


# Helpers
def material(name, color, metallic, roughness):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = roughness
    return m


def add(name, mesh, mat, sharp=35):
    """Put a mesh in the scene with smooth shading, keeping hard edges sharp."""
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    mesh.materials.clear()
    mesh.materials.append(mat)
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=math.radians(sharp))
    return ob


def from_bmesh(name, bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def apply_modifiers(ob):
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(deps))
    ob.modifiers.clear()
    ob.data = mesh


def smooth_path(points, steps=8):
    """Catmull-Rom curve through the points."""
    pts = [Vector(p) for p in points]
    pts = [pts[0] * 2 - pts[1], *pts, pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(pts) - 2):
        a, b, c, d = pts[i - 1:i + 3]
        for k in range(steps):
            t = k / steps
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [pts[-2]]


def lathe(name, profile, mat, sharp=35):
    """Spin a list of (radius, height) points around the z axis, with UVs."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    lengths = [0.0]
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        lengths.append(lengths[-1] + math.hypot(r1 - r0, z1 - z0))
    rows = [[bm.verts.new((r * math.sin(a), -r * math.cos(a), z))
             for a in (2 * math.pi * s / SEGMENTS for s in range(SEGMENTS))] for r, z in profile]
    for i in range(len(rows) - 1):
        for s in range(SEGMENTS):
            t = (s + 1) % SEGMENTS
            face = bm.faces.new((rows[i][s], rows[i][t], rows[i + 1][t], rows[i + 1][s]))
            corners = ((s, i), (s + 1, i), (s + 1, i + 1), (s, i + 1))
            for loop, (u, v) in zip(face.loops, corners):
                loop[uv].uv = (u / SEGMENTS, lengths[v] / lengths[-1])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return add(name, mesh, mat, sharp)


def bar(name, path, mat, thick, depth, bevel=0.012):
    """Sweep a flat bar along a path in the x-z plane."""
    pts = [Vector((x, z)) for x, z in path]
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        before = (p - pts[i - 1]).normalized() if i else None
        after = (pts[i + 1] - p).normalized() if i < len(pts) - 1 else None
        d = ((before or after) + (after or before)).normalized()
        n = Vector((-d.y, d.x))
        k = 1 / max(0.5, d.dot(before or after))     # keep the width at corners
        a, b = p + n * thick / 2 * k, p - n * thick / 2 * k
        rings.append([bm.verts.new((q.x, y, q.y)) for q, y in
                      ((a, -depth / 2), (a, depth / 2), (b, depth / 2), (b, -depth / 2))])
    for r0, r1 in zip(rings, rings[1:]):
        for j in range(4):
            bm.faces.new((r0[j], r0[(j + 1) % 4], r1[(j + 1) % 4], r1[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    ob = add(name, from_bmesh(name, bm), mat, 40)
    mod = ob.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments, mod.angle_limit = bevel, 2, math.radians(50)
    apply_modifiers(ob)
    return ob


def ball(bm, centre, radius, scale=(1, 1, 1), detail=2):
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=radius,
                               matrix=Matrix.Translation(centre) @ Matrix.Diagonal((*scale, 1)))


# Malachite: dark and light green bands that wander like the real stone
def malachite():
    w, h = 1024, 256
    x, y = np.meshgrid(np.linspace(0, 2 * np.pi, w, endpoint=False), np.linspace(0, 1, h))
    rng = np.random.default_rng(4)
    field = np.zeros((h, w))
    for k in range(1, 9):
        a, b, c = rng.uniform(0, 6.28, 3)
        field += np.sin(k * 3 * x + a + 2.2 * np.sin(y * 7 + b)) * np.cos(y * (3 + 2 * k) + c) / k ** 0.8
    bands = 0.5 + 0.5 * np.sin(field * 9)
    fine = 0.5 + 0.5 * np.sin(field * 37)
    t = np.clip(0.75 * bands + 0.25 * fine, 0, 1)[..., None]
    dark, light = np.array([0.010, 0.13, 0.085]), np.array([0.07, 0.47, 0.30])
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :3] = dark + (light - dark) * t ** 1.5
    img = bpy.data.images.new("malachite", w, h)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    m = material("malachite", (1, 1, 1), 0, 0.12)
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = img
    m.node_tree.links.new(tex.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return m


# Outline of the cup, from the foot to the rounded shoulder
CUP = [(0.235, 1.09), (0.262, 1.16), (0.33, 1.32), (0.435, 1.62), (0.535, 2.0), (0.615, 2.4),
       (0.664, 2.78), (0.685, 3.04), (0.678, 3.18), (0.645, 3.28), (0.59, 3.33)]


def cup_radius(z):
    for a, b in zip(CUP, CUP[1:]):
        if a[1] <= z <= b[1]:
            return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
    return CUP[-1][0]


def build_base_and_cup(silver, stone, engraved):
    lathe("stone_bottom", [(0, 0), (0.77, 0), (0.8, 0.03), (0.805, 0.1), (0.785, 0.17), (0.755, 0.19), (0.7, 0.19)], stone, 50)
    lathe("engraved_band", [(0.745, 0.19), (0.525, 0.56)], engraved)
    lathe("stone_ring", [(0.5, 0.555), (0.527, 0.56), (0.532, 0.6), (0.505, 0.655), (0.48, 0.66)], stone, 50)
    foot = [tuple(p) for p in smooth_path([(0.5, 0.66), (0.44, 0.735), (0.375, 0.8), (0.345, 0.85)], 6)]
    lathe("foot", foot + [(0.365, 0.86), (0.375, 0.88), (0.365, 0.9), (0.31, 0.91), (0.285, 0.95), (0.285, 0.99),
                          (0.325, 1.0), (0.338, 1.03), (0.325, 1.06), (0.26, 1.075), (0.235, 1.09)], silver)
    lathe("cup", [tuple(p) for p in smooth_path(CUP, 7)], silver)
    neck = [tuple(p) for p in smooth_path([(0.445, 3.52), (0.4, 3.6), (0.382, 3.72), (0.392, 3.85), (0.44, 3.95), (0.5, 3.985)], 6)]
    lathe("shoulder_and_neck",
          [(0.59, 3.33), (0.6, 3.345), (0.6, 3.375), (0.535, 3.395), (0.53, 3.41), (0.535, 3.44), (0.47, 3.46),
           (0.462, 3.475), (0.465, 3.505), *neck,
           (0.555, 3.99), (0.588, 4.02), (0.592, 4.06), (0.575, 4.09), (0.5, 4.16), (0.47, 4.18), (0.0, 4.18)], silver)


def build_lettering(mat):
    """The words on the front of the cup, wrapped around its curve."""
    curve = bpy.data.curves.new("words", "FONT")
    curve.body = "Premier\nLeague"
    curve.size, curve.space_line, curve.extrude = 0.33, 0.64, 0.012
    for font in ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"):
        if Path(font).exists():
            curve.font = bpy.data.fonts.load(font)
            break
    temp = bpy.data.objects.new("words", curve)
    bpy.context.collection.objects.link(temp)
    mesh = bpy.data.meshes.new_from_object(temp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(temp)
    xs = [v.co.x for v in mesh.vertices]
    mid = (min(xs) + max(xs)) / 2
    for v in mesh.vertices:
        z = 2.76 + v.co.y
        r = cup_radius(z) + 0.004 + v.co.z
        a = (v.co.x - mid) / 0.66
        v.co = (r * math.sin(a), -r * math.cos(a), z)
    add("lettering", mesh, mat)


def build_crown(gold):
    lathe("crown_band", [(0.45, 4.17), (0.485, 4.175), (0.49, 4.195), (0.468, 4.21), (0.482, 4.37), (0.505, 4.375),
                         (0.51, 4.395), (0.5, 4.41), (0.46, 4.41), (0.44, 4.18)], gold)

    # A zigzag strip that leans outwards, with open triangles below it
    def ring_point(i, z):
        r = 0.49 + (z - 4.4) * 0.36
        a = math.radians(22.5 * i)
        return (r * math.sin(a), -r * math.cos(a), z)

    bm = bmesh.new()
    top = [bm.verts.new(ring_point(i, 5.04 if i % 2 else 4.75)) for i in range(16)]
    low = [bm.verts.new(ring_point(i, 4.665 if i % 2 else 4.42)) for i in range(16)]
    for i in range(16):
        j = (i + 1) % 16
        bm.faces.new((low[i], low[j], top[j], top[i]))
    ob = add("crown_points", from_bmesh("crown_points", bm), gold, 20)
    solid = ob.modifiers.new("solid", "SOLIDIFY")
    solid.thickness, solid.offset = 0.04, 0
    bevel = ob.modifiers.new("bevel", "BEVEL")
    bevel.width, bevel.segments, bevel.angle_limit = 0.007, 2, math.radians(60)
    apply_modifiers(ob)

    # Balls on the tips, then pentagons and studs around the band
    bm = bmesh.new()
    for i in range(1, 16, 2):
        x, y, z = ring_point(i, 5.04)
        ball(bm, (x * 1.01, y * 1.01, z + 0.065), 0.06, detail=3)
    for i in range(16):
        a = math.radians(22.5 * i + 11.25)
        place = Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -0.478, 4.29)) @ Matrix.Rotation(math.pi / 2, 4, "X")
        if i % 2:
            bmesh.ops.create_cone(bm, segments=5, radius1=0.055, radius2=0.034, depth=0.03, cap_ends=True,
                                  matrix=place @ Matrix.Rotation(math.pi / 2, 4, "Z"))
        else:
            ball(bm, place @ Vector((0, 0, 0)), 0.021)
    add("crown_details", from_bmesh("crown_details", bm), gold, 30)


# The lion, traced from a photo. Points are (along, up, sideways) in
# hundredths of the space inside the handle, facing +x, feet at up = 0.
def limb(balls, points, flat=1.0):
    """A row of overlapping balls that makes a rounded, tapering shape."""
    pts = [(Vector((x, w, z)), r) for x, z, w, r in points]
    for (a, ra), (b, rb) in zip(pts, pts[1:]):
        n = max(2, int((b - a).length / (min(ra, rb) * 0.3)))
        for k in range(n + 1):
            t = k / n
            balls.append((*a.lerp(b, t), ra + (rb - ra) * t, flat))


def balls_mesh(name, balls):
    """One mesh holding every ball. Building them together is much faster than one by one."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
    unit = np.array([v.co[:] for v in bm.verts])
    faces = np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free()
    balls = np.array(balls)
    size = balls[:, 3, None] * np.stack([np.ones(len(balls)), balls[:, 4], np.ones(len(balls))], axis=1)
    verts = unit[None] * size[:, None] + balls[:, None, :3]
    all_faces = faces[None] + len(unit) * np.arange(len(balls))[:, None, None]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts.reshape(-1, 3).tolist(), [], all_faces.reshape(-1, 3).tolist())
    return mesh


def lion_mesh(gold):
    random.seed(3)
    balls = []
    limb(balls, [(262, 206, 0, 58), (330, 212, 0, 50), (400, 210, 0, 50), (505, 205, 0, 68)], 0.85)   # body
    limb(balls, [(505, 225, 0, 70), (535, 300, 0, 66), (562, 350, 0, 52)], 0.85)                       # neck
    limb(balls, [(580, 352, 0, 45), (612, 342, 0, 31), (646, 328, 0, 21), (656, 316, 0, 15)], 0.9)     # head and nose
    limb(balls, [(596, 288, 0, 25), (622, 268, 0, 17), (638, 268, 0, 12)], 0.9)                        # lower jaw
    for w in (-1, 1):
        limb(balls, [(600, 372, 20 * w, 13), (622, 364, 17 * w, 10)])                                  # brow
        limb(balls, [(560, 385, 34 * w, 13), (553, 402, 38 * w, 8)])                                   # ear
    limb(balls, [(255, 195, -26, 50), (228, 124, -36, 33), (180, 82, -38, 21), (172, 40, -38, 17), (186, 16, -38, 17), (214, 13, -38, 15)])
    limb(balls, [(285, 185, 26, 46), (292, 112, 34, 28), (256, 76, 36, 19), (256, 34, 36, 16), (268, 15, 36, 16), (294, 13, 36, 14)])
    limb(balls, [(500, 165, 30, 38), (500, 95, 34, 22), (498, 40, 34, 17), (510, 16, 34, 18), (532, 13, 34, 15)])
    limb(balls, [(545, 180, -28, 38), (598, 148, -30, 25), (660, 152, -22, 18), (715, 163, -10, 16), (742, 156, -6, 15)])   # paw on the ball
    tail = smooth_path([(222, 232, 0), (192, 278, 0), (220, 328, 0), (310, 338, 0), (395, 348, 0), (426, 388, 0),
                        (392, 424, 0), (310, 434, 0), (240, 426, 0)], 5)
    limb(balls, [(p.x, p.y, 0, 13 - 4 * i / len(tail)) for i, p in enumerate(tail)])
    limb(balls, [(240, 426, 0, 13), (208, 412, 0, 21), (178, 420, 0, 14), (150, 452, 0, 4)])
    limb(balls, [(212, 412, 0, 16), (180, 398, 0, 5)])
    # Mane: rows of overlapping locks
    for row in range(8):
        t = row / 7
        cx, cz, r = 498 + 74 * t, 170 + 205 * t, 73 - 17 * t
        for k in range(11):
            a = math.radians(-128 + 256 * k / 10 + (row % 2) * 12)
            back, side = -math.cos(a), math.sin(a)
            p = (cx + back * r * 0.98, cz + 8 * math.cos(a), side * r * 0.86)
            q = (p[0] + back * 5 - 6, p[1] - 27 - random.random() * 5, p[2] * 1.05)
            limb(balls, [(*p, 14), (*q, 5)])
    # Small crown
    for k in range(10):
        a = 2 * math.pi * k / 10
        x, w = 566 + 40 * math.cos(a), 36 * math.sin(a)
        limb(balls, [(x, 396, w, 9), (566 + 40 * math.cos(a + 0.63), 396, 36 * math.sin(a + 0.63), 9)])
        if k % 2 == 0:
            tx, tw = 566 + 56 * math.cos(a), 50 * math.sin(a)
            limb(balls, [(x, 400, w, 10), (tx, 440, tw, 7)])
            balls.append((tx, tw, 450, 12, 1))

    ob = add("lion", balls_mesh("lion", balls), gold, 180)
    remesh = ob.modifiers.new("remesh", "REMESH")
    remesh.mode, remesh.voxel_size, remesh.use_smooth_shade = "VOXEL", 3.6, True
    soft = ob.modifiers.new("soft", "SMOOTH")
    soft.factor, soft.iterations = 0.5, 2
    fewer = ob.modifiers.new("fewer", "DECIMATE")
    fewer.ratio = 0.22
    apply_modifiers(ob)
    ob.data.shade_smooth()
    return ob


def football(gold):
    """An icosahedron with its corners cut off is a football: 12 pentagons and 20 hexagons."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
    bmesh.ops.bevel(bm, geom=bm.verts[:], offset=100 / 3, offset_type="PERCENT", affect="VERTICES", segments=1)
    panels = bm.faces[:]
    bmesh.ops.inset_individual(bm, faces=panels, thickness=0.035, depth=0)
    inner = {v for f in panels for v in f.verts}
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    for v in bm.verts:
        v.co = v.co.normalized() * (0.955 if v not in inner and any(e.other_vert(v) in inner for e in v.link_edges) else 1)
    return add("football", from_bmesh("football", bm), gold, 25)


def build_handles(silver, gold):
    curve = smooth_path([(1.275, 3.2), (1.262, 2.95), (1.2, 2.6), (1.08, 2.2), (0.89, 1.78), (0.65, 1.38), (0.42, 1.09), (0.3, 0.98)], 5)
    outer = [(0.42, 3.99), (1.275, 3.99), *[tuple(p) for p in curve]]
    lion, football_ob = lion_mesh(gold), football(gold)
    unit = 0.00092
    for side in (1, -1):
        bar(f"handle_{side}", [(x * side, z) for x, z in outer], silver, 0.05, 0.12)
        bar(f"shelf_{side}", [(0.5 * side, 3.5), (1.26 * side, 3.5)], silver, 0.05, 0.12)
        # Both lions face the cup
        place = Matrix.Translation((1.25 * side, 0, 3.525)) @ Matrix.Diagonal((-side * unit, unit, unit, 1)) @ Matrix.Translation((-100, 0, 0))
        for ob, where in ((lion, place), (football_ob, place @ Matrix.Translation((735, 0, 72)) @ Matrix.Scale(70, 4))):
            copy = ob.copy()
            bpy.context.collection.objects.link(copy)
            copy.matrix_world = where
    bpy.data.objects.remove(lion)
    bpy.data.objects.remove(football_ob)


def build_ribbons(mat):
    """Silk ribbons looped over the handle shelves, hanging front and back."""
    # x position, width, how far the front and back ends hang down, wave offset
    ribbons = [(0.86, 0.2, 0.62, 0.92, 0.3), (1.09, 0.2, 0.86, 0.5, 2.1)]
    for side in (1, -1):
        for n, (x0, width, front, back, phase) in enumerate(ribbons):
            phase += 0 if side > 0 else 1.3
            bm = bmesh.new()
            uv = bm.loops.layers.uv.new("UVMap")
            path = []
            steps, across_n = 60, 14
            for face, end in ((-1, front), (1, back)):
                part = []
                for k in range(steps + 1):
                    t = k / steps                       # 0 at the shelf, 1 at the loose end
                    z = 3.44 - (3.44 - end) * t
                    y = face * (0.072 + 0.012 * n + 0.13 * t ** 0.7 + 0.035 * t * math.sin(6 * t + phase))
                    x = x0 + 0.05 * t * math.sin(3 * t + phase) + 0.03 * n * t
                    turn = 0.75 * t * math.sin(3.4 * t + phase * 1.7)
                    part.append((x, y, z, turn))
                path.append(part)
            over = [(x0, y, 3.532 + 0.004 * n, 0) for y in (-0.06, 0.0, 0.06)]
            line = path[0][::-1] + over + path[1]
            total, dist = 0, [0]
            for a, b in zip(line, line[1:]):
                total += math.dist(a[:3], b[:3])
                dist.append(total)
            rows = []
            for i, (x, y, z, turn) in enumerate(line):
                row = []
                # Bunched up at the shelf, opening out lower down, with soft folds
                fall = min(1, max(0, (3.5 - z) / 2.4))
                spread = 0.7 + 0.3 * fall ** 0.5
                for j in range(across_n + 1):
                    u = j / across_n - 0.5
                    s = u * width * spread
                    fold = 0.022 * (1 - 0.6 * fall) * math.sin(2 * math.pi * 1.6 * u + phase + 1.5 * fall)
                    fold += 0.018 * fall * math.sin(2 * math.pi * 0.8 * u + 5 * fall + phase * 2)
                    out = fold * (1 if y > 0 else -1) if abs(y) > 0.065 else 0
                    slant = u * 0.18 if i in (0, len(line) - 1) else 0    # ends are cut at an angle
                    row.append(bm.verts.new((side * (x + s * math.cos(turn) - out * math.sin(turn)),
                                             y + s * math.sin(turn) + out * math.cos(turn), z + slant)))
                rows.append(row)
            for i in range(len(rows) - 1):
                for j in range(across_n):
                    f = bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
                    for loop, (jj, ii) in zip(f.loops, ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))):
                        across = 1 - jj / across_n if side > 0 else jj / across_n   # so the words are not mirrored
                        loop[uv].uv = (dist[ii] / width, across)
            # The printed side has to face outwards
            front_face = min(bm.faces, key=lambda f: f.calc_center_median().y)
            front_face.normal_update()
            if front_face.normal.y > 0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces)
            mesh = bpy.data.meshes.new("ribbon")
            bm.to_mesh(mesh)
            bm.free()
            add(f"ribbon_{side}_{n}", mesh, mat, 180)


def bake_shading():
    """Store how hidden each point is, so gaps and corners look darker on the website."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.world = bpy.data.worlds.new("bake")
    scene.world.light_settings.distance = 0.7
    # Long flat bars have too few points to hold shading, so they are left out
    done = set()
    for ob in list(scene.objects):
        if ob.data.name in done or ob.name.startswith(("handle", "shelf", "lettering")):
            continue
        done.add(ob.data.name)
        ob.data.color_attributes.new("shade", "BYTE_COLOR", "POINT")
        ob.data.color_attributes.active_color_index = 0
        ob.data.color_attributes.render_color_index = 0
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")


def preview(path):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.42, 0.36, 1)
    scene.world = world
    for loc, size, power in (((-5, -4, 6), 3, 500), ((5, -3, 4), 2, 400), ((0, 6, 5), 4, 300)):
        light = bpy.data.lights.new("l", "AREA")
        light.energy, light.size = power, size
        ob = bpy.data.objects.new("l", light)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 2.6)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(ob)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 85
    cam.location = (2.2, -14.5, 3.6)
    cam.rotation_euler = (Vector((0, 0, 2.6)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 780, 1100
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    silver = material("silver", (0.93, 0.94, 0.95), 1, 0.07)
    gold = material("gold", (0.95, 0.62, 0.17), 1, 0.13)
    lettering = material("lettering", (0.3, 0.32, 0.33), 1, 0.42)
    engraved = material("engraved", (0.9, 0.91, 0.92), 1, 0.2)
    ribbon = material("ribbon", (0.75, 0.01, 0.03), 0, 0.55)
    ribbon.use_backface_culling = False

    build_base_and_cup(silver, malachite(), engraved)
    build_lettering(lettering)
    build_crown(gold)
    build_handles(silver, gold)
    build_ribbons(ribbon)
    bake_shading()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", export_yup=True,
                              export_image_format="JPEG", export_apply=True,
                              export_vertex_color="ACTIVE")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")
    if "--" in sys.argv:
        preview(Path(sys.argv[sys.argv.index("--") + 1]).resolve())


main()
