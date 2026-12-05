"""
Blender 建模脚本：精细版教学楼（主楼 + 钟楼、北楼），导出 glb 给 Godot 用。

用法（无界面运行）：
    blender -b --factory-startup --python build_school.py -- <glb 输出目录> [.blend 路径]
    例：blender -b --factory-startup --python build_school.py -- ../../models
输出：
    main_building.glb    主教学楼 + 中央钟楼 + 西侧疏散楼梯
    north_building.glb   北楼（特别教室楼）
    school_buildings.blend  Blender 源文件（默认存在本脚本旁边），可以直接打开继续改

坐标约定：脚本里所有尺寸都按 Godot 的坐标写（x 向右、y 向上、z 指向建筑正面），
生成顶点时转换成 Blender 坐标 (x, -z, y)；导出 glTF（+Y 向上）回到 Godot 又是同一套坐标。
材质按名字和 Godot 里 scripts/mats.gd 的材质对应，导入后会被替换成程序化着色器。
"""
import bpy
import math
import os
import random
import sys
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_DIR = os.path.abspath(ARGS[0]) if ARGS else os.path.abspath(".")
# .blend 源文件默认存在脚本旁边（tools/ 下有 .gdignore，Godot 不会去导入它）
BLEND_PATH = os.path.abspath(ARGS[1]) if len(ARGS) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "school_buildings.blend")

FH = 3.7          # 层高
INSET = 0.3       # 外墙厚（窗洞进深）
BALC = 1.35       # 阳台进深
SILL = 0.95       # 窗台高
HEAD = 3.0        # 窗顶高
PARAPET = 1.0     # 女儿墙高
SLAB = 0.3        # 楼板厚

# ---------------------------------------------------------------- 材质

def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _hex(h):
    return tuple(_lin(int(h[i:i + 2], 16)) for i in (0, 2, 4))


# 名字: (颜色, 粗糙度, 金属度, 自发光颜色, 不透明度)
MAT_DEFS = {
    "wall_cream": ("e9dfcb", 0.88, 0.0, None, 1.0),
    "wall_white": ("efece5", 0.88, 0.0, None, 1.0),
    "band": ("f5f2eb", 0.85, 0.0, None, 1.0),
    "plinth": ("8f8c86", 0.9, 0.0, None, 1.0),
    "concrete": ("aeaca6", 0.9, 0.0, None, 1.0),
    "slab": ("bdbab3", 0.9, 0.0, None, 1.0),
    "roof_concrete": ("a9a8a3", 0.9, 0.0, None, 1.0),
    "frame": ("b9bdc0", 0.35, 0.75, None, 1.0),
    "glass_clear": ("cfe0e8", 0.05, 0.0, None, 0.22),
    "sill_white": ("f2f0ea", 0.6, 0.0, None, 1.0),
    "curtain": ("e8e1d0", 0.95, 0.0, None, 1.0),
    "curtain_lit": ("e8e1d0", 0.95, 0.0, "fff0d8", 1.0),
    "room_wall": ("e6e1d6", 0.85, 0.0, None, 1.0),
    "room_wall_lit": ("e6e1d6", 0.85, 0.0, "fff6ea", 1.0),
    "room_ceiling": ("f2f2ef", 0.9, 0.0, None, 1.0),
    "room_ceiling_lit": ("f2f2ef", 0.9, 0.0, "ffffff", 1.0),
    "room_floor": ("b08a62", 0.6, 0.0, None, 1.0),
    "room_floor_lit": ("b08a62", 0.6, 0.0, "c9a27a", 1.0),
    "board_green": ("2f4d3c", 0.75, 0.0, None, 1.0),
    "desk_wood": ("c79a68", 0.6, 0.0, None, 1.0),
    "platform_wood": ("9a7350", 0.65, 0.0, None, 1.0),
    "locker_wood": ("c9a77c", 0.7, 0.0, None, 1.0),
    "locker_shadow": ("4a3d30", 0.9, 0.0, None, 1.0),
    "door_wood": ("a07a55", 0.6, 0.0, None, 1.0),
    "steel_gray": ("8a9096", 0.45, 0.6, None, 1.0),
    "steel_white": ("e4e5e2", 0.5, 0.3, None, 1.0),
    "door_steel": ("6f7f78", 0.45, 0.4, None, 1.0),
    "door": ("3d454c", 0.45, 0.5, None, 1.0),
    "ceiling_light": ("f4f6f8", 0.3, 0.0, "eef6ff", 1.0),
    "ceiling_light_off": ("dfe3e6", 0.3, 0.0, None, 1.0),
    "exit_sign": ("2fbf6a", 0.3, 0.0, "3cff8a", 1.0),
    "lamp_led": ("eef3f8", 0.3, 0.0, "e6f0ff", 1.0),
    "lamp_glass": ("fff3dc", 0.3, 0.0, "ffc47e", 1.0),
    "iron": ("1f2225", 0.45, 0.6, None, 1.0),
    "post_gray": ("8d9296", 0.45, 0.6, None, 1.0),
    "chainlink_silver": ("a7abae", 0.5, 0.7, None, 1.0),
    "bars": ("23272b", 0.5, 0.4, None, 1.0),
    "water_tank": ("d9dcda", 0.55, 0.0, None, 1.0),
    "ac_unit": ("e1e3e0", 0.5, 0.1, None, 1.0),
    "grille": ("3a3d40", 0.6, 0.4, None, 1.0),
    "partition": ("d6dad8", 0.5, 0.1, None, 1.0),
    "metal_roof": ("566a75", 0.45, 0.55, None, 1.0),
    "fire_red": ("c8322f", 0.4, 0.1, None, 1.0),
    "pipe_cover": ("d8d0c0", 0.7, 0.0, None, 1.0),
    "bronze": ("8c6a3c", 0.38, 0.85, None, 1.0),
}
MATS = {}


def material(name):
    if name in MATS:
        return MATS[name]
    col, rough, metal, emit, alpha = MAT_DEFS[name]
    m = bpy.data.materials.new(name)
    if hasattr(m, "use_nodes"):
        m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*_hex(col), 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*_hex(emit), 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.0
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        if hasattr(m, "blend_method"):
            m.blend_method = "BLEND"
    m.diffuse_color = (*_hex(col), alpha)
    MATS[name] = m
    return m


# ---------------------------------------------------------------- 网格构建器

