"""Builds the autumn town diorama in Blender and exports it for Godot.

    blender -b -P blender/build_town.py            # build, save .blend, export glTF
    blender -b -P blender/build_town.py -- --render  # also render a Cycles preview

Output
    blender/town.blend                  the editable Blender scene
    game/assets/models/town.gltf (+bin) referencing game/assets/textures/*.png

Naming conventions understood by the Godot side:
    *-col           visible mesh + trimesh collision (Godot import suffix)
    *-convcolonly   invisible convex collision only (Godot import suffix)
    Marker_*        empties used to spawn gameplay objects / lights / particles
    Water*          gets the water shader, leaves_* materials get wind sway
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import layout as L  # noqa: E402

TEX_DIR = os.path.join(ROOT, "game", "assets", "textures")
OUT_GLTF = os.path.join(ROOT, "game", "assets", "models", "town.gltf")
OUT_BLEND = os.path.join(HERE, "town.blend")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

rng = random.Random(20261206)
TH = L.TERRACE_H
UP = Vector((0, 0, 1))


# =================================================================== materials
def srgb_to_lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


# name: (texture, (tile_u, tile_v) metres, colour, emission, roughness, metallic)
MAT_DEFS = {
    "ground_map": ("ground_map.png", None, None, 0, 0.95, 0),
    "grass_tile": ("grass_tile.png", (2, 2), None, 0, 0.95, 0),
    "dirt_tile": ("dirt_tile.png", (2, 2), None, 0, 0.95, 0),
    "plaster": ("plaster.png", (2, 2), None, 0, 0.9, 0),
    "timber": ("timber.png", (1, 1), None, 0, 0.85, 0),
    "roof_red": ("roof_red.png", (2, 2), None, 0, 0.8, 0),
    "roof_slate": ("roof_slate.png", (2, 2), None, 0, 0.75, 0),
    "roof_brown": ("roof_brown.png", (2, 2), None, 0, 0.8, 0),
    "stone_wall": ("stone_wall.png", (2, 2), None, 0, 0.9, 0),
    "stone_light": ("stone_light.png", (2, 2), None, 0, 0.9, 0),
    "stone_smooth": ("stone_smooth.png", (2, 2), None, 0, 0.85, 0),
    "planks": ("planks.png", (2, 2), None, 0, 0.85, 0),
    "bark": ("bark.png", (1, 2), None, 0, 0.95, 0),
    "leaves_orange": ("leaves_orange.png", (2, 2), None, 0, 0.9, 0),
    "leaves_red": ("leaves_red.png", (2, 2), None, 0, 0.9, 0),
    "leaves_gold": ("leaves_gold.png", (2, 2), None, 0, 0.9, 0),
    "leaves_green": ("leaves_green.png", (2, 2), None, 0, 0.9, 0),
    "leaves_pink": ("leaves_pink.png", (2, 2), None, 0, 0.9, 0),
    "window": ("window.png", None, None, 1.6, 0.4, 0),
    "door": ("door.png", None, None, 0, 0.8, 0),
    "hay": ("hay.png", (1, 1), None, 0, 0.95, 0),
    "pumpkin": ("pumpkin.png", None, None, 0, 0.6, 0),
    "awning": ("awning.png", (1, 1), None, 0, 0.9, 0),
    "flowerbed": ("flowerbed.png", (1, 1), None, 0, 0.9, 0),
    "sail": ("sail.png", (1, 2), None, 0, 0.9, 0),
    "lantern_paper": ("lantern.png", (1, 1), None, 0, 0.8, 0),
    "iron": (None, None, (0.16, 0.14, 0.15), 0, 0.55, 0.6),
    "lamp_glass": (None, None, (1.0, 0.78, 0.45), 5.0, 0.3, 0),
    "water": (None, None, (0.20, 0.42, 0.48), 0, 0.1, 0),
    "gold": (None, None, (0.86, 0.64, 0.28), 0, 0.35, 0.85),
    "cloth_red": (None, None, (0.72, 0.28, 0.22), 0, 0.9, 0),
    "cloth_blue": (None, None, (0.30, 0.40, 0.58), 0, 0.9, 0),
    "apple": (None, None, (0.78, 0.16, 0.12), 0, 0.5, 0),
    "dark": (None, None, (0.07, 0.05, 0.05), 0, 1.0, 0),
}
MATS = {}


def get_mat(name):
    if name in MATS:
        return MATS[name]
    tex, tile, col, emit, rough, metal = MAT_DEFS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Specular IOR Level"].default_value = 0.3
    if tex:
        img = bpy.data.images.load(os.path.join(TEX_DIR, tex), check_existing=True)
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        tn.interpolation = "Closest"          # pixel art: no filtering
        tn.location = (-400, 200)
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
        if emit:
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emit
    else:
        lc = srgb_to_lin(col)
        bsdf.inputs["Base Color"].default_value = (*lc, 1)
        if emit:
            bsdf.inputs["Emission Color"].default_value = (*lc, 1)
            bsdf.inputs["Emission Strength"].default_value = emit
    MATS[name] = m
    return m


def tile_of(mat):
    t = MAT_DEFS[mat][1]
    return t if t else (1, 1)


# =================================================================== collections
def coll(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


# =================================================================== mesh builder
def box_uv(co, n, tile):
    tu, tv = tile
    ax = max(range(3), key=lambda i: abs(n[i]))
    if ax == 2:
        return (co.x / tu, (co.y if n.z > 0 else -co.y) / tv)
    if ax == 0:
        return ((co.y if n.x > 0 else -co.y) / tu, co.z / tv)
    return ((-co.x if n.y > 0 else co.x) / tu, co.z / tv)


class MB:
    """Accumulates faces with materials and UVs into one mesh object."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.mats = []

    def mi(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def face(self, pts, mat, uvs=None, tile=None, smooth=False):
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        f = self.bm.faces.new(vs)
        f.material_index = self.mi(mat)
        f.smooth = smooth
        f.normal_update()
        t = tile or tile_of(mat)
        for i, lp in enumerate(f.loops):
            lp[self.uv].uv = uvs[i] if uvs else box_uv(lp.vert.co, f.normal, t)
        return f

    def box(self, x0, y0, z0, x1, y1, z1, mat, M=None, skip=(), mats=None, tile=None):
        P = {
            "bottom": [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)],
            "top": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            "south": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            "north": [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
            "west": [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
            "east": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
        }
        for k, pts in P.items():
            if k in skip:
                continue
            if M is not None:
                pts = [M @ Vector(p) for p in pts]
            self.face(pts, (mats or {}).get(k, mat), tile=tile)

    def beam(self, p0, p1, w, h, mat, up=UP):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        xd = d.normalized()
        up = Vector(up)
        if abs(xd.dot(up)) > 0.98:
            up = Vector((0, 1, 0))
        yd = up.cross(xd).normalized()
        zd = xd.cross(yd)
        M = Matrix((xd, yd, zd)).transposed().to_4x4()
        M.translation = p0
        self.box(0, -w / 2, -h / 2, d.length, w / 2, h / 2, mat, M=M)

    def prim(self, tmp, mat, uv="box", tile=None, smooth=False, center=None, rep=1.0):
        tmp.normal_update()
        vm = {v: self.bm.verts.new(v.co.copy()) for v in tmp.verts}
        t = tile or tile_of(mat)
        zs = [v.co.z for v in tmp.verts]
        zmin, zmax = min(zs), max(zs)
        c = Vector(center) if center else sum((v.co for v in tmp.verts), Vector()) / len(tmp.verts)
        for f in tmp.faces:
            nf = self.bm.faces.new([vm[v] for v in f.verts])
            nf.material_index = self.mi(mat)
            nf.smooth = smooth
            if uv == "box" or (uv.startswith("cyl") and abs(f.normal.z) > 0.85):
                for lp, v in zip(nf.loops, f.verts):
                    lp[self.uv].uv = box_uv(v.co, f.normal, t)
                continue
            fc = f.calc_center_median()
            ac = math.atan2(fc.y - c.y, fc.x - c.x)
            for lp, v in zip(nf.loops, f.verts):
                a = math.atan2(v.co.y - c.y, v.co.x - c.x)
                while a - ac > math.pi:
                    a -= 2 * math.pi
                while a - ac < -math.pi:
                    a += 2 * math.pi
                if uv == "cyl":
                    r = (Vector((v.co.x, v.co.y, 0)) - Vector((c.x, c.y, 0))).length
                    r = max(r, 0.3)
                    lp[self.uv].uv = (a * r / t[0], v.co.z / t[1])
                else:  # cylfit: wrap the texture `rep` times around, fit height
                    lp[self.uv].uv = (a / (2 * math.pi) * rep, (v.co.z - zmin) / max(zmax - zmin, 1e-4))
        tmp.free()

    def obj(self, collection="Town", smooth_angle=None):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(get_mat(m))
        ob = bpy.data.objects.new(self.name, me)
        coll(collection).objects.link(ob)
        return ob


def cone(r1, r2, h, seg=12, M=None, caps=True):
    bm = bmesh.new()
    mat = Matrix.Translation((0, 0, h / 2))
    if M is not None:
        mat = M @ mat
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=seg,
                          radius1=r1, radius2=r2, depth=h, matrix=mat)
    return bm


def ico(r, sub=2, M=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r,
                               matrix=M if M is not None else Matrix())
    return bm


def uvsphere(r, us=12, vs=8, M=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=us, v_segments=vs, radius=r,
                              matrix=M if M is not None else Matrix())
    return bm


def TRS(t=(0, 0, 0), rz=0.0, s=(1, 1, 1), rx=0.0, ry=0.0):
    return (Matrix.Translation(t) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y")
            @ Matrix.Rotation(rx, 4, "X") @ Matrix.Diagonal((*s, 1)))


def marker(name, loc, collection="Markers"):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "SPHERE"
    e.empty_display_size = 0.3
    e.location = loc
    coll(collection).objects.link(e)
    return e


def collider(name, x0, y0, z0, x1, y1, z1, M=None):
    """Invisible convex box collision for Godot."""
    mb = MB(f"{name}-convcolonly")
    mb.box(x0, y0, z0, x1, y1, z1, "dark", M=M)
    ob = mb.obj("Collision")
    ob.display_type = "WIRE"
    ob.hide_render = True
    return ob


def collider_prism(name, cx, cy, z0, z1, r, seg=12):
    mb = MB(f"{name}-convcolonly")
    mb.prim(cone(r, r, z1 - z0, seg, Matrix.Translation((cx, cy, z0))), "dark")
    ob = mb.obj("Collision")
    ob.display_type = "WIRE"
    ob.hide_render = True
    return ob


_ccount = {}


def cname(base):
    _ccount[base] = _ccount.get(base, 0) + 1
    return f"{base}{_ccount[base]:02d}"


# =================================================================== terrain
def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def channel(x, y):
    d = abs(y - L.stream_y(x))
    return L.BED_Z * smoothstep(L.BANK_HALF, 0.9, d)


def in_map(x, y):
    return L.MAP_X0 <= x <= L.MAP_X1 and L.MAP_Y0 <= y <= L.MAP_Y1


def hills(x, y):
    """Height of the surrounding countryside outside the painted map."""
    z = TH * smoothstep(9.0, 12.5, y) + channel(x, y)
    z += max(0.0, y - 28) * 0.24 + max(0.0, abs(x) - 44) * 0.2 + max(0.0, -y - 34) * 0.18
    far = max(0.0, min(1.0, (max(abs(x) - 42, y - 26, -y - 32)) / 12))
    z += far * (1.4 * math.sin(x * 0.11 + 1.0) * math.sin(y * 0.09 + 0.4) + 0.8 * math.sin(x * 0.23 + y * 0.17))
    return z


def ground_height(x, y):
    if in_map(x, y):
        return TH if y >= L.TERRACE_Y else channel(x, y)
    return hills(x, y)


def grid(mb, x0, x1, y0, y1, step, zf, mat, uvf, keep=None):
    nx, ny = int(round((x1 - x0) / step)), int(round((y1 - y0) / step))
    verts = {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = x0 + i * step, y0 + j * step
            verts[i, j] = mb.bm.verts.new((x, y, zf(x, y)))
    mi = mb.mi(mat)
    for j in range(ny):
        for i in range(nx):
            if keep and not keep(x0 + (i + 0.5) * step, y0 + (j + 0.5) * step):
                continue
            vs = [verts[i, j], verts[i + 1, j], verts[i + 1, j + 1], verts[i, j + 1]]
            f = mb.bm.faces.new(vs)
            f.material_index = mi
            f.smooth = True
            for lp in f.loops:
                lp[mb.uv].uv = uvf(lp.vert.co.x, lp.vert.co.y)
    loose = [v for v in mb.bm.verts if not v.link_faces]
    bmesh.ops.delete(mb.bm, geom=loose, context="VERTS")


def build_terrain():
    W, H = L.MAP_X1 - L.MAP_X0, L.MAP_Y1 - L.MAP_Y0

    def map_uv(x, y):
        return ((x - L.MAP_X0) / W, (y - L.MAP_Y0) / H)

    mb = MB("Ground-col")
    grid(mb, L.MAP_X0, L.MAP_X1, L.MAP_Y0, L.TERRACE_Y, 0.5, channel, "ground_map", map_uv)
    mb.obj("Terrain")

    mb = MB("Terrace-col")
    grid(mb, L.MAP_X0, L.MAP_X1, L.TERRACE_Y, L.MAP_Y1, 1.0, lambda x, y: TH, "ground_map", map_uv)
    mb.obj("Terrain")

    # countryside around the map (skirted 1 m under the map edge)
    mb = MB("Countryside")

    def keep(x, y):
        return not (L.MAP_X0 + 1 < x < L.MAP_X1 - 1 and L.MAP_Y0 + 1 < y < L.MAP_Y1 - 1)

    def zf(x, y):
        z = hills(x, y)
        if L.MAP_X0 - 0.01 <= x <= L.MAP_X1 + 0.01 and L.MAP_Y0 - 0.01 <= y <= L.MAP_Y1 + 0.01:
            z = ground_height(x, y) - 0.04
        return z

    grid(mb, -96, 96, -76, 112, 2.0, zf, "grass_tile", lambda x, y: (x / 2, y / 2), keep)
    mb.obj("Terrain")

    # water: one sheet; the terrain hides it everywhere except in the channel
    mb = MB("Water")
    mb.face([(-96, -15, L.WATER_Z), (96, -15, L.WATER_Z), (96, -4, L.WATER_Z), (-96, -4, L.WATER_Z)],
            "water", uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    mb.obj("Terrain")

    # retaining wall of the terrace + stone cap, split for the stairs
    mb = MB("TerraceWall")
    sx0, sx1 = L.STAIRS["x0"], L.STAIRS["x1"]
    for a, b in ((L.MAP_X0, sx0), (sx1, L.MAP_X1)):
        mb.box(a, L.TERRACE_Y - 0.35, -0.3, b, L.TERRACE_Y + 0.01, TH, "stone_wall", skip=("bottom",))
        mb.box(a, L.TERRACE_Y - 0.45, TH, b, L.TERRACE_Y + 0.25, TH + 0.14, "stone_light", skip=("bottom",))
        collider("TerraceWall", a, L.TERRACE_Y - 0.4, -1, b, L.TERRACE_Y + 0.5, TH + 1.2)
    mb.obj("Terrain")

    # stairs: visual steps + a smooth ramp collider
    mb = MB("Stairs")
    n = L.STAIRS["steps"]
    rise = TH / n
    for i in range(n):
        y0 = L.STAIRS_Y0 + i * L.STAIR_RUN
        mb.box(sx0, y0, -0.2, sx1, L.TERRACE_Y + 0.02, (i + 1) * rise, "stone_light", skip=("bottom",))
    # cheek walls
    for xa, xb in ((sx0 - 0.3, sx0), (sx1, sx1 + 0.3)):
        mb.box(xa, L.STAIRS_Y0 - 0.1, -0.2, xb, L.TERRACE_Y, 0.35, "stone_wall", skip=("bottom",))
        for i in range(n):
            y0 = L.STAIRS_Y0 + i * L.STAIR_RUN
            mb.box(xa, y0, 0.35, xb, y0 + L.STAIR_RUN, (i + 1) * rise + 0.25, "stone_wall", skip=("bottom",))
    mb.obj("Terrain")
    ramp = MB("StairsRamp-convcolonly")
    y0, y1 = L.STAIRS_Y0 - 0.05, L.TERRACE_Y + 0.3
    pts = [(sx0, y0, 0), (sx1, y0, 0), (sx1, L.TERRACE_Y, TH), (sx0, L.TERRACE_Y, TH)]
    ramp.face(pts, "dark")
    ramp.face([(sx0, y0, -0.3), (sx0, y1, -0.3), (sx1, y1, -0.3), (sx1, y0, -0.3)], "dark")
    ramp.face([(sx0, L.TERRACE_Y, TH), (sx1, L.TERRACE_Y, TH), (sx1, y1, TH), (sx0, y1, TH)], "dark")
    o = ramp.obj("Collision")
    o.display_type = "WIRE"
    for xa, xb in ((sx0 - 0.3, sx0), (sx1, sx1 + 0.3)):
        collider("StairCheek", xa, L.STAIRS_Y0 - 0.1, -1, xb, L.TERRACE_Y, TH + 0.4)

    # stream blockers: convex boxes following the channel, open at the bridge
    x = L.MAP_X0
    while x < L.MAP_X1:
        xa, xb = x, x + 1.0
        x = xb
        if xb > -1.75 and xa < 1.75:
            xa, xb = (xa, -1.75) if xa < -1.75 else ((1.75, xb) if xb > 1.75 else (None, None))
            if xa is None or xb - xa < 0.05:
                continue
        xm = (xa + xb) / 2
        ang = math.atan2(L.stream_y(xb) - L.stream_y(xa), xb - xa)
        seg = (xb - xa) / math.cos(ang) + 0.12
        M = TRS((xm, L.stream_y(xm), 0), ang)
        collider(cname("Stream"), -seg / 2, -1.95, -1.5, seg / 2, 1.95, 2.0, M=M)

    # map bounds
    x0, x1 = L.PLAY_X
    y0, y1 = L.PLAY_Y
    collider("BoundsW", x0 - 1, y0 - 2, -3, x0, y1 + 2, 8)
    collider("BoundsE", x1, y0 - 2, -3, x1 + 1, y1 + 2, 8)
    collider("BoundsS", x0 - 2, y0 - 1, -3, x1 + 2, y0, 8)
    collider("BoundsN", x0 - 2, y1, -3, x1 + 2, y1 + 1, 8)


# =================================================================== railings & fences
def fence(mb, pts, z, h=0.9, post_step=1.3, col=True):
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        a, b = Vector((ax, ay, 0)), Vector((bx, by, 0))
        ln = (b - a).length
        n = max(1, int(math.ceil(ln / post_step)))
        for i in range(n + 1):
            p = a + (b - a) * (i / n)
            mb.box(p.x - 0.07, p.y - 0.07, z - 0.1, p.x + 0.07, p.y + 0.07, z + h, "timber")
        for hz in (z + h * 0.45, z + h * 0.85):
            mb.beam((ax, ay, hz), (bx, by, hz), 0.06, 0.1, "planks")
        if col:
            ang = math.atan2(by - ay, bx - ax)
            M = TRS(((ax + bx) / 2, (ay + by) / 2, 0), ang)
            collider(cname("Fence"), -ln / 2 - 0.1, -0.12, z - 1, ln / 2 + 0.1, 0.12, z + 1.4, M=M)


def build_fences():
    mb = MB("Railing")
    y = L.TERRACE_Y + 0.08
    fence(mb, [(-L.PLAY_X[1] - 1, y), (L.STAIRS["x0"] - 0.35, y)], TH + 0.1)
    fence(mb, [(L.STAIRS["x1"] + 0.35, y), (L.PLAY_X[1] + 1, y)], TH + 0.1)
    mb.obj("Props")

    f = L.FARM
    mb = MB("FarmFence")
    gate0, gate1 = -16.95, -15.45
    fence(mb, [(f["x1"], gate1), (f["x1"], f["y1"]), (f["x0"], f["y1"]), (f["x0"], f["y0"]),
               (f["x1"], f["y0"]), (f["x1"], gate0)], 0.0, 0.85, 1.25)
    # gate posts
    for gy in (gate0, gate1):
        mb.box(f["x1"] - 0.1, gy - 0.1, -0.1, f["x1"] + 0.1, gy + 0.1, 1.25, "timber")
    mb.obj("Props")


# =================================================================== houses
def wall_matrix(c, r, n):
    M = Matrix((Vector(r), -Vector(n), UP)).transposed().to_4x4()
    M.translation = Vector(c)
    return M


def window(mb, M, u, z, flowers=False, size=0.8):
    s = size / 2
    q = [M @ Vector(p) for p in ((u - s, -0.04, z - s), (u + s, -0.04, z - s), (u + s, -0.04, z + s), (u - s, -0.04, z + s))]
    mb.face(q, "window", uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    mb.box(u - s - 0.1, -0.15, z - s - 0.09, u + s + 0.1, 0.01, z - s, "timber", M=M)
    mb.box(u - s - 0.06, -0.08, z + s, u + s + 0.06, 0.01, z + s + 0.09, "timber", M=M)
    for a in (u - s - 0.07, u + s):
        mb.box(a, -0.08, z - s, a + 0.07, 0.01, z + s, "timber", M=M)
    if flowers:
        mb.box(u - s - 0.04, -0.36, z - s - 0.36, u + s + 0.04, -0.02, z - s - 0.1, "planks", M=M,
               mats={"top": "flowerbed"})


def gable_roof(mb, x0, x1, y0, y1, h, mat, pitch=38, eave=0.45, over=0.35, th=0.16):
    tp = math.tan(math.radians(pitch))
    yc = (y0 + y1) / 2
    half = (y1 - y0) / 2
    zr = h + half * tp
    ze = h - eave * tp
    xa, xb = x0 - over, x1 + over
    slope_len = (half + eave) / math.cos(math.radians(pitch))
    for side in (-1, 1):
        ye = yc + side * (half + eave)
        # top surface (roof tiles), CCW seen from above/outside
        top = [(xa, ye, ze + th), (xb, ye, ze + th), (xb, yc, zr + th), (xa, yc, zr + th)]
        if side == 1:
            top = [top[1], top[0], top[3], top[2]]
        uvs = [(p[0] / 2, 0 if abs(p[1] - ye) < 1e-6 else slope_len / 2) for p in top]
        mb.face(top, mat, uvs=uvs)
        bot = [(xa, ye, ze), (xa, yc, zr), (xb, yc, zr), (xb, ye, ze)]
        if side == 1:
            bot = [bot[0], bot[3], bot[2], bot[1]]
        mb.face(bot, "planks")
        fas = [(xa, ye, ze), (xb, ye, ze), (xb, ye, ze + th), (xa, ye, ze + th)]
        if side == 1:
            fas = [fas[1], fas[0], fas[3], fas[2]]
        mb.face(fas, "timber")
        for xx, s2 in ((xa, -1), (xb, 1)):
            tri = [(xx, ye, ze), (xx, ye, ze + th), (xx, yc, zr + th), (xx, yc, zr)]
            if (s2 * side) < 0:
                tri.reverse()
            mb.face(tri, "timber")
    mb.box(xa - 0.05, yc - 0.14, zr + th - 0.04, xb + 0.05, yc + 0.14, zr + th + 0.12, "timber")
    # gable walls
    for xx, s in ((x0, -1), (x1, 1)):
        tri = [(xx, y0, h), (xx, y1, h), (xx, yc, zr)]
        if s < 0:
            tri = [tri[1], tri[0], tri[2]]
        mb.face(tri, "plaster")
        mb.beam((xx + s * 0.03, yc, h), (xx + s * 0.03, yc, zr - 0.05), 0.12, 0.08, "timber")
    return zr + th


def build_house(H):
    mb = MB(H["name"])
    cx, cy, w, d, h = H["x"], H["y"], H["w"], H["d"], H["h"]
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2
    fh = 0.35
    two = H["floors"] == 2
    mid = fh + (h - fh) / 2 if two else None
    mb.box(x0 - 0.15, y0 - 0.15, -0.3, x1 + 0.15, y1 + 0.15, fh, "stone_wall", skip=("bottom",))
    mb.box(x0, y0, fh, x1, y1, h, "plaster", skip=("top", "bottom"))
    t = 0.18
    for px in (x0, x1):
        for py in (y0, y1):
            mb.box(px - t / 2, py - t / 2, fh, px + t / 2, py + t / 2, h, "timber")

    walls = [  # centre, right, outward normal, half width
        ((cx, y0, 0), (1, 0, 0), (0, -1, 0), w / 2, "south"),
        ((x1, cy, 0), (0, 1, 0), (1, 0, 0), d / 2, "east"),
        ((cx, y1, 0), (-1, 0, 0), (0, 1, 0), w / 2, "north"),
        ((x0, cy, 0), (0, -1, 0), (-1, 0, 0), d / 2, "west"),
    ]
    door_u = H["door"]
    door_top = (mid - 0.02) if two else fh + 1.95
    levels = [fh, h - t] + ([mid] if two else [])
    for c, r, n, hw, side in walls:
        M = wall_matrix(c, r, n)
        for z in levels:
            if side == "south" and z == fh:
                mb.box(-hw, -0.05, z, door_u - 0.62, 0.01, z + t, "timber", M=M)
                mb.box(door_u + 0.62, -0.05, z, hw, 0.01, z + t, "timber", M=M)
            else:
                mb.box(-hw, -0.05, z, hw, 0.01, z + t, "timber", M=M)
        if side == "south":
            # door with frame and a stone step
            q = [M @ Vector(p) for p in ((door_u - 0.5, -0.05, fh), (door_u + 0.5, -0.05, fh),
                                          (door_u + 0.5, -0.05, door_top), (door_u - 0.5, -0.05, door_top))]
            mb.face(q, "door", uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
            for a in (door_u - 0.62, door_u + 0.5):
                mb.box(a, -0.09, fh, a + 0.12, 0.01, door_top + 0.1, "timber", M=M)
            mb.box(door_u - 0.66, -0.1, door_top, door_u + 0.66, 0.01, door_top + 0.14, "timber", M=M)
            mb.box(door_u - 0.7, -0.6, -0.1, door_u + 0.7, -0.1, fh * 0.5, "stone_light", M=M)
            # ground floor windows
            gz = fh + 1.15
            cands = [-hw + 0.95, hw - 0.95] + ([-hw / 3, hw / 3] if hw > 3 else [])
            for u in cands:
                if abs(u - door_u) > 1.25:
                    window(mb, M, u, gz, flowers=rng.random() < 0.75)
            if two:
                nwin = max(2, int((2 * hw - 0.6) // 1.7))
                for k in range(nwin):
                    u = -hw + (k + 0.5) * (2 * hw / nwin)
                    window(mb, M, u, mid + (h - mid) * 0.52, size=0.72)
                # braces on the upper floor
                for s in (-1, 1):
                    a = M @ Vector((s * (hw - 0.12), -0.03, mid + t))
                    b = M @ Vector((s * (hw - 0.75), -0.03, h - t))
                    mb.beam(a, b, 0.14, 0.04, "timber", up=Vector(n))
            # vertical posts between ground-floor openings
            for u in (-hw / 2 - 0.15, hw / 2 + 0.15):
                if abs(u - door_u) > 0.95:
                    mb.box(u - 0.08, -0.05, fh, u + 0.08, 0.01, h, "timber", M=M)
        elif side in ("east", "west"):
            window(mb, M, 0, fh + 1.15, flowers=False, size=0.7)
            if two:
                window(mb, M, 0, mid + (h - mid) * 0.52, size=0.7)
        else:
            window(mb, M, -hw / 2, fh + 1.15, size=0.7)
    top = gable_roof(mb, x0, x1, y0, y1, h, H["roof"])
    # chimney
    chx, chy = x1 - 1.0, cy + d * 0.18
    mb.box(chx - 0.3, chy - 0.3, h - 0.2, chx + 0.3, chy + 0.3, top + 0.5, "stone_wall")
    mb.box(chx - 0.36, chy - 0.36, top + 0.5, chx + 0.36, chy + 0.36, top + 0.64, "stone_light")
    marker(f"Marker_Smoke_{H['name']}", (chx, chy, top + 0.7))
    marker(f"Marker_Door_{H['name']}", (cx + door_u, y0 - 1.1, 0))
    mb.obj("Buildings")
    collider(H["name"], x0 - 0.2, y0 - 0.65, -1, x1 + 0.2, y1 + 0.2, h + 1)
    return x0, x1, y0, y1


def build_inn_extras():
    H = next(h for h in L.HOUSES if h["name"] == "Inn")
    mb = MB("InnSign")
    x = H["x"] + H["door"] + 1.35
    y0 = H["y"] - H["d"] / 2
    z = 2.75
    mb.box(x - 0.05, y0 - 0.9, z, x + 0.05, y0, z + 0.08, "iron")
    mb.box(x - 0.04, y0 - 0.86, z - 0.62, x + 0.04, y0 - 0.12, z - 0.04, "planks")
    mb.prim(uvsphere(0.12, 8, 6, TRS((x - 0.06, y0 - 0.49, z - 0.33), s=(0.4, 1, 1))), "gold")
    mb.obj("Props")


# =================================================================== windmill
def build_windmill():
    cx, cy = L.WINDMILL
    mb = MB("Windmill")
    r0, r1, hh = 2.3, 1.55, 6.0
    rot = math.pi / 8 - math.pi / 2  # put a flat face towards the camera (south)
    mb.prim(cone(r0 + 0.25, r0 + 0.25, 0.5, 8, TRS((cx, cy, TH - 0.3), rot)), "stone_wall", uv="cyl")
    mb.prim(cone(r0, r1, hh, 8, TRS((cx, cy, TH + 0.2), rot)), "plaster", uv="cyl")
    mb.prim(cone(r1 + 0.18, r1 + 0.18, 0.3, 8, TRS((cx, cy, TH + 0.2 + hh), rot)), "timber", uv="cyl")
    mb.prim(cone(r1 + 0.35, 0.05, 2.3, 8, TRS((cx, cy, TH + 0.5 + hh), rot)), "roof_red", uv="cyl")

    def face_y(z):
        rz = r0 + (r1 - r0) * ((z - TH - 0.2) / hh)
        return cy - rz * math.cos(math.pi / 8)

    # door and windows following the tapered face
    def on_face(u0, u1, z0, z1, mat, off=0.04, uvs=None):
        pts = [(cx + u0, face_y(z0) - off, z0), (cx + u1, face_y(z0) - off, z0),
               (cx + u1, face_y(z1) - off, z1), (cx + u0, face_y(z1) - off, z1)]
        mb.face(pts, mat, uvs=uvs or [(0, 0), (1, 0), (1, 1), (0, 1)])

    on_face(-0.5, 0.5, TH + 0.2, TH + 2.2, "door")
    on_face(-0.62, 0.62, TH + 2.2, TH + 2.36, "timber", 0.07)
    on_face(-0.35, 0.35, TH + 3.4, TH + 4.1, "window")
    on_face(-0.45, 0.45, TH + 3.28, TH + 3.4, "timber", 0.1)
    # balcony / gallery ring
    mb.prim(cone(r0 + 0.1, r0 + 0.1, 0.12, 8, TRS((cx, cy, TH + 2.8), rot)), "planks", uv="cyl")
    mb.obj("Buildings")
    collider_prism("Windmill", cx, cy, TH - 1, TH + 6, r0 + 0.2, 8)
    marker("Marker_Door_Windmill", (cx, face_y(TH) - 1.0, TH))

    # sails rotate in Godot around the object's local Y axis (Blender), hub at origin
    hub_z = TH + 5.25
    hub_y = face_y(hub_z) - 0.55
    sb = MB("WindmillSails")
    sb.prim(cone(0.28, 0.28, 0.7, 10, TRS((0, 0.3, 0), rx=math.pi / 2)), "timber", uv="cyl")
    sb.prim(cone(0.16, 0.06, 0.25, 8, TRS((0, -0.7, 0), rx=math.pi / 2)), "iron", uv="cyl")
    for k in range(4):
        a = k * math.pi / 2 + 0.3
        R = Matrix.Rotation(a, 4, "Y")
        sb.box(-0.07, -0.12, 0.2, 0.07, -0.02, 4.9, "timber", M=R)
        sb.box(0.07, -0.1, 1.0, 1.05, -0.06, 4.7, "sail", M=R, tile=(1, 2))
        for zz in (1.0, 2.0, 3.0, 4.0, 4.7):
            sb.box(0.07, -0.13, zz - 0.04, 1.05, -0.09, zz + 0.04, "timber", M=R)
        sb.box(0.98, -0.13, 1.0, 1.08, -0.09, 4.7, "timber", M=R)
    ob = sb.obj("Buildings")
    ob.location = (cx, hub_y, hub_z)


# =================================================================== bell tower
def pyramid(mb, cx, cy, z, half, h, mat):
    apex = (cx, cy, z + h)
    corners = [(cx - half, cy - half, z), (cx + half, cy - half, z),
               (cx + half, cy + half, z), (cx - half, cy + half, z)]
    slope = math.hypot(half, h)
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        mb.face([a, b, apex], mat, uvs=[(0, 0), (2 * half / 2, 0), (half / 2, slope / 2)])


def build_chapel():
    cx, cy = L.CHAPEL
    s = 1.8
    mb = MB("BellTower")
    z0 = TH
    mb.box(cx - s - 0.15, cy - s - 0.15, z0 - 0.3, cx + s + 0.15, cy + s + 0.15, z0 + 0.4, "stone_wall", skip=("bottom",))
    mb.box(cx - s, cy - s, z0 + 0.4, cx + s, cy + s, z0 + 6.0, "stone_light", skip=("bottom", "top"))
    mb.box(cx - s - 0.15, cy - s - 0.15, z0 + 6.0, cx + s + 0.15, cy + s + 0.15, z0 + 6.25, "stone_wall")
    # belfry pillars, bell, floor
    for px in (cx - s + 0.25, cx + s - 0.25):
        for py in (cy - s + 0.25, cy + s - 0.25):
            mb.box(px - 0.25, py - 0.25, z0 + 6.25, px + 0.25, py + 0.25, z0 + 8.2, "stone_light")
    mb.box(cx - s + 0.5, cy - s + 0.5, z0 + 6.2, cx + s - 0.5, cy + s - 0.5, z0 + 6.3, "dark")
    mb.box(cx - s - 0.15, cy - s - 0.15, z0 + 8.2, cx + s + 0.15, cy + s + 0.15, z0 + 8.45, "stone_wall")
    mb.box(cx - 0.05, cy - s + 0.3, z0 + 7.9, cx + 0.05, cy + s - 0.3, z0 + 8.05, "timber")
    mb.prim(cone(0.62, 0.3, 0.75, 14, TRS((cx, cy, z0 + 7.1))), "gold", uv="cyl", smooth=True)
    mb.prim(cone(0.3, 0.12, 0.18, 10, TRS((cx, cy, z0 + 7.85))), "gold", uv="cyl", smooth=True)
    pyramid(mb, cx, cy, z0 + 8.45, s + 0.35, 3.2, "roof_slate")
    mb.prim(cone(0.05, 0.05, 0.9, 6, TRS((cx, cy, z0 + 11.55))), "iron", uv="cyl")
    mb.box(cx - 0.3, cy - 0.04, z0 + 12.05, cx + 0.3, cy + 0.04, z0 + 12.13, "iron")
    # door, round-ish window, slit windows
    M = wall_matrix((cx, cy - s, 0), (1, 0, 0), (0, -1, 0))
    q = [M @ Vector(p) for p in ((-0.55, -0.05, z0 + 0.4), (0.55, -0.05, z0 + 0.4),
                                  (0.55, -0.05, z0 + 2.5), (-0.55, -0.05, z0 + 2.5))]
    mb.face(q, "door", uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    mb.box(-0.75, -0.14, z0 + 0.4, -0.55, 0.01, z0 + 2.7, "stone_wall", M=M)
    mb.box(0.55, -0.14, z0 + 0.4, 0.75, 0.01, z0 + 2.7, "stone_wall", M=M)
    mb.box(-0.75, -0.14, z0 + 2.5, 0.75, 0.01, z0 + 2.75, "stone_wall", M=M)
    window(mb, M, 0, z0 + 4.2, size=0.8)
    for c, r, n in (((cx + s, cy, 0), (0, 1, 0), (1, 0, 0)), ((cx - s, cy, 0), (0, -1, 0), (-1, 0, 0))):
        Mw = wall_matrix(c, r, n)
        q = [Mw @ Vector(p) for p in ((-0.2, -0.04, z0 + 3.4), (0.2, -0.04, z0 + 3.4),
                                       (0.2, -0.04, z0 + 4.6), (-0.2, -0.04, z0 + 4.6))]
        mb.face(q, "window", uvs=[(0.1, 0), (0.45, 0), (0.45, 1), (0.1, 1)])
    mb.obj("Buildings")
    collider("BellTower", cx - s - 0.2, cy - s - 0.2, TH - 1, cx + s + 0.2, cy + s + 0.2, TH + 9)
    marker("Marker_Door_BellTower", (cx, cy - s - 1.0, TH))
    marker("Marker_Bell", (cx, cy, z0 + 7.2))


# =================================================================== the old festival tree
def build_big_tree():
    tx, ty = L.TREE
    z = TH
    mb = MB("FestivalTree")
    mb.prim(cone(0.95, 0.55, 3.6, 12, TRS((tx, ty, z - 0.2))), "bark", uv="cyl", smooth=True)
    for k in range(6):  # roots
        a = k * math.pi / 3 + 0.4
        mb.prim(cone(0.32, 0.08, 1.7, 8, TRS((tx + math.cos(a) * 0.6, ty + math.sin(a) * 0.6, z + 0.25),
                                              rz=a, ry=math.radians(100))), "bark", uv="cyl", smooth=True)
    branches = []
    for k in range(5):  # main branches
        a = k * 2 * math.pi / 5 + 0.2
        tilt = math.radians(42 + 10 * (k % 2))
        ln = 2.6
        base = Vector((tx, ty, z + 2.8))
        mb.prim(cone(0.32, 0.12, ln, 8, TRS(base, rz=a + math.pi / 2, rx=tilt)), "bark", uv="cyl", smooth=True)
        d = Vector((math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)))
        branches.append(base + d * ln)
    blobs = [(Vector((tx, ty, z + 6.4)), 2.6)]
    for p in branches:
        blobs.append((p + Vector((0, 0, 0.6)), 2.0 + rng.random() * 0.4))
    for k in range(5):
        a = k * 2 * math.pi / 5 + 0.85
        blobs.append((Vector((tx + math.cos(a) * 2.2, ty + math.sin(a) * 2.2, z + 7.0)), 1.6))
    for c, r in blobs:
        mb.prim(ico(r, 2, TRS(c, rng.random() * 3, (1, 1, 0.78))), "leaves_gold", smooth=True)
    # low stone ring bench around the trunk
    ring_r0, ring_r1 = 1.75, 2.15
    seg = 20
    for i in range(seg):
        a0, a1 = i / seg * 2 * math.pi, (i + 1) / seg * 2 * math.pi
        p = lambda r, a, zz: (tx + math.cos(a) * r, ty + math.sin(a) * r, zz)
        mb.face([p(ring_r1, a0, z - 0.1), p(ring_r1, a1, z - 0.1), p(ring_r1, a1, z + 0.45), p(ring_r1, a0, z + 0.45)], "stone_light")
        mb.face([p(ring_r0, a1, z - 0.1), p(ring_r0, a0, z - 0.1), p(ring_r0, a0, z + 0.45), p(ring_r0, a1, z + 0.45)], "stone_light")
        mb.face([p(ring_r0, a0, z + 0.45), p(ring_r1, a0, z + 0.45), p(ring_r1, a1, z + 0.45), p(ring_r0, a1, z + 0.45)], "stone_smooth")
    mb.face([(tx + math.cos(a) * ring_r0, ty + math.sin(a) * ring_r0, z + 0.3) for a in
             [i / seg * 2 * math.pi for i in range(seg)]], "flowerbed")
    mb.obj("Buildings")
    collider_prism("FestivalTree", tx, ty, TH - 1, TH + 4, ring_r1 + 0.1, 12)

    # offering altar in front of the tree
    ab = MB("TreeAltar")
    ax, ay = tx, ty - ring_r1 - 0.75
    ab.box(ax - 0.6, ay - 0.3, z - 0.05, ax + 0.6, ay + 0.3, z + 0.75, "planks")
    ab.box(ax - 0.7, ay - 0.38, z + 0.75, ax + 0.7, ay + 0.38, z + 0.85, "timber")
    ab.prim(cone(0.32, 0.38, 0.12, 12, TRS((ax, ay, z + 0.85))), "stone_smooth", uv="cyl")
    ab.obj("Props")
    collider("TreeAltar", ax - 0.75, ay - 0.45, TH - 1, ax + 0.75, ay + 0.4, TH + 1.5)
    marker("Marker_Altar", (ax, ay - 1.0, z))
    marker("Marker_AltarTop", (ax, ay, z + 1.0))

    # paper lanterns hanging from the canopy (unlit until the ending)
    lb = MB("TreeLanterns")
    k = 0
    for i in range(10):
        a = i / 10 * 2 * math.pi + 0.3
        r = 2.4 + (i % 2) * 0.9
        x, y = tx + math.cos(a) * r, ty + math.sin(a) * r
        top = z + 5.2 - (i % 3) * 0.25
        zz = top - 0.9 - (i % 2) * 0.3
        lb.box(x - 0.012, y - 0.012, zz + 0.3, x + 0.012, y + 0.012, top, "dark")
        lb.prim(uvsphere(0.2, 10, 6, TRS((x, y, zz + 0.12), s=(1, 1, 1.3))), "lantern_paper", uv="cylfit", rep=2, smooth=True)
        lb.box(x - 0.1, y - 0.1, zz + 0.36, x + 0.1, y + 0.1, zz + 0.42, "timber")
        marker(f"Marker_TreeLantern_{k:02d}", (x, y, zz + 0.12))
        k += 1
    lb.obj("Props")


# =================================================================== trees
TREE_TEMPLATES = {}


def tree_mesh(kind, leaf, sub=2):
    key = (kind, leaf, sub)
    if key in TREE_TEMPLATES:
        return TREE_TEMPLATES[key]
    r = random.Random(sum(f"{kind}{leaf}{sub}".encode()))
    mb = MB(f"tree_{kind}_{leaf}_{sub}")
    if kind == "round":
        mb.prim(cone(0.28, 0.18, 2.6, 8, TRS((0, 0, -0.2))), "bark", uv="cyl", smooth=True)
        mb.prim(cone(0.1, 0.05, 1.0, 6, TRS((0, 0, 1.6), rx=0.8)), "bark", uv="cyl")
        for c, rad in (((0, 0, 3.3), 1.55), ((0.85, 0.3, 2.75), 1.15), ((-0.75, -0.35, 2.85), 1.15),
                       ((0.2, -0.65, 3.9), 1.0), ((-0.3, 0.55, 4.0), 1.0)):
            mb.prim(ico(rad, sub, TRS(c, r.random() * 3, (1, 1, 0.85))), leaf, smooth=True)
    elif kind == "tall":
        mb.prim(cone(0.24, 0.14, 2.2, 8, TRS((0, 0, -0.2))), "bark", uv="cyl", smooth=True)
        for c, rad in (((0, 0, 2.7), 1.15), ((0, 0.1, 3.9), 1.0), ((0.05, -0.05, 4.9), 0.75)):
            mb.prim(ico(rad, sub, TRS(c, r.random() * 3, (1, 1, 1.25))), leaf, smooth=True)
    else:  # conifer
        mb.prim(cone(0.22, 0.12, 1.4, 8, TRS((0, 0, -0.2))), "bark", uv="cyl")
        for zc, rad, hh in ((0.9, 1.6, 2.2), (2.2, 1.25, 2.0), (3.4, 0.85, 1.8)):
            mb.prim(cone(rad, 0.05, hh, 9, TRS((0, 0, zc), r.random())), leaf, uv="cyl", smooth=True)
    ob = mb.obj("Trees")
    me = ob.data
    bpy.data.objects.remove(ob)
    TREE_TEMPLATES[key] = me
    return me


def place_tree(name, me, x, y, s, rz, collection="Trees"):
    ob = bpy.data.objects.new(name, me)
    ob.location = (x, y, ground_height(x, y))
    ob.rotation_euler = (0, 0, rz)
    ob.scale = (s, s, s)
    coll(collection).objects.link(ob)
    return ob


def build_trees():
    for i, (x, y, s, leaf) in enumerate(L.TREES):
        kind = "tall" if i % 4 == 3 else "round"
        place_tree(f"Tree{i:02d}", tree_mesh(kind, leaf), x, y, s, rng.random() * 6.28)
        z = ground_height(x, y)
        collider(f"Tree{i:02d}", x - 0.35, y - 0.35, z - 1, x + 0.35, y + 0.35, z + 3)

    # countryside forest (no collision, outside the walkable area)
    placed = []
    leafs = ["leaves_orange", "leaves_red", "leaves_gold", "leaves_green", "leaves_orange", "leaves_gold"]
    attempts = 0
    while attempts < 9000 and len(placed) < 430:
        attempts += 1
        x, y = rng.uniform(-62, 62), rng.uniform(-50, 64)
        px0, px1 = L.PLAY_X
        py0, py1 = L.PLAY_Y
        if px0 - 1.2 < x < px1 + 1.2 and py0 - 1.2 < y < py1 + 1.5:
            continue
        if abs(y - L.stream_y(x)) < 3.6:
            continue
        if y < py0 and abs(x) < 13:          # keep the view from the camera clear
            continue
        if L.TERRACE_Y - 1.5 < y < L.TERRACE_Y + 1.0 and abs(x) < 42:
            continue
        sp = 3.4 if (abs(x) < 34 and -34 < y < 32) else 4.6
        if any((x - a) ** 2 + (y - b) ** 2 < sp * sp for a, b in placed):
            continue
        placed.append((x, y))
        kind = rng.choice(["round", "round", "tall", "conifer"])
        leaf = "leaves_green" if kind == "conifer" else rng.choice(leafs)
        s = rng.uniform(0.85, 1.35)
        place_tree(f"Forest{len(placed):03d}", tree_mesh(kind, leaf, 1), x, y, s, rng.random() * 6.28, "Forest")


# =================================================================== small props
def build_props():
    # ---------------- bridge
    yc = L.stream_y(0)
    span = 3.1
    mb = MB("BridgeDeck-col")
    n = 12
    bx0, bx1 = L.BRIDGE_X

    def arch(y):
        t = (y - yc) / span
        return 0.04 + 0.5 * (1 - t * t)

    for i in range(n):
        ya, yb = yc - span + 2 * span * i / n, yc - span + 2 * span * (i + 1) / n
        za, zb = arch(ya), arch(yb)
        mb.face([(bx0, ya, za), (bx1, ya, za), (bx1, yb, zb), (bx0, yb, zb)], "planks",
                uvs=[(bx0 / 2, ya / 2), (bx1 / 2, ya / 2), (bx1 / 2, yb / 2), (bx0 / 2, yb / 2)])
        mb.face([(bx0, ya, za - 0.18), (bx0, yb, zb - 0.18), (bx1, yb, zb - 0.18), (bx1, ya, za - 0.18)], "timber")
        for xx, s in ((bx0, -1), (bx1, 1)):
            q = [(xx, ya, za - 0.18), (xx, yb, zb - 0.18), (xx, yb, zb), (xx, ya, za)]
            if s > 0:
                q.reverse()
            mb.face(q, "timber")
    mb.face([(bx0, yc - span, arch(yc - span) - 0.18), (bx1, yc - span, arch(yc - span) - 0.18),
             (bx1, yc - span, arch(yc - span)), (bx0, yc - span, arch(yc - span))], "timber")
    mb.obj("Props")
    rb = MB("BridgeRails")
    for xx in (bx0 + 0.08, bx1 - 0.08):
        pts = []
        for i in range(7):
            y = yc - span + 2 * span * i / 6
            z = arch(y)
            rb.box(xx - 0.08, y - 0.08, z - 0.5, xx + 0.08, y + 0.08, z + 0.85, "timber")
            pts.append((xx, y, z + 0.82))
        for a, b in zip(pts[:-1], pts[1:]):
            rb.beam(a, b, 0.1, 0.1, "planks")
            rb.beam((a[0], a[1], a[2] - 0.38), (b[0], b[1], b[2] - 0.38), 0.06, 0.08, "planks")
        # piers
    for yy in (yc - 1.2, yc + 1.2):
        rb.box(bx0 + 0.1, yy - 0.18, L.BED_Z - 0.2, bx0 + 0.4, yy + 0.18, arch(yy) - 0.15, "stone_wall")
        rb.box(bx1 - 0.4, yy - 0.18, L.BED_Z - 0.2, bx1 - 0.1, yy + 0.18, arch(yy) - 0.15, "stone_wall")
    rb.obj("Props")
    for xa, xb in ((bx0 - 0.15, bx0 + 0.15), (bx1 - 0.15, bx1 + 0.15)):
        collider(cname("BridgeRail"), xa, yc - span - 0.1, -1.5, xb, yc + span + 0.1, 2.0)

    # ---------------- fountain
    cx, cy = L.FOUNTAIN
    fb = MB("Fountain")
    seg = 16
    r0, r1 = 1.8, 2.15
    p = lambda r, a, z: (cx + math.cos(a) * r, cy + math.sin(a) * r, z)
    for i in range(seg):
        a0, a1 = i / seg * 2 * math.pi, (i + 1) / seg * 2 * math.pi
        fb.face([p(r1, a0, -0.05), p(r1, a1, -0.05), p(r1, a1, 0.62), p(r1, a0, 0.62)], "stone_light")
        fb.face([p(r0, a1, 0.0), p(r0, a0, 0.0), p(r0, a0, 0.62), p(r0, a1, 0.62)], "stone_light")
        fb.face([p(r0 - 0.06, a0, 0.62), p(r1 + 0.06, a0, 0.62), p(r1 + 0.06, a1, 0.62), p(r0 - 0.06, a1, 0.62)], "stone_smooth")
    fb.face([p(r0, i / seg * 2 * math.pi, 0.05) for i in range(seg)], "stone_smooth")
    fb.prim(cone(0.34, 0.24, 1.35, 10, TRS((cx, cy, 0))), "stone_light", uv="cyl")
    fb.prim(cone(0.25, 0.95, 0.38, 14, TRS((cx, cy, 1.3))), "stone_light", uv="cyl")
    fb.prim(cone(0.12, 0.1, 0.42, 8, TRS((cx, cy, 1.62))), "stone_smooth", uv="cyl")
    fb.prim(uvsphere(0.16, 10, 6, TRS((cx, cy, 2.12))), "stone_smooth", uv="box", smooth=True)
    fb.obj("Props")
    wb = MB("WaterFountain")
    wb.face([p(r0, i / seg * 2 * math.pi, 0.45) for i in range(seg)], "water")
    wb.face([p(0.86, i / seg * 2 * math.pi, 1.62) for i in range(seg)], "water")
    wb.obj("Props")
    collider_prism("Fountain", cx, cy, -1, 1.2, r1 + 0.05, 16)
    marker("Marker_FountainSpout", (cx, cy, 2.2))
    marker("Marker_FountainBasin", (cx, cy, 0.5))

    # ---------------- well
    wx, wy = L.WELL
    wl = MB("Well")
    for i in range(12):
        a0, a1 = i / 12 * 2 * math.pi, (i + 1) / 12 * 2 * math.pi
        q = lambda r, a, z: (wx + math.cos(a) * r, wy + math.sin(a) * r, z)
        wl.face([q(0.85, a0, -0.1), q(0.85, a1, -0.1), q(0.85, a1, 0.8), q(0.85, a0, 0.8)], "stone_wall")
        wl.face([q(0.62, a1, -0.1), q(0.62, a0, -0.1), q(0.62, a0, 0.8), q(0.62, a1, 0.8)], "stone_wall")
        wl.face([q(0.6, a0, 0.8), q(0.88, a0, 0.8), q(0.88, a1, 0.8), q(0.6, a1, 0.8)], "stone_light")
    wl.face([(wx + math.cos(a) * 0.62, wy + math.sin(a) * 0.62, 0.35) for a in [i / 12 * 2 * math.pi for i in range(12)]], "dark")
    for sx in (-1, 1):
        wl.box(wx + sx * 0.78 - 0.07, wy - 0.07, 0.6, wx + sx * 0.78 + 0.07, wy + 0.07, 2.0, "timber")
    wl.beam((wx - 0.85, wy, 1.75), (wx + 0.85, wy, 1.75), 0.08, 0.08, "timber")
    gable_roof(wl, wx - 0.75, wx + 0.75, wy - 0.55, wy + 0.55, 1.95, "roof_red", pitch=40, eave=0.25, over=0.2, th=0.08)
    wl.prim(cone(0.15, 0.18, 0.25, 10, TRS((wx + 0.35, wy - 0.72, 0.8))), "planks", uv="cyl")
    wl.obj("Props")
    collider_prism("Well", wx, wy, -1, 2, 0.95, 10)
    marker("Marker_Well", (wx, wy - 1.4, 0))

    # ---------------- market stall
    sx, sy = L.STALL
    st = MB("MarketStall")
    w, d = 2.8, 1.5
    for px in (sx - w / 2, sx + w / 2):
        st.box(px - 0.07, sy - d / 2 - 0.07, 0, px + 0.07, sy - d / 2 + 0.07, 2.15, "timber")
        st.box(px - 0.07, sy + d / 2 - 0.07, 0, px + 0.07, sy + d / 2 + 0.07, 2.45, "timber")
    st.box(sx - w / 2, sy - d / 2, 0, sx + w / 2, sy - d / 2 + 0.55, 0.92, "planks")
    st.box(sx - w / 2 - 0.05, sy - d / 2 - 0.05, 0.92, sx + w / 2 + 0.05, sy - d / 2 + 0.6, 0.98, "timber")
    st.box(sx - w / 2, sy + d / 2 - 0.4, 0, sx + w / 2, sy + d / 2, 1.3, "planks")
    a_front, a_back = (sy - d / 2 - 0.45, 2.05), (sy + d / 2 + 0.1, 2.55)
    st.face([(sx - w / 2 - 0.2, a_front[0], a_front[1]), (sx + w / 2 + 0.2, a_front[0], a_front[1]),
             (sx + w / 2 + 0.2, a_back[0], a_back[1]), (sx - w / 2 - 0.2, a_back[0], a_back[1])], "awning",
            uvs=[(0, 0), (w + 0.4, 0), (w + 0.4, 1.8), (0, 1.8)])
    st.face([(sx - w / 2 - 0.2, a_front[0], a_front[1]), (sx - w / 2 - 0.2, a_back[0], a_back[1]),
             (sx + w / 2 + 0.2, a_back[0], a_back[1]), (sx + w / 2 + 0.2, a_front[0], a_front[1])], "awning",
            uvs=[(0, 0), (0, 1.8), (w + 0.4, 1.8), (w + 0.4, 0)])
    # scalloped valance
    nval = 9
    for i in range(nval):
        xa = sx - w / 2 - 0.2 + (w + 0.4) * i / nval
        xb = xa + (w + 0.4) / nval
        st.face([(xa, a_front[0], a_front[1]), ((xa + xb) / 2, a_front[0], a_front[1] - 0.28), (xb, a_front[0], a_front[1])],
                "awning", uvs=[(i % 2 * 0.5, 1), (i % 2 * 0.5 + 0.25, 0), (i % 2 * 0.5 + 0.5, 1)])
    for i in range(5):  # goods
        st.prim(uvsphere(0.17, 10, 6, TRS((sx - 1.0 + i * 0.5, sy - d / 2 + 0.28, 1.12), rng.random(), (1, 1, 0.72))),
                "pumpkin", uv="cylfit", rep=1, smooth=True)
    for i in range(7):
        st.prim(uvsphere(0.08, 8, 5, TRS((sx + 0.2 + (i % 4) * 0.18, sy + d / 2 - 0.2 + (i // 4) * 0.1, 1.38 + (i // 4) * 0.1))),
                "apple", smooth=True)
    st.obj("Props")
    collider("MarketStall", sx - w / 2 - 0.2, sy - d / 2 - 0.2, -1, sx + w / 2 + 0.2, sy + d / 2 + 0.2, 2.6)
    marker("Marker_Stall", (sx, sy - d / 2 - 1.0, 0))

    # ---------------- lamps
    lm = MB("Lamps")
    for i, (x, y) in enumerate(L.LAMPS):
        z = ground_height(x, y)
        lm.box(x - 0.16, y - 0.16, z - 0.1, x + 0.16, y + 0.16, z + 0.28, "stone_light")
        lm.prim(cone(0.06, 0.05, 2.35, 8, TRS((x, y, z + 0.28))), "iron", uv="cyl")
        lm.box(x - 0.16, y - 0.16, z + 2.6, x + 0.16, y + 0.16, z + 2.64, "iron")
        lm.box(x - 0.12, y - 0.12, z + 2.64, x + 0.12, y + 0.12, z + 2.98, "lamp_glass")
        for dx in (-0.13, 0.13):
            for dy in (-0.13, 0.13):
                lm.box(x + dx - 0.02, y + dy - 0.02, z + 2.62, x + dx + 0.02, y + dy + 0.02, z + 3.0, "iron")
        lm.face([(x - 0.18, y - 0.18, z + 3.0), (x + 0.18, y - 0.18, z + 3.0), (x, y, z + 3.25)], "iron")
        lm.face([(x + 0.18, y - 0.18, z + 3.0), (x + 0.18, y + 0.18, z + 3.0), (x, y, z + 3.25)], "iron")
        lm.face([(x + 0.18, y + 0.18, z + 3.0), (x - 0.18, y + 0.18, z + 3.0), (x, y, z + 3.25)], "iron")
        lm.face([(x - 0.18, y + 0.18, z + 3.0), (x - 0.18, y - 0.18, z + 3.0), (x, y, z + 3.25)], "iron")
        marker(f"Marker_Lamp_{i:02d}", (x, y, z + 2.8))
        collider(cname("Lamp"), x - 0.2, y - 0.2, z - 1, x + 0.2, y + 0.2, z + 3)
    lm.obj("Props")

    # ---------------- signposts
    sg = MB("Signs")
    for s in L.SIGNS:
        x, y = s["x"], s["y"]
        z = ground_height(x, y)
        sg.box(x - 0.07, y - 0.07, z - 0.1, x + 0.07, y + 0.07, z + 1.55, "timber")
        sg.box(x - 0.55, y - 0.12, z + 1.0, x + 0.55, y - 0.07, z + 1.45, "planks")
        sg.face([(x + 0.55, y - 0.12, z + 1.0), (x + 0.8, y - 0.12, z + 1.225), (x + 0.55, y - 0.12, z + 1.45)], "planks")
        sg.box(x - 0.6, y - 0.14, z + 1.45, x + 0.6, y - 0.05, z + 1.52, "timber")
        marker(f"Marker_Sign_{s['id']}", (x, y - 0.9, z))
        collider(cname("Sign"), x - 0.15, y - 0.2, z - 1, x + 0.15, y + 0.15, z + 2)
    sg.obj("Props")

    # ---------------- farm: pumpkins, leaves, haystacks, scarecrow
    f = L.FARM
    fm = MB("Pumpkins")
    yy = f["y0"] + 0.55
    while yy < f["y1"] - 0.4:
        xx = f["x0"] + 0.8
        while xx < f["x1"] - 0.6:
            if rng.random() < 0.62 and not (-13.2 < xx < -11.8 and -18.4 < yy < -16.8):
                r = rng.uniform(0.22, 0.42)
                px, py = xx + rng.uniform(-0.2, 0.2), yy + rng.uniform(-0.1, 0.1)
                fm.prim(uvsphere(r, 12, 7, TRS((px, py, r * 0.62), rng.random() * 6, (1, 1, 0.68))), "pumpkin",
                        uv="cylfit", rep=1, smooth=True)
                fm.prim(cone(0.05, 0.03, 0.14, 5, TRS((px, py, r * 1.2))), "timber", uv="cyl")
                for k in range(2):
                    a = rng.random() * 6.28
                    fm.prim(ico(0.24, 1, TRS((px + math.cos(a) * (r + 0.15), py + math.sin(a) * (r + 0.15), 0.06), a, (1, 0.7, 0.25))),
                            "leaves_green", smooth=True)
            xx += 1.05
        yy += 0.625 * 2
    fm.obj("Props")
    hs = MB("Haystacks")
    for (x, y, s) in ((-19.2, -16.6, 1.0), (-19.4, -18.9, 0.85), (-5.6, -19.6, 0.8)):
        hs.prim(cone(0.95 * s, 0.45 * s, 1.0 * s, 12, TRS((x, y, -0.05))), "hay", uv="cyl", smooth=True)
        hs.prim(ico(0.55 * s, 2, TRS((x, y, 0.95 * s), s=(1, 1, 0.75))), "hay", smooth=True)
        collider(cname("Hay"), x - 0.9 * s, y - 0.9 * s, -1, x + 0.9 * s, y + 0.9 * s, 1.5)
    hs.obj("Props")
    sc = MB("Scarecrow")
    x, y = -12.5, -17.6
    sc.box(x - 0.06, y - 0.06, -0.1, x + 0.06, y + 0.06, 1.9, "timber")
    sc.box(x - 0.85, y - 0.05, 1.35, x + 0.85, y + 0.05, 1.45, "timber")
    sc.box(x - 0.28, y - 0.15, 0.85, x + 0.28, y + 0.15, 1.5, "cloth_red", mats={"south": "cloth_red"})
    sc.box(x - 0.75, y - 0.1, 1.28, x - 0.28, y + 0.1, 1.48, "cloth_red")
    sc.box(x + 0.28, y - 0.1, 1.28, x + 0.75, y + 0.1, 1.48, "cloth_red")
    sc.box(x - 0.3, y - 0.16, 0.72, x + 0.3, y + 0.16, 0.88, "cloth_blue")
    sc.prim(ico(0.23, 2, TRS((x, y, 1.72))), "hay", smooth=True)
    sc.prim(cone(0.45, 0.45, 0.03, 14, TRS((x, y, 1.86))), "hay", uv="cyl")
    sc.prim(cone(0.26, 0.04, 0.34, 12, TRS((x, y, 1.88))), "hay", uv="cyl")
    sc.prim(cone(0.27, 0.27, 0.06, 12, TRS((x, y, 1.89))), "cloth_red", uv="cyl")
    sc.obj("Props")
    collider("Scarecrow", x - 0.3, y - 0.3, -1, x + 0.3, y + 0.3, 2)
    marker("Marker_Scarecrow", (x, y - 1.0, 0))

    # ---------------- barrels & crates
    br = MB("Barrels")
    spots = [(7.9, 2.8), (8.55, 3.15), (16.3, 3.1), (-6.5, 5.2), (-6.0, 4.6), (8.3, -17.3), (-7.2, -1.0),
             (15.6, -2.0), (-15.6, 3.2)]
    for (x, y) in spots:
        br.prim(cone(0.33, 0.33, 0.95, 12, TRS((x, y, 0))), "planks", uv="cyl", smooth=False)
        for zz in (0.18, 0.75):
            br.prim(cone(0.345, 0.345, 0.06, 12, TRS((x, y, zz))), "iron", uv="cyl")
        br.prim(cone(0.3, 0.3, 0.02, 12, TRS((x, y, 0.95))), "timber", uv="box")
        collider(cname("Barrel"), x - 0.38, y - 0.38, -1, x + 0.38, y + 0.38, 1.5)
    for (x, y, s, r) in ((-6.9, 6.3, 0.6, 0.2), (-7.0, 6.9, 0.45, 0.6), (16.4, 4.0, 0.6, 0.1),
                         (9.2, -17.1, 0.55, 0.4), (-8.0, -0.5, 0.55, 0.3)):
        M = TRS((x, y, 0), r)
        br.box(-s / 2, -s / 2, 0, s / 2, s / 2, s, "planks", M=M)
        br.box(-s / 2 - 0.02, -s / 2 - 0.02, s * 0.42, s / 2 + 0.02, s / 2 + 0.02, s * 0.55, "timber", M=M)
        collider(cname("Crate"), -s / 2 - 0.05, -s / 2 - 0.05, -1, s / 2 + 0.05, s / 2 + 0.05, s + 0.5, M=M)
    br.obj("Props")

    # ---------------- benches by the tree
    bn = MB("Benches")
    for (x, y, r) in ((-3.3, 15.9, -0.35), (3.3, 15.9, 0.35)):
        M = TRS((x, y, TH), r)
        bn.box(-0.75, -0.22, 0.42, 0.75, 0.22, 0.5, "planks", M=M)
        bn.box(-0.75, 0.16, 0.5, 0.75, 0.24, 0.95, "planks", M=M)
        for lx in (-0.6, 0.6):
            bn.box(lx - 0.05, -0.2, 0, lx + 0.05, 0.2, 0.42, "timber", M=M)
        collider(cname("Bench"), -0.8, -0.3, -1, 0.8, 0.3, 1.2, M=M)
    bn.obj("Props")

    # ---------------- bushes and rocks
    bs = MB("Bushes")
    leafs = ["leaves_green", "leaves_orange", "leaves_gold", "leaves_red"]
    bush_spots = []
    for H in L.HOUSES:
        bush_spots += [(H["x"] - H["w"] / 2 - 0.6, H["y"] + rng.uniform(-1, 1)),
                       (H["x"] + H["w"] / 2 + 0.6, H["y"] + rng.uniform(-1, 1)),
                       (H["x"] + rng.uniform(-2, 2), H["y"] + H["d"] / 2 + 0.6)]
    for k in range(26):
        x = rng.uniform(-22, 22)
        if abs(x) < 3.5:
            continue
        bush_spots.append((x, L.TERRACE_Y - 0.9))
    bush_spots += [(-22.5, 15.0), (22.4, 13.5), (-10.5, 19.5), (10.5, 20.8), (-22.6, -10.5), (22.5, -12.6),
                   (-3.2, -24.5), (3.4, -25.0), (-9.8, 12.2), (9.5, 12.4)]
    for (x, y) in bush_spots:
        if abs(y - L.stream_y(x)) < 3.0:
            continue
        z = ground_height(x, y)
        s = rng.uniform(0.55, 0.9)
        leaf = rng.choice(leafs)
        bs.prim(ico(s, 2, TRS((x, y, z + s * 0.45), rng.random() * 6, (1.25, 1.0, 0.8))), leaf, smooth=True)
        bs.prim(ico(s * 0.7, 1, TRS((x + s * 0.7, y + 0.1, z + s * 0.3), rng.random() * 6, (1.1, 1, 0.8))), leaf, smooth=True)
        collider(cname("Bush"), x - s, y - s * 0.8, z - 1, x + s * 1.1, y + s * 0.8, z + 1.2)
    bs.obj("Props")
    rk = MB("Rocks")
    for k in range(34):
        x = rng.uniform(-38, 38)
        if abs(x) < 3:
            continue
        side = rng.choice([-1, 1])
        y = L.stream_y(x) + side * rng.uniform(1.5, 2.3)
        s = rng.uniform(0.2, 0.45)
        rk.prim(ico(s, 1, TRS((x, y, channel(x, y) + s * 0.25), rng.random() * 6, (1.3, 1, 0.7))), "stone_smooth")
    rk.obj("Props")

    # ---------------- gameplay markers
    for i, (x, y) in enumerate(L.FLOWERS):
        marker(f"Marker_Flower_{i:02d}", (x, y, ground_height(x, y)))
    marker("Marker_PlayerStart", (*L.PLAYER_START, 0))


# =================================================================== scene setup / export
def setup_scene():
    sc = bpy.context.scene
    world = bpy.data.worlds.new("Sunset")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.95, 0.62, 0.38, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    sc.world = world
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.2
    sun.color = (1.0, 0.78, 0.55)
    sun.angle = math.radians(3)
    so = bpy.data.objects.new("Sun", sun)
    so.rotation_euler = (math.radians(62), 0, math.radians(-118))
    coll("Lighting").objects.link(so)
    cam = bpy.data.cameras.new("Camera")
    cam.lens = 70
    co = bpy.data.objects.new("Camera", cam)
    co.location = (0, -26, 18)
    co.rotation_euler = (math.radians(58), 0, 0)
    coll("Lighting").objects.link(co)
    sc.camera = co


def export():
    os.makedirs(os.path.dirname(OUT_GLTF), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    hidden = []
    for name in ("Lighting",):
        c = bpy.data.collections.get(name)
        if c:
            for o in c.objects:
                o.hide_set(True)
                hidden.append(o)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLTF,
        export_format="GLTF_SEPARATE",
        export_keep_originals=True,   # reference game/assets/textures/*.png directly
        export_apply=True,
        export_yup=True,
        export_lights=False,
        export_cameras=False,
        use_visible=True,
        export_extras=False,
        export_animations=False,
    )
    for o in hidden:
        o.hide_set(False)


def render_preview():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 16
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    sc.render.filepath = os.path.join(HERE, "preview.png")
    sc.view_settings.view_transform = "AgX"
    for i, (loc, rot) in enumerate([((0, -34, 24), (58, 0, 0)), ((-30, -26, 22), (60, 0, -40))]):
        sc.camera.location = loc
        sc.camera.rotation_euler = tuple(math.radians(a) for a in rot)
        sc.render.filepath = os.path.join(HERE, f"preview_{i}.png")
        bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_terrain()
    build_fences()
    for H in L.HOUSES:
        build_house(H)
    build_inn_extras()
    build_windmill()
    build_chapel()
    build_big_tree()
    build_trees()
    build_props()
    setup_scene()
    # textures stay external (game/assets/textures), stored as relative paths
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, relative_remap=True)
    export()
    n_obj = len(bpy.data.objects)
    n_tri = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"BUILD OK: {n_obj} objects, {n_tri} faces -> {OUT_GLTF}")
    if "--render" in ARGS:
        render_preview()


main()