class MB:
    """按 Godot 坐标收集多边形，最后生成一个带多材质、UV（单位：米）的 Blender 物体。"""

    def __init__(self):
        self.v = []
        self.f = []
        self.fm = []
        self.fs = []
        self.uv = []
        self.mats = []
        self.xf = Matrix.Identity(4)
        self.stack = []

    def push(self, m):
        self.stack.append(self.xf)
        self.xf = self.xf @ m

    def push_at(self, x, y, z, yaw=0.0):
        self.push(Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Y"))

    def pop(self):
        self.xf = self.stack.pop()

    def _mi(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def _uv_for(self, pts):
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        if n.length < 1e-9 and len(pts) > 3:
            n = (pts[2] - pts[0]).cross(pts[3] - pts[0])
        n = n.normalized() if n.length > 1e-9 else Vector((0, 1, 0))
        if abs(n.y) > 0.7:
            u, v = Vector((1, 0, 0)), Vector((0, 0, 1))
        else:
            u = Vector((n.z, 0, -n.x)).normalized()
            v = Vector((0, 1, 0))
        return [(p.dot(u), p.dot(v)) for p in pts]

    def face_w(self, name, world_pts, smooth=False, idx=None):
        """world_pts：已经是构建器根坐标的点，逆时针（从外侧看）"""
        if idx is None:
            base = len(self.v)
            self.v.extend(world_pts)
            idx = tuple(range(base, base + len(world_pts)))
        self.f.append(idx)
        self.fm.append(self._mi(name))
        self.fs.append(smooth)
        self.uv.extend(self._uv_for([self.v[i] for i in idx]))

    def poly(self, name, pts, hint=None):
        """局部坐标的凸多边形；给了 hint（期望朝外的法线）会自动纠正绕向"""
        w = [self.xf @ Vector(p) for p in pts]
        if hint is not None:
            n = (w[1] - w[0]).cross(w[2] - w[0])
            hw = self.xf.to_3x3() @ Vector(hint)
            if n.dot(hw) < 0:
                w.reverse()
        self.face_w(name, w)

    _BOX_FACES = [
        ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)),
        ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)),
        ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
        ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),
        ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
        ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)),
    ]

    def box(self, name, x0, x1, y0, y1, z0, z1, bottom=True):
        """轴对齐盒子，用范围给（局部坐标）"""
        lo = Vector((min(x0, x1), min(y0, y1), min(z0, z1)))
        hi = Vector((max(x0, x1), max(y0, y1), max(z0, z1)))
        if (hi - lo).length < 1e-6:
            return
        for k, fc in enumerate(self._BOX_FACES):
            if not bottom and k == 3:
                continue
            pts = [self.xf @ Vector((lo.x if a == 0 else hi.x, lo.y if b == 0 else hi.y, lo.z if c == 0 else hi.z)) for a, b, c in fc]
            self.face_w(name, pts)

    def boxc(self, name, c, s, bottom=True):
        self.box(name, c[0] - s[0] / 2, c[0] + s[0] / 2, c[1] - s[1] / 2, c[1] + s[1] / 2, c[2] - s[2] / 2, c[2] + s[2] / 2, bottom)

    def box_rot(self, name, c, s, yaw=0.0, pitch=0.0, roll=0.0):
        m = Matrix.Translation(c) @ Matrix.Rotation(yaw, 4, "Y") @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Z")
        self.push(m)
        self.boxc(name, (0, 0, 0), s)
        self.pop()

    def prism(self, name, profile_zy, x0, x1):
        """把 (z, y) 平面上的凸多边形沿 x 方向拉伸"""
        n = len(profile_zy)
        cz = sum(p[0] for p in profile_zy) / n
        cy = sum(p[1] for p in profile_zy) / n
        for i in range(n):
            a, b = profile_zy[i], profile_zy[(i + 1) % n]
            mz, my = (a[0] + b[0]) / 2 - cz, (a[1] + b[1]) / 2 - cy
            self.poly(name, [(x0, a[1], a[0]), (x1, a[1], a[0]), (x1, b[1], b[0]), (x0, b[1], b[0])], (0, my, mz))
        self.poly(name, [(x1, p[1], p[0]) for p in profile_zy], (1, 0, 0))
        self.poly(name, [(x0, p[1], p[0]) for p in profile_zy], (-1, 0, 0))

    def cyl(self, name, a, b, r0, r1=None, seg=12, caps=True, smooth=True):
        r1 = r0 if r1 is None else r1
        wa, wb = self.xf @ Vector(a), self.xf @ Vector(b)
        axis = wb - wa
        if axis.length < 1e-6:
            return
        d = axis.normalized()
        sc = self.xf.to_scale().x
        ref = Vector((0, 1, 0)) if abs(d.y) < 0.95 else Vector((1, 0, 0))
        e1 = d.cross(ref).normalized()
        e2 = d.cross(e1)
        base = len(self.v)
        for i in range(seg):
            ang = 2 * math.pi * i / seg
            off = e1 * math.cos(ang) + e2 * math.sin(ang)
            self.v.append(wa + off * r0 * sc)
            self.v.append(wb + off * r1 * sc)
        for i in range(seg):
            j = (i + 1) % seg
            # 从外侧看逆时针：a_i, a_j, b_j, b_i（e1×e2=d，角度增加方向即逆时针）
            self.face_w(name, None, smooth, idx=(base + 2 * i, base + 2 * j, base + 2 * j + 1, base + 2 * i + 1))
        if caps:
            top = [self.v[base + 2 * i + 1].copy() for i in range(seg)]
            bot = [self.v[base + 2 * i].copy() for i in reversed(range(seg))]
            self.face_w(name, top)
            self.face_w(name, bot)

    def grid(self, name, rows, smooth=True):
        """rows：二维点阵（局部坐标），按 行×列 给出；面朝向由点顺序决定"""
        base = len(self.v)
        nr, nc = len(rows), len(rows[0])
        for r in rows:
            for p in r:
                self.v.append(self.xf @ Vector(p))
        for i in range(nr - 1):
            for j in range(nc - 1):
                a = base + i * nc + j
                self.face_w(name, None, smooth, idx=(a, a + 1, a + nc + 1, a + nc))

    def build(self, obj_name, collection, bevel=0.0, segments=2):
        if not self.f:
            return None
        me = bpy.data.meshes.new(obj_name)
        me.from_pydata([(p.x, -p.z, p.y) for p in self.v], [], self.f)
        for name in self.mats:
            me.materials.append(material(name))
        me.polygons.foreach_set("material_index", self.fm)
        me.polygons.foreach_set("use_smooth", self.fs)
        uvl = me.uv_layers.new(name="UVMap")
        flat = []
        for u, v in self.uv:
            flat.extend((u, v))
        uvl.data.foreach_set("uv", flat)
        me.update()
        ob = bpy.data.objects.new(obj_name, me)
        collection.objects.link(ob)
        if bevel > 0:
            mod = ob.modifiers.new("Bevel", "BEVEL")
            mod.width = bevel
            mod.segments = segments
            mod.limit_method = "ANGLE"
            mod.angle_limit = math.radians(35)
            mod.use_clamp_overlap = True
        return ob


# ---------------------------------------------------------------- 窗户

def window(mb, rng, x0, x1, y0, y1, n, lit=False, curtains=True, sill=True, inner_board=True, open_chance=0.25):
    """一樘铝合金推拉窗（局部坐标：墙内表面 z=0，外表面 z=INSET，窗朝 +z）。
    外框 + 横档 + 上部固定气窗 + 下部双轨推拉扇（随机推开几扇）+ 月牙锁 + 外窗台 + 室内窗台板 + 窗帘"""
    fz0, fz1 = 0.07, 0.17                      # 外框进深范围
    w, h = x1 - x0, y1 - y0
    fw = 0.05
    mb.box("frame", x0, x1, y1 - fw, y1, fz0, fz1)
    mb.box("frame", x0, x1, y0, y0 + fw, fz0, fz1)
    mb.box("frame", x0, x0 + fw, y0, y1, fz0, fz1)
    mb.box("frame", x1 - fw, x1, y0, y1, fz0, fz1)
    ix0, ix1, iy0, iy1 = x0 + fw, x1 - fw, y0 + fw, y1 - fw
    ty = iy1
    if h > 1.6:
        ty = y1 - 0.55
        mb.box("frame", ix0, ix1, ty - 0.025, ty + 0.025, fz0, fz1)
        # 上部固定气窗
        pw = (ix1 - ix0) / n
        for i in range(n):
            px0, px1 = ix0 + pw * i, ix0 + pw * (i + 1)
            if i > 0:
                mb.box("frame", px0 - 0.018, px0 + 0.018, ty + 0.025, iy1, fz0 + 0.01, fz1 - 0.01)
            mb.box("glass_clear", px0, px1, ty + 0.025, iy1, 0.117, 0.123)
        ty -= 0.025
    # 下部推拉窗扇：偶数扇在外轨，奇数扇在内轨，相邻扇重叠 3cm
    sw = (ix1 - ix0) / n
    for i in range(n):
        track = 0.135 if i % 2 == 0 else 0.095
        sx0 = ix0 + sw * i - (0.015 if i > 0 else 0.0)
        sx1 = ix0 + sw * (i + 1) + (0.015 if i < n - 1 else 0.0)
        if i % 2 == 1 and rng.random() < open_chance:
            shift = -rng.uniform(0.2, 0.75) * sw     # 往旁边推开一段
            sx0 += shift
            sx1 += shift
        st, rt = 0.04, 0.045
        d0, d1 = track - 0.017, track + 0.017
        mb.box("frame", sx0, sx0 + st, iy0, ty, d0, d1)
        mb.box("frame", sx1 - st, sx1, iy0, ty, d0, d1)
        mb.box("frame", sx0, sx1, ty - rt, ty, d0, d1)
        mb.box("frame", sx0, sx1, iy0, iy0 + rt + 0.01, d0, d1)
        mb.box("glass_clear", sx0 + st, sx1 - st, iy0 + rt + 0.01, ty - rt, track - 0.003, track + 0.003)
        if i % 2 == 1:
            ly = iy0 + (ty - iy0) * 0.48
            mb.box("steel_gray", sx0 - 0.004, sx0 + 0.03, ly - 0.03, ly + 0.03, d0 - 0.012, d0)
    # 外窗台：带坡度、前沿下垂（滴水）
    if sill:
        mb.prism("band", [(fz1, y0), (fz1, y0 + 0.035), (INSET + 0.06, y0 + 0.008), (INSET + 0.06, y0)], x0 - 0.04, x1 + 0.04)
        mb.prism("band", [(INSET + 0.01, y0), (INSET + 0.06, y0), (INSET + 0.06, y0 - 0.045), (INSET + 0.01, y0 - 0.045)], x0 - 0.04, x1 + 0.04)
    # 室内窗台板
    if inner_board:
        mb.box("sill_white", x0 - 0.06, x1 + 0.06, y0 - 0.03, y0, -0.2, fz0)
    if curtains:
        _curtains(mb, rng, x0, x1, y0, y1, lit)


def _curtains(mb, rng, x0, x1, y0, y1, lit):
    mat = "curtain_lit" if lit else "curtain"
    mb.box("frame", x0 - 0.12, x1 + 0.12, y1 - 0.06, y1 - 0.03, -0.17, -0.11)
    half = (x1 - x0) / 2
    top, bottom = y1 - 0.07, y0 + 0.08
    for side in (0, 1):
        r = rng.random()
        if r < 0.15:
            continue
        cw = half * (rng.uniform(0.18, 0.32) if r < 0.75 else rng.uniform(0.6, 1.0))
        bunch = 1.0 - cw / half
        amp = 0.025 + 0.05 * bunch
        wl = 0.09 + 0.05 * (1 - bunch)
        nx = max(6, int(cw / 0.03))
        rows = []
        for yy, flare in ((top, 0.0), ((top + bottom) / 2, 0.3), (bottom, 1.0)):
            row = []
            for k in range(nx + 1):
                t = k / nx
                xx = (x0 + t * cw) if side == 0 else (x1 - t * cw)
                ph = t * cw / wl * 2 * math.pi
                zz = -0.14 + math.sin(ph) * amp * (1 + 0.35 * flare)
                row.append((xx + (flare * 0.03 * (1 if side == 0 else -1)) * t, yy, zz))
            rows.append(row if side == 1 else row)
        # 面朝房间外（+z）：左右两侧点序相反
        if side == 0:
            rows = [list(reversed(r)) for r in rows]
        mb.grid(mat, rows)


# ---------------------------------------------------------------- 立面

def facade(sh, win, det, rng, L, F, bay, wall, balcony, skip, lit_rooms, side_lit, curtains):
    """一侧立面（局部坐标：墙内表面 z=0，外表面 z=INSET，朝 +z）"""
    nb = max(1, round(L / bay))
    bw = L / nb
    H = F * FH
    pd = INSET + 0.18
    for b in range(nb):
        x0 = -L / 2 + b * bw
        x1 = x0 + bw
        if any(x1 > r[0] + 0.01 and x0 < r[1] - 0.01 for r in skip):
            continue
        p0 = 0.7 if b == 0 else 0.35
        p1 = 0.7 if b == nb - 1 else 0.35
        wx0, wx1 = x0 + p0, x1 - p1
        sh.box(wall, x0, x0 + p0, 0, H + PARAPET, 0, pd)
        sh.box(wall, x1 - p1, x1, 0, H + PARAPET, 0, pd)
        for f in range(F):
            y0 = f * FH
            lit = lit_rooms.get((f, b), False) if side_lit else False
            sh.box(wall, wx0, wx1, y0, y0 + SILL, 0, INSET)
            sh.box(wall, wx0, wx1, y0 + HEAD, y0 + FH, 0, INSET)
            # 一个开间两樘窗，中间一根窄窗间柱
            mid = (wx0 + wx1) / 2
            sh.box(wall, mid - 0.12, mid + 0.12, y0 + SILL, y0 + HEAD, 0.05, INSET)
            window(win, rng, wx0, mid - 0.12, y0 + SILL, y0 + HEAD, 2, lit, curtains)
            window(win, rng, mid + 0.12, wx1, y0 + SILL, y0 + HEAD, 2, lit, curtains)
            if f >= 1:
                if balcony:
                    _balcony(sh, det, rng, x0, x1, y0, b > 0)
                else:
                    sh.box("band", x0, x1, y0 - 0.15, y0 + 0.15, 0, INSET + 0.22)
        # 檐口 + 女儿墙 + 压顶
        sh.box("band", x0, x1, H - 0.18, H + 0.18, 0, INSET + 0.3)
        sh.box(wall, wx0, wx1, H + 0.18, H + PARAPET, 0, INSET)
        sh.box("band", x0, x1, H + PARAPET, H + PARAPET + 0.1, -0.02, INSET + 0.24)
        # 雨水管：每隔三个开间一根
        if not balcony and b % 3 == 1:
            det.cyl("pipe_cover", (x0 + 0.1, 0, pd + 0.12), (x0 + 0.1, H + 0.1, pd + 0.12), 0.055, seg=10)
            for k in range(1, F + 1):
                det.box("steel_gray", x0 + 0.04, x0 + 0.16, k * FH - 0.9, k * FH - 0.86, pd, pd + 0.2)


def _balcony(sh, det, rng, x0, x1, y0, divider):
    depth = INSET + BALC
    sh.box("band", x0, x1, y0 - 0.28, y0, 0, depth)
    sh.box("band", x0, x1, y0, y0 + 0.95, depth - 0.15, depth)
    sh.box("band", x0, x1, y0 + 0.95, y0 + 1.0, depth - 0.19, depth + 0.03)
    # 金属扶手 + 小立柱
    det.cyl("steel_white", (x0, y0 + 1.1, depth - 0.08), (x1, y0 + 1.1, depth - 0.08), 0.022, seg=8, caps=False)
    n = max(1, int((x1 - x0) / 1.6))
    for i in range(n + 1):
        xx = x0 + (x1 - x0) * i / n
        det.cyl("steel_white", (xx, y0 + 1.0, depth - 0.08), (xx, y0 + 1.1, depth - 0.08), 0.012, seg=6)
    # 排水口
    det.cyl("pipe_cover", (x1 - 0.3, y0 + 0.05, depth - 0.02), (x1 - 0.3, y0 + 0.05, depth + 0.12), 0.035, seg=8)
    # 教室之间的隔板（磨砂板 + 边框）
    if divider:
        det.box("partition", x0 - 0.025, x0 + 0.025, y0 + 0.05, y0 + 1.95, INSET + 0.05, depth - 0.2)
        det.box("steel_white", x0 - 0.035, x0 + 0.035, y0 + 1.95, y0 + 2.0, INSET, depth - 0.18)
        det.box("steel_white", x0 - 0.035, x0 + 0.035, y0, y0 + 2.0, depth - 0.23, depth - 0.18)
    # 空调外机（随机放几台）
    if rng.random() < 0.3:
        ax = x1 - rng.uniform(1.0, 2.0)
        det.box("ac_unit", ax - 0.4, ax + 0.4, y0 + 0.02, y0 + 0.62, INSET + 0.2, INSET + 0.48)
        det.cyl("grille", (ax - 0.1, y0 + 0.32, INSET + 0.48), (ax - 0.1, y0 + 0.32, INSET + 0.49), 0.2, seg=20)
        det.cyl("pipe_cover", (ax + 0.3, y0 + 0.5, INSET + 0.04), (ax + 0.3, y0 + 2.3, INSET + 0.04), 0.04, seg=8)


# ---------------------------------------------------------------- 教室内部

def classroom(inn, rng, x0, x1, y0, z0, z1, lit):
    """一间教室的内部（建筑坐标）：x 范围、楼面高 y0、z 从走廊墙(z0) 到窗(z1)。黑板在西墙。"""
    sfx = "_lit" if lit else ""
    ceil = y0 + FH - SLAB
    inn.box("room_floor" + sfx, x0, x1, y0, y0 + 0.02, z0, z1)
    inn.box("room_ceiling" + sfx, x0, x1, ceil - 0.02, ceil, z0, z1)
    inn.box("room_wall" + sfx, x0, x0 + 0.08, y0, ceil, z0, z1)
    inn.box("room_wall" + sfx, x1 - 0.08, x1, y0, ceil, z0, z1)
    # 走廊墙：两扇推拉门 + 上方气窗
    zw = z0
    door_a, door_b = (x0 + 0.6, x0 + 1.5), (x1 - 1.5, x1 - 0.6)
    segs = [(x0, door_a[0]), (door_a[1], door_b[0]), (door_b[1], x1)]
    for sx0, sx1 in segs:
        inn.box("room_wall" + sfx, sx0, sx1, y0, y0 + 2.1, zw - 0.1, zw + 0.1)
    for d0, d1 in (door_a, door_b):
        inn.box("door_wood", d0, d1, y0, y0 + 2.0, zw - 0.03, zw + 0.03)
        inn.box("glass_clear", d0 + 0.15, d1 - 0.15, y0 + 1.2, y0 + 1.8, zw + 0.031, zw + 0.035)
        inn.box("room_wall" + sfx, d0, d1, y0 + 2.0, y0 + 2.1, zw - 0.1, zw + 0.1)
    inn.box("frame", x0, x1, y0 + 2.1, y0 + 2.15, zw - 0.1, zw + 0.1)
    inn.box("glass_clear", x0, x1, y0 + 2.15, y0 + 2.6, zw - 0.01, zw + 0.01)
    inn.box("room_wall" + sfx, x0, x1, y0 + 2.6, ceil, zw - 0.1, zw + 0.1)
    # 黑板 + 粉笔槽 + 讲台 + 讲桌
    bz0, bz1 = z0 + 1.6, z0 + 6.1
    inn.box("board_green", x0 + 0.08, x0 + 0.11, y0 + 0.9, y0 + 2.1, bz0, bz1)
    for a, b, c, d in ((y0 + 2.1, y0 + 2.15, bz0 - 0.05, bz1 + 0.05), (y0 + 0.85, y0 + 0.9, bz0 - 0.05, bz1 + 0.05)):
        inn.box("frame", x0 + 0.08, x0 + 0.13, a, b, c, d)
    inn.box("frame", x0 + 0.08, x0 + 0.13, y0 + 0.85, y0 + 2.15, bz0 - 0.05, bz0)
    inn.box("frame", x0 + 0.08, x0 + 0.13, y0 + 0.85, y0 + 2.15, bz1, bz1 + 0.05)
    inn.box("frame", x0 + 0.08, x0 + 0.2, y0 + 0.86, y0 + 0.9, bz0, bz1)
    inn.box("platform_wood", x0 + 0.08, x0 + 1.1, y0, y0 + 0.2, bz0 - 0.6, bz1 + 0.6)
    inn.box("desk_wood", x0 + 0.6, x0 + 1.0, y0 + 0.2, y0 + 1.15, (bz0 + bz1) / 2 - 0.6, (bz0 + bz1) / 2 + 0.6)
    inn.cyl("frame", (x0 + 0.09, y0 + 2.55, (bz0 + bz1) / 2), (x0 + 0.13, y0 + 2.55, (bz0 + bz1) / 2), 0.15, seg=16)
    # 课桌椅：5 排 × 5 列，面向黑板（-x），带一点随机错位
    for r in range(5):
        for c in range(5):
            xd = x0 + 2.3 + r * 1.12 + rng.uniform(-0.05, 0.05)
            zc = z1 - 1.1 - c * 1.18 + rng.uniform(-0.05, 0.05)
            if xd > x1 - 1.0:
                continue
            yaw = rng.uniform(-0.06, 0.06)
            inn.push_at(xd, y0, zc, yaw)
            inn.box("desk_wood", -0.23, 0.23, 0.69, 0.715, -0.33, 0.33)
            inn.box("steel_gray", -0.2, 0.2, 0.56, 0.69, -0.3, 0.3)
            for s in (-1, 1):
                inn.box("steel_gray", -0.2, 0.2, 0.0, 0.69, s * 0.3 - 0.012, s * 0.3 + 0.012)
            cx = 0.42 + rng.uniform(-0.04, 0.1)
            inn.box("desk_wood", cx - 0.19, cx + 0.19, 0.41, 0.44, -0.19, 0.19)
            inn.box("desk_wood", cx + 0.17, cx + 0.2, 0.55, 0.82, -0.18, 0.18)
            for s in (-1, 1):
                inn.box("steel_gray", cx - 0.18, cx + 0.18, 0.0, 0.41, s * 0.17 - 0.01, s * 0.17 + 0.01)
            inn.pop()
    # 日光灯：2 列 × 3 盏
    lmat = "ceiling_light" if lit else "ceiling_light_off"
    for lz in (z1 - 1.8, z0 + 2.2):
        for lx in (x0 + 1.8, (x0 + x1) / 2 + 0.4, x1 - 1.2):
            inn.box("steel_white", lx - 0.66, lx + 0.66, ceil - 0.08, ceil - 0.02, lz - 0.12, lz + 0.12)
            inn.box(lmat, lx - 0.62, lx + 0.62, ceil - 0.1, ceil - 0.08, lz - 0.08, lz + 0.08)
    # 教室后面的储物格
    inn.box("locker_wood", x1 - 0.5, x1 - 0.08, y0, y0 + 1.15, z0 + 0.4, z1 - 0.6)
    n = int((z1 - 1.0 - z0) / 0.36)
    for k in range(n + 1):
        zz = z0 + 0.4 + k * (z1 - 1.0 - z0) / n
        inn.box("locker_shadow", x1 - 0.505, x1 - 0.49, y0 + 0.05, y0 + 1.1, zz - 0.012, zz + 0.012)
    for yy in (y0 + 0.4, y0 + 0.78):
        inn.box("locker_shadow", x1 - 0.505, x1 - 0.49, yy - 0.012, yy + 0.012, z0 + 0.4, z1 - 0.6)


def corridor(inn, x0, x1, y0, z0, z1, lit):
    sfx = "_lit" if lit else ""
    ceil = y0 + FH - SLAB
    inn.box("room_floor" + sfx, x0, x1, y0, y0 + 0.02, z0, z1)
    inn.box("room_ceiling" + sfx, x0, x1, ceil - 0.02, ceil, z0, z1)
    lmat = "ceiling_light" if lit else "ceiling_light_off"
    lx = (x0 + x1) / 2
    inn.box("steel_white", lx - 0.66, lx + 0.66, ceil - 0.08, ceil - 0.02, (z0 + z1) / 2 - 0.12, (z0 + z1) / 2 + 0.12)
    inn.box(lmat, lx - 0.62, lx + 0.62, ceil - 0.1, ceil - 0.08, (z0 + z1) / 2 - 0.08, (z0 + z1) / 2 + 0.08)


# ---------------------------------------------------------------- 板楼

def block(col, name, cfg):
    rng = random.Random(cfg.get("seed", 1))
    L, D, F = cfg["L"], cfg["D"], cfg["floors"]
    bay = cfg.get("bay", 8.0)
    wall = cfg.get("wall", "wall_cream")
    H = F * FH
    sh, win, det, inn = MB(), MB(), MB(), MB()
    nb = max(1, round(L / bay))
    bw = L / nb
    zs, zn = D / 2 - INSET, -(D / 2 - INSET)
    zc = zn + 3.2                      # 走廊墙位置
    lit_p = cfg.get("lit", 0.55)
    lit_rooms = {(f, b): rng.random() < lit_p for f in range(F) for b in range(nb)}
    skip_front = cfg.get("skip_front", [])
    # 楼板（含屋顶板）、勒脚、两端山墙
    for f in range(1, F + 1):
        sh.box("slab", -L / 2 + 0.3, L / 2 - 0.3, f * FH - SLAB, f * FH, zn, zs)
    sh.box("plinth", -L / 2 - 0.06, L / 2 + 0.06, 0, 0.44, -D / 2 - 0.06, D / 2 + 0.06, bottom=False)
    # 室内（主楼前排是教室、后排是走廊；被钟楼挡住的开间不做）
    for f in range(F):
        y0 = f * FH
        for b in range(nb):
            x0 = -L / 2 + b * bw
            x1 = x0 + bw
            if any(x1 > r[0] + 0.01 and x0 < r[1] - 0.01 for r in skip_front):
                inn.box("room_wall", x0, x1, y0, y0 + FH - SLAB, zn + 0.1, zs - 0.1)
                continue
            lit = lit_rooms[(f, b)]
            classroom(inn, rng, x0 + 0.3 if b == 0 else x0, x1 - 0.3 if b == nb - 1 else x1, y0, zc + 0.1, zs, lit)
            corridor(inn, x0, x1, y0, zn, zc - 0.1, lit or rng.random() < 0.3)
    # 正面（南）
    sh.push(Matrix.Translation((0, 0, zs)))
    win.push(Matrix.Translation((0, 0, zs)))
    det.push(Matrix.Translation((0, 0, zs)))
    facade(sh, win, det, rng, L, F, bay, wall, cfg.get("balcony_front", False), skip_front, lit_rooms, True, True)
    sh.pop(); win.pop(); det.pop()
    # 背面（北，走廊）
    back = Matrix.Translation((0, 0, zn)) @ Matrix.Rotation(math.pi, 4, "Y")
    sh.push(back); win.push(back); det.push(back)
    facade(sh, win, det, rng, L, F, bay, wall, False, [], {}, False, False)
    sh.pop(); win.pop(); det.pop()
    # 两端山墙
    for sgn in (-1, 1):
        m = Matrix.Translation((sgn * L / 2, 0, 0)) @ Matrix.Rotation(sgn * math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -INSET))
        sh.push(m); win.push(m); det.push(m)
        door_side = sgn < 0 and cfg.get("fire_escape", False)
        _end_wall(sh, win, det, rng, D, F, wall, door_side)
        sh.pop(); win.pop(); det.pop()
    _roof(sh, det, rng, cfg, L, D, H, wall)
    objs = [
        sh.build(name + "_Shell", col, bevel=0.018),
        win.build(name + "_Windows", col),
        det.build(name + "_Details", col),
        inn.build(name + "_Interior", col),
    ]
    if cfg.get("fire_escape", False):
        fe = MB()
        _fire_escape(fe, -L / 2, F)
        objs.append(fe.build(name + "_FireEscape", col))
    return [o for o in objs if o]


def _end_wall(sh, win, det, rng, D, F, wall, door_side):
    """山墙（局部：墙内表面 z=0，外表面 z=INSET，x 方向是建筑进深）"""
    H = F * FH
    hw = D / 2
    if door_side:
        cx0, cx1 = 0.2, 1.3        # 疏散门那一列
    else:
        cx0, cx1 = -0.9, 0.9       # 窗那一列
    sh.box(wall, -hw, cx0, 0, H + PARAPET, 0, INSET)
    sh.box(wall, cx1, hw, 0, H + PARAPET, 0, INSET)
    for f in range(F):
        y0 = f * FH
        if door_side:
            sh.box(wall, cx0, cx1, y0 + 2.2, y0 + FH, 0, INSET)
            det.box("door_steel", cx0 + 0.04, cx1 - 0.04, y0, y0 + 2.18, 0.12, 0.17)
            det.box("frame", cx0, cx1, y0 + 2.18, y0 + 2.22, 0.1, INSET)
            det.box("steel_gray", cx1 - 0.25, cx1 - 0.12, y0 + 1.0, y0 + 1.06, 0.17, 0.22)
            det.box("exit_sign", (cx0 + cx1) / 2 - 0.2, (cx0 + cx1) / 2 + 0.2, y0 + 2.35, y0 + 2.55, INSET, INSET + 0.06)
        else:
            sh.box(wall, cx0, cx1, y0, y0 + SILL, 0, INSET)
            sh.box(wall, cx0, cx1, y0 + HEAD, y0 + FH, 0, INSET)
            window(win, rng, cx0, cx1, y0 + SILL, y0 + HEAD, 2, False, False)
        if f >= 1:
            sh.box("band", -hw, hw, y0 - 0.15, y0 + 0.15, 0, INSET + 0.12)
    sh.box("band", -hw - 0.15, hw + 0.15, H - 0.18, H + 0.18, 0, INSET + 0.15)
    sh.box("band", -hw, hw, H + PARAPET, H + PARAPET + 0.1, -0.02, INSET + 0.24)
    det.cyl("pipe_cover", (hw - 1.0, 0, INSET + 0.12), (hw - 1.0, H + 0.2, INSET + 0.12), 0.055, seg=10)


def _roof(sh, det, rng, cfg, L, D, H, wall):
    zs = D / 2 - INSET
    sh.box("roof_concrete", -L / 2 + 0.3, L / 2 - 0.3, H, H + 0.1, -zs, zs, bottom=False)
    if cfg.get("roof_fence", False):
        y = H + 0.1
        ix, iz = L / 2 - 0.55, D / 2 - 0.55
        for a, b in (((-ix, iz), (ix, iz)), ((-ix, -iz), (ix, -iz)), ((-ix, -iz), (-ix, iz)), ((ix, -iz), (ix, iz))):
            _fence(det, (a[0], y, a[1]), (b[0], y, b[1]), 2.6, 2.5, "post_gray", "chainlink_silver")
    # 楼梯间：门、小窗、百叶、门灯、雨檐
    px = cfg.get("penthouse_x", L / 2 - 8)
    pz0, pz1 = -2.9, 1.7
    sh.box(wall, px - 2.5, px + 2.5, H + 0.1, H + 3.2, pz0, pz1)
    sh.box("band", px - 2.7, px + 2.7, H + 3.2, H + 3.36, pz0 - 0.2, pz1 + 0.2)
    det.box("door_steel", px - 1.5, px - 0.5, H + 0.1, H + 2.2, pz1, pz1 + 0.04)
    det.box("frame", px - 1.56, px - 0.44, H + 2.2, H + 2.26, pz1, pz1 + 0.06)
    det.box("steel_gray", px - 0.68, px - 0.56, H + 1.1, H + 1.16, pz1 + 0.04, pz1 + 0.09)
    det.box("band", px - 1.8, px - 0.2, H + 2.42, H + 2.48, pz1, pz1 + 0.6)
    det.box("lamp_glass", px - 1.08, px - 0.92, H + 2.3, H + 2.4, pz1, pz1 + 0.1)
    det.box("glass_clear", px + 0.4, px + 1.6, H + 1.4, H + 2.2, pz1, pz1 + 0.02)
    det.box("frame", px + 0.36, px + 1.64, H + 1.36, H + 2.24, pz1 - 0.01, pz1 + 0.01)
    for k in range(6):
        det.box("frame", px + 2.5, px + 2.56, H + 1.5 + k * 0.12, H + 1.56 + k * 0.12, -1.0, 0.0)
    # 水箱（FRP 板拼的方形水箱 + 型钢底座 + 爬梯 + 检修口）
    if cfg.get("water_tank", True):
        tx = cfg.get("tank_x", -L / 2 + 6)
        for lx in (-1.15, 1.15):
            for lz in (-0.85, 0.85):
                det.box("iron", tx + lx - 0.06, tx + lx + 0.06, H + 0.1, H + 1.6, lz - 0.06, lz + 0.06)
        det.box("iron", tx - 1.35, tx + 1.35, H + 1.55, H + 1.65, -1.05, 1.05)
        det.box("water_tank", tx - 1.25, tx + 1.25, H + 1.65, H + 3.7, -0.95, 0.95)
        for k in range(1, 5):
            xx = tx - 1.25 + 2.5 * k / 5
            det.box("water_tank", xx - 0.03, xx + 0.03, H + 1.65, H + 3.7, -0.975, 0.975)
        for k in range(1, 4):
            yy = H + 1.65 + 2.05 * k / 4
            det.box("water_tank", tx - 1.275, tx + 1.275, yy - 0.03, yy + 0.03, -0.975, 0.975)
        det.cyl("water_tank", (tx + 0.5, H + 3.7, 0.2), (tx + 0.5, H + 3.82, 0.2), 0.3, seg=16)
        for s in (-0.2, 0.2):
            det.cyl("steel_gray", (tx - 1.32, H + 0.1, s), (tx - 1.32, H + 3.9, s), 0.02, seg=6)
        for k in range(12):
            yy = H + 0.4 + k * 0.3
            det.cyl("steel_gray", (tx - 1.32, yy, -0.2), (tx - 1.32, yy, 0.2), 0.012, seg=5, caps=False)
    # 屋顶空调主机
    for i in range(cfg.get("ac_units", 4)):
        ax = rng.uniform(-L * 0.38, L * 0.38)
        det.box("ac_unit", ax - 0.6, ax + 0.6, H + 0.1, H + 1.2, -zs + 0.8, -zs + 1.6)
        for fx in (-0.28, 0.28):
            det.cyl("grille", (ax + fx, H + 1.2, -zs + 1.2), (ax + fx, H + 1.22, -zs + 1.2), 0.24, seg=18)
    # 电视天线
    ax = cfg.get("antenna_x", 0.0)
    if ax is not None:
        det.cyl("steel_gray", (ax, H + 0.1, -3.0), (ax, H + 4.5, -3.0), 0.035, seg=8)
        for k in range(3):
            yy = H + 3.6 + k * 0.35
            det.cyl("steel_gray", (ax - 0.9, yy, -3.0), (ax + 0.9, yy, -3.0), 0.012, seg=5, caps=False)
            for e in range(7):
                ex = ax - 0.8 + e * 0.27
                det.cyl("steel_gray", (ex, yy, -3.3), (ex, yy, -2.7), 0.008, seg=4, caps=False)


def _fence(det, a, b, h, spacing, post, net):
    a, b = Vector(a), Vector(b)
    dv = b - a
    length = dv.length
    d = dv / length
    n = max(1, math.ceil(length / spacing))
    for i in range(n + 1):
        p = a + d * (length * i / n)
        det.cyl(post, tuple(p), tuple(p + Vector((0, h + 0.04, 0))), 0.035, seg=8)
    for yy, r in ((h, 0.026), (0.08, 0.02), (h * 0.5, 0.016)):
        det.cyl(post, tuple(a + Vector((0, yy, 0))), tuple(b + Vector((0, yy, 0))), r, seg=8, caps=False)
    yaw = math.atan2(-d.z, d.x)
    mid = (a + b) / 2 + Vector((0, h / 2 + 0.04, 0))
    det.push(Matrix.Translation(mid) @ Matrix.Rotation(yaw, 4, "Y"))
    det.box(net, -length / 2, length / 2, -(h - 0.08) / 2, (h - 0.08) / 2, -0.004, 0.004)
    det.pop()


def _fire_escape(fe, x_wall, F):
    """西侧山墙外的钢制疏散楼梯（折返式）：每层一个平台、一个中间休息平台、两跑楼梯、栏杆"""
    xo = x_wall - 1.5          # 外侧
    lane_a = (x_wall - 1.45, x_wall - 0.78)
    lane_b = (x_wall - 0.72, x_wall - 0.05)
    za, zb = 1.4, -0.2         # 楼层平台 z 范围（门在这里）
    ma, mb = -2.6, -4.2        # 中间平台 z 范围
    mat = "steel_white"
    for f in range(F):
        y = f * FH
        if f >= 1:
            fe.box(mat, xo, x_wall, y - 0.1, y, zb, za)
        fe.box(mat, xo, x_wall, y + FH / 2 - 0.1, y + FH / 2, mb, ma)
        # 第一跑：楼层平台 → 中间平台（lane_a，向 -z 上升）
        _flight(fe, mat, lane_a, (zb, y), (ma, y + FH / 2))
        # 第二跑：中间平台 → 上一层平台（lane_b，向 +z 上升）
        if f < F - 1:
            _flight(fe, mat, lane_b, (ma, y + FH / 2), (zb, y + FH))
    # 柱子
    for zz in (za, zb, ma, mb):
        fe.box(mat, xo - 0.08, xo + 0.02, 0, (F - 1) * FH + FH / 2 + 1.1, zz - 0.05, zz + 0.05)
    # 外侧栏杆（竖条网片 + 扶手）
    top = (F - 1) * FH + FH / 2
    fe.box("bars", xo - 0.005, xo + 0.005, 0.9, top + 1.0, mb, za)
    fe.cyl(mat, (xo, top + 1.05, mb), (xo, top + 1.05, za), 0.03, seg=8)
    for f in range(F):
        for yy in (f * FH + 1.05, f * FH + FH / 2 + 1.05):
            fe.cyl(mat, (xo, yy, mb), (xo, yy, za), 0.025, seg=8, caps=False)


def _flight(fe, mat, lane, start, end):
    (z0, y0), (z1, y1) = start, end
    steps = 11
    x0, x1 = lane
    for k in range(steps):
        t0 = k / steps
        zz = z0 + (z1 - z0) * (k + 0.5) / steps
        yy = y0 + (y1 - y0) * (k + 1) / steps
        fe.box(mat, x0, x1, yy - 0.04, yy, zz - abs(z1 - z0) / steps * 0.55, zz + abs(z1 - z0) / steps * 0.55)
    length = math.hypot(z1 - z0, y1 - y0)
    ang = math.atan2(y1 - y0, z1 - z0)
    for xx in (x0, x1):
        fe.push(Matrix.Translation((xx, (y0 + y1) / 2 - 0.12, (z0 + z1) / 2)) @ Matrix.Rotation(-ang, 4, "X"))
        fe.box(mat, -0.015, 0.015, -0.12, 0.12, -length / 2, length / 2)
        fe.pop()
    # 内侧扶手
    fe.cyl(mat, (x1, y0 + 0.9, z0), (x1, y1 + 0.9, z1), 0.022, seg=8)


# ---------------------------------------------------------------- 钟楼

def clock_tower(col, h_main, zf, zb):
    rng = random.Random(77)
    sh, win, det = MB(), MB(), MB()
    W = 10.0
    ht = h_main + 5.4
    cz = (zf + zb) / 2
    wall = "wall_white"
    # 塔身：前墙开楼梯间长窗和大门，其余是实墙
    sh.box(wall, -W / 2, W / 2, 0, ht, zb, zf - INSET)
    sh.box("plinth", -W / 2 - 0.06, W / 2 + 0.06, 0, 0.44, zb - 0.06, zf + 0.06, bottom=False)
    sh.box(wall, -W / 2, -1.55, 0, ht, zf - INSET, zf)
    sh.box(wall, 1.55, W / 2, 0, ht, zf - INSET, zf)
    for sx in (-1, 1):
        sh.box("band", sx * (W / 2 - 0.45), sx * (W / 2 + 0.05), 0, ht, zf - 0.3, zf + 0.12)
        sh.box("band", sx * 1.6, sx * 2.2, FH - 0.1, h_main + 0.3, zf - 0.1, zf + 0.35)
    win.push(Matrix.Translation((0, 0, zf - INSET)))
    sh.push(Matrix.Translation((0, 0, zf - INSET)))
    for f in range(1, 4):
        y0 = f * FH
        sh.box(wall, -1.55, 1.55, y0 - 0.1, y0 + 0.3, 0, INSET)
        sh.box("band", -1.8, 1.8, y0 + 0.3, y0 + 0.47, 0, INSET + 0.22)
        window(win, rng, -1.5, 1.5, y0 + 0.45, y0 + FH - 0.35, 3, False, False, sill=False, inner_board=False)
        sh.box(wall, -1.55, 1.55, y0 + FH - 0.35, y0 + FH - 0.1, 0, INSET)
    sh.box(wall, -1.55, 1.55, 4 * FH, ht, 0, INSET)
    sh.box(wall, -1.55, 1.55, 2.8, FH, 0, INSET)
    # 大门：玻璃双开门 + 侧窗 + 门把手
    for (a, b) in ((-1.5, -0.02), (0.02, 1.5)):
        win.box("frame", a, b, 0.0, 2.8, 0.06, 0.16)
        win.box("glass_clear", a + 0.06, b - 0.06, 0.1, 2.7, 0.105, 0.115)
        hx = b - 0.12 if a < 0 else a + 0.12
        win.cyl("steel_gray", (hx, 0.8, 0.18), (hx, 1.6, 0.18), 0.018, seg=8)
    win.pop()
    sh.pop()
    # 雨棚（带封檐板、筒灯）+ 圆柱（柱础、柱头）+ 台阶
    det.box("band", -4.3, 4.3, 3.1, 3.42, zf, zf + 3.2)
    det.box("band", -4.32, 4.32, 3.05, 3.12, zf + 3.0, zf + 3.22)
    for lx in (-2.4, 0, 2.4):
        det.cyl("lamp_led", (lx, 3.09, zf + 1.6), (lx, 3.1, zf + 1.6), 0.09, seg=12)
    for sx in (-3.7, 3.7):
        det.cyl("band", (sx, 0.14, zf + 2.85), (sx, 3.1, zf + 2.85), 0.16, seg=20)
        det.cyl("band", (sx, 0.14, zf + 2.85), (sx, 0.32, zf + 2.85), 0.22, seg=20)
        det.box("band", sx - 0.24, sx + 0.24, 2.92, 3.1, zf + 2.61, zf + 3.09)
    for k in range(3):
        det.box("concrete", -4.6 + k * 0.15, 4.6 - k * 0.15, k * 0.05, (k + 1) * 0.05, zf, zf + 3.85 - k * 0.22, bottom=(k == 0))
    # 消防栓箱
    det.box("fire_red", 2.4, 3.0, 0.6, 1.5, zf, zf + 0.18)
    det.box("lamp_glass", 2.62, 2.78, 1.55, 1.65, zf, zf + 0.12)
    # 钟的外圈（钟面和指针在 Godot 里加）
    yc = h_main + 2.6
    det.cyl("band", (0, yc, zf), (0, yc, zf + 0.24), 1.6, seg=48)
    det.cyl("bronze", (0, yc, zf + 0.06), (0, yc, zf + 0.245), 1.5, seg=48)
    # 高出屋面部分的侧窗和百叶
    for sx in (-1, 1):
        m = Matrix.Translation((sx * W / 2, 0, cz)) @ Matrix.Rotation(sx * math.pi / 2, 4, "Y") @ Matrix.Translation((0, 0, -INSET))
        win.push(m)
        sh.push(m)
        for wz in (-3.2, 0.2):
            window(win, rng, wz, wz + 3.0, h_main + 1.3, h_main + 3.6, 3, False, False, inner_board=False)
        for k in range(5):
            sh.box("band", 4.0, 5.4, h_main + 1.4 + k * 0.42, h_main + 1.47 + k * 0.42, INSET, INSET + 0.12)
        sh.pop()
        win.pop()
    # 顶部：三层叠涩檐口 + 退台 + 避雷针
    for k, (grow, hgt) in enumerate(((0.25, 0.22), (0.42, 0.14), (0.55, 0.1))):
        y = ht - 0.4 + sum(x[1] for x in ((0.25, 0.22), (0.42, 0.14), (0.55, 0.1))[:k])
        sh.box("band", -W / 2 - grow, W / 2 + grow, y, y + hgt, zb - grow, zf + grow)
    sh.box(wall, -W / 2 + 0.8, W / 2 - 0.8, ht + 0.06, ht + 0.95, zb + 0.8, zf - 0.8)
    sh.box("band", -W / 2 + 0.65, W / 2 - 0.65, ht + 0.95, ht + 1.08, zb + 0.65, zf - 0.65)
    det.cyl("iron", (0, ht + 1.08, cz), (0, ht + 4.6, cz), 0.06, 0.02, seg=8)
    # 塔内楼梯间背景（透过长窗能看到的墙和楼梯斜板）
    inn = MB()
    inn.box("room_wall", -1.5, 1.5, 0.2, h_main, zf - 2.4, zf - 2.3)
    for f in range(4):
        inn.push(Matrix.Translation((0, f * FH + FH * 0.5, zf - 1.4)) @ Matrix.Rotation(-0.6, 4, "X"))
        inn.box("concrete", -1.4, 1.4, -0.12, 0.0, -1.0, 1.0)
        inn.pop()
    return [o for o in (
        sh.build("Tower_Shell", col, bevel=0.02),
        win.build("Tower_Windows", col),
        det.build("Tower_Details", col),
        inn.build("Tower_Interior", col),
    ) if o]


# ---------------------------------------------------------------- 主流程

def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_apply=True,
        export_yup=True, export_texcoords=True, export_normals=True, export_materials="EXPORT",
    )
    print("exported", path, os.path.getsize(path) // 1024, "KB")


def stats(objs):
    deps = bpy.context.evaluated_depsgraph_get()
    tris = 0
    for o in objs:
        me = o.evaluated_get(deps).to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        o.evaluated_get(deps).to_mesh_clear()
    return tris


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    main_col = bpy.data.collections.new("MainBuilding")
    north_col = bpy.data.collections.new("NorthBuilding")
    scene.collection.children.link(main_col)
    scene.collection.children.link(north_col)
    main_objs = block(main_col, "Main", {
        "L": 88.0, "D": 12.0, "floors": 4, "bay": 8.0, "wall": "wall_cream", "seed": 11,
        "balcony_front": True, "skip_front": [[-4.0, 4.0]], "roof_fence": True, "lit": 0.55,
        "penthouse_x": 30.0, "tank_x": -38.0, "ac_units": 6, "antenna_x": 14.0, "fire_escape": True,
    })
    main_objs += clock_tower(main_col, 4 * FH, 8.0, -6.5)
    north_objs = block(north_col, "North", {
        "L": 64.0, "D": 10.0, "floors": 3, "bay": 8.0, "wall": "wall_white", "seed": 23, "lit": 0.4,
        "penthouse_x": -22.0, "tank_x": 24.0, "ac_units": 4, "antenna_x": None,
    })
    print("main tris", stats(main_objs), "north tris", stats(north_objs))
    os.makedirs(OUT_DIR, exist_ok=True)
    export(main_objs, os.path.join(OUT_DIR, "main_building.glb"))
    export(north_objs, os.path.join(OUT_DIR, "north_building.glb"))
    north_col.hide_render = False
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)


if __name__ == "__main__":
    main()
