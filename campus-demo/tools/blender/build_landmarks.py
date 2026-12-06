"""
Blender 建模脚本：城市天际线上的几座地标建筑，导出 glb 给 Godot 用。

用法（无界面运行）：
    blender -b --factory-startup --python build_landmarks.py -- <glb 输出目录> [.blend 路径]
    例：blender -b --factory-startup --python build_landmarks.py -- ../../models/landmarks
输出：
    crown_tower.glb      冠顶超高层（约 350 米）：八角形平面、三段退台、竖向金属翼片、阶梯冠顶 + 尖塔
    twist_tower.glb      扭转塔（约 260 米）：每层旋转一点，整栋楼扭过 90°
    twin_towers.glb      双子塔（约 250 米）：石材竖线条 + 斜切冠顶，150 米高处有空中连廊
    sky_tower.glb        星见电视塔（约 430 米）：三角形钢桁架塔身、两层圆形展望台、顶部天线
    landmarks.blend      Blender 源文件（默认存在本脚本旁边）

坐标、材质约定和 build_school.py 一样（脚本里按 Godot 坐标写，y 向上）。
玻璃幕墙面的 UV 是“米”：u 沿着外墙水平展开，v 是高度。Godot 里的楼宇着色器按这个 UV
画出幕墙分格和夜里亮着的窗，所以模型本身不用建窗框。
"""
import bpy
import math
import os
import random
import sys
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_school as bs  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_DIR = os.path.abspath(ARGS[0]) if ARGS else os.path.abspath(".")
BLEND_PATH = os.path.abspath(ARGS[1]) if len(ARGS) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks.blend")

bs.MAT_DEFS.update({
    "lm_glass_teal": ("2c4a55", 0.05, 0.3, None, 1.0),
    "lm_glass_dark": ("1d242b", 0.05, 0.3, None, 1.0),
    "lm_glass_silver": ("7d8a95", 0.05, 0.3, None, 1.0),
    "lm_glass_blue": ("2a3c5e", 0.05, 0.3, None, 1.0),
    "lm_deck_glass": ("33434e", 0.05, 0.3, None, 1.0),
    "lm_fins": ("dfe3e6", 0.35, 0.7, None, 1.0),
    "lm_stone": ("c9c2b4", 0.8, 0.0, None, 1.0),
    "lm_steel_white": ("eceeef", 0.4, 0.5, None, 1.0),
    "lm_steel_gray": ("8f969c", 0.45, 0.6, None, 1.0),
    "lm_accent": ("f0f8ff", 0.3, 0.0, "e8f4ff", 1.0),
})

MB = bs.MB


# ---------------------------------------------------------------- 工具

def face_uv(mb, name, pts, uvs, hint):
    """根坐标的多边形 + 显式 UV；按期望法线 hint 自动纠正绕向"""
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    if n.dot(Vector(hint)) < 0:
        pts = list(reversed(pts))
        uvs = list(reversed(uvs))
    base = len(mb.v)
    mb.v.extend(pts)
    mb.f.append(tuple(range(base, base + len(pts))))
    mb.fm.append(mb._mi(name))
    mb.fs.append(False)
    mb.uv.extend(uvs)


def chamfer_square(h, c):
    """边长 2h、四角切掉 c 的八边形（x, z 平面），逆时针"""
    return [(h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c), (-h + c, -h), (h - c, -h)]


def rect(hx, hz):
    return [(hx, -hz), (hx, hz), (-hx, hz), (-hx, -hz)]


def rotate(poly, ang, cx=0.0, cz=0.0):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + x * c - z * s, cz + x * s + z * c) for x, z in poly]


def scale(poly, k):
    return [(x * k, z * k) for x, z in poly]


def offset(poly, dx, dz):
    return [(x + dx, z + dz) for x, z in poly]


def extrude(mb, side, cap, poly, y0, y1, bottom=None):
    """把 (x, z) 多边形从 y0 拉伸到 y1。侧面 UV 按周长展开（米），cap / bottom 为顶面 / 底面材质（None 则不要）"""
    n = len(poly)
    cx = sum(p[0] for p in poly) / n
    cz = sum(p[1] for p in poly) / n
    u = 0.0
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if seg < 1e-6:
            continue
        mx, mz = (a[0] + b[0]) * 0.5 - cx, (a[1] + b[1]) * 0.5 - cz
        # 外法线：边的垂线里朝外的那个
        nx, nz = (b[1] - a[1]), -(b[0] - a[0])
        if nx * mx + nz * mz < 0:
            nx, nz = -nx, -nz
        pts = [mb.xf @ Vector((a[0], y0, a[1])), mb.xf @ Vector((b[0], y0, b[1])),
               mb.xf @ Vector((b[0], y1, b[1])), mb.xf @ Vector((a[0], y1, a[1]))]
        uvs = [(u, y0), (u + seg, y0), (u + seg, y1), (u, y1)]
        hint = mb.xf.to_3x3() @ Vector((nx, 0.0, nz))
        face_uv(mb, side, pts, uvs, hint)
        u += seg
    up = mb.xf.to_3x3() @ Vector((0, 1, 0))
    if cap:
        pts = [mb.xf @ Vector((p[0], y1, p[1])) for p in poly]
        face_uv(mb, cap, pts, [(p[0], p[1]) for p in poly], up)
    if bottom:
        pts = [mb.xf @ Vector((p[0], y0, p[1])) for p in poly]
        face_uv(mb, bottom, pts, [(p[0], p[1]) for p in poly], -up)


def ring(mb, mat, poly_out, poly_in, y0, y1):
    """有厚度的一圈（外轮廓和内轮廓点数相同）：外侧面 + 顶面 + 底面"""
    extrude(mb, mat, None, poly_out, y0, y1)
    n = len(poly_out)
    up = mb.xf.to_3x3() @ Vector((0, 1, 0))
    for i in range(n):
        a, b = poly_out[i], poly_out[(i + 1) % n]
        c, d = poly_in[(i + 1) % n], poly_in[i]
        for y, h in ((y1, up), (y0, -up)):
            pts = [mb.xf @ Vector((p[0], y, p[1])) for p in (a, b, c, d)]
            face_uv(mb, mat, pts, [(p[0], p[1]) for p in (a, b, c, d)], h)


def circle(r, seg, rot=0.0):
    return [(r * math.cos(rot + 2 * math.pi * i / seg), r * math.sin(rot + 2 * math.pi * i / seg)) for i in range(seg)]


def fins(mb, mat, poly, y0, y1, depth, width, every=None):
    """沿外轮廓竖向翼片：每个顶点一根，every 给了就在长边上每隔 every 米再加一根"""
    n = len(poly)
    cx = sum(p[0] for p in poly) / n
    cz = sum(p[1] for p in poly) / n
    spots = []
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        spots.append(a)
        if every:
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            k = int(seg / every)
            for j in range(1, k):
                t = j / k
                spots.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    for x, z in spots:
        dx, dz = x - cx, z - cz
        ln = math.hypot(dx, dz) or 1.0
        ox, oz = dx / ln, dz / ln
        ang = math.atan2(ox, oz)
        mb.push(Matrix.Translation((x + ox * depth * 0.5, (y0 + y1) * 0.5, z + oz * depth * 0.5)) @ Matrix.Rotation(ang, 4, "Y"))
        mb.boxc(mat, (0, 0, 0), (width, y1 - y0, depth))
        mb.pop()


# ---------------------------------------------------------------- 冠顶超高层

def crown_tower(col):
    mb = MB()
    # 裙楼：石材 + 首层玻璃大堂
    pod = chamfer_square(32.0, 7.0)
    extrude(mb, "lm_glass_dark", None, scale(pod, 0.94), 0.0, 7.0)
    extrude(mb, "lm_stone", "roof_concrete", pod, 7.0, 16.0)
    ring(mb, "lm_fins", scale(pod, 1.02), scale(pod, 0.96), 15.6, 16.4)
    tiers = [(16.0, 152.0, 23.0, 6.5), (152.0, 228.0, 20.0, 5.6), (228.0, 276.0, 16.0, 4.6)]
    for y0, y1, hs, ch in tiers:
        poly = chamfer_square(hs, ch)
        extrude(mb, "lm_glass_teal", "roof_concrete", poly, y0, y1)
        fins(mb, "lm_fins", poly, y0, y1 - 0.6, 1.1, 0.7, every=6.2)
        ring(mb, "lm_fins", chamfer_square(hs + 1.6, ch + 0.6), chamfer_square(hs - 0.2, ch), y1 - 1.2, y1 + 0.3)
        ring(mb, "lm_accent", chamfer_square(hs + 1.65, ch + 0.62), chamfer_square(hs + 1.5, ch + 0.58), y1 - 0.9, y1 - 0.55)
    # 阶梯冠顶
    y = 276.0
    for hs, h in ((13.0, 11.0), (10.0, 9.0), (7.0, 8.0)):
        poly = chamfer_square(hs, hs * 0.32)
        extrude(mb, "lm_glass_silver", "roof_concrete", poly, y, y + h)
        fins(mb, "lm_fins", poly, y, y + h, 0.6, 0.5)
        ring(mb, "lm_accent", chamfer_square(hs + 0.5, hs * 0.32 + 0.2), chamfer_square(hs + 0.1, hs * 0.32), y + h - 0.5, y + h - 0.1)
        y += h
    mb.cyl("lm_fins", (0, y, 0), (0, y + 52.0, 0), 1.7, 0.22, seg=16)
    for k in range(4):
        yy = y + 8.0 + k * 9.0
        mb.cyl("lm_steel_gray", (0, yy, 0), (0, yy + 0.8, 0), 2.4 - k * 0.4, 2.4 - k * 0.4, seg=16)
    return [mb.build("CrownTower", col)], y + 52.0


# ---------------------------------------------------------------- 扭转塔

def twist_tower(col):
    mb = MB()
    extrude(mb, "lm_stone", "roof_concrete", chamfer_square(27.0, 9.0), 0.0, 12.0)
    extrude(mb, "lm_glass_dark", None, chamfer_square(24.0, 8.0), 0.0, 6.0)
    floors = 60
    fh = 4.1
    base = 12.0
    shape = chamfer_square(17.0, 6.0)
    for f in range(floors):
        ang = math.radians(90.0) * f / (floors - 1)
        poly = rotate(shape, ang)
        y0 = base + f * fh
        extrude(mb, "lm_fins", None, scale(poly, 1.035), y0, y0 + 0.45)
        extrude(mb, "lm_glass_silver", None, poly, y0 + 0.45, y0 + fh)
    top = base + floors * fh
    last = rotate(shape, math.radians(90.0))
    extrude(mb, "lm_fins", "roof_concrete", scale(last, 1.035), top, top + 1.2)
    # 顶部镂空框架
    frame = rotate(chamfer_square(15.0, 5.0), math.radians(90.0))
    ring(mb, "lm_fins", scale(frame, 1.0), scale(frame, 0.86), top + 14.0, top + 16.0)
    for x, z in frame[::2]:
        mb.cyl("lm_fins", (x * 0.93, top + 1.2, z * 0.93), (x * 0.93, top + 14.0, z * 0.93), 0.5, 0.5, seg=8)
    ring(mb, "lm_accent", scale(frame, 1.01), scale(frame, 0.99), top + 15.0, top + 15.4)
    mb.cyl("lm_steel_gray", (0, top + 1.2, 0), (0, top + 30.0, 0), 0.9, 0.2, seg=10)
    return [mb.build("TwistTower", col)], top + 30.0


# ---------------------------------------------------------------- 双子塔

def twin_towers(col):
    mb = MB()
    extrude(mb, "lm_stone", "roof_concrete", rect(42.5, 21.0), 0.0, 14.0)
    extrude(mb, "lm_glass_dark", None, rect(41.0, 19.5), 0.0, 6.0)
    tops = []
    for sx, H, slope in ((-1, 226.0, 1), (1, 206.0, -1)):
        cx = sx * 23.0
        mb.push(Matrix.Translation((cx, 0, 0)))
        body = rect(17.0, 13.0)
        extrude(mb, "lm_glass_blue", None, body, 14.0, H)
        # 石材竖线条
        for z in (-13.0, 13.0):
            k = 7
            for j in range(k + 1):
                x = -17.0 + 34.0 * j / k
                mb.boxc("lm_stone", (x, (14.0 + H) * 0.5, z + (0.35 if z > 0 else -0.35)), (0.9, H - 14.0, 0.7))
        for x in (-17.0, 17.0):
            for j in range(5):
                z = -13.0 + 26.0 * j / 4
                mb.boxc("lm_stone", (x + (0.35 if x > 0 else -0.35), (14.0 + H) * 0.5, z), (0.7, H - 14.0, 0.9))
        # 每 10 层一道横向石材腰线
        y = 14.0 + 41.0
        while y < H - 5.0:
            ring(mb, "lm_stone", rect(17.8, 13.8), rect(16.9, 12.9), y - 0.6, y + 0.6)
            y += 41.0
        # 斜切冠顶：两栋朝相反方向斜（从正面看是一高一低的两道斜线）
        rise = 24.0
        lo, hi = (4.0, rise) if slope > 0 else (rise, 4.0)
        mb.push(Matrix.Rotation(math.pi / 2, 4, "Y"))
        prof = [(-17.0, H), (17.0, H), (17.0, H + hi), (-17.0, H + lo)]
        mb.prism("lm_glass_silver", prof, -13.0, 13.0)
        mb.pop()
        mb.box("lm_fins", -17.3, 17.3, H - 0.6, H + 0.6, -13.3, 13.3)
        ring(mb, "lm_accent", rect(17.35, 13.35), rect(17.0, 13.0), H - 0.3, H + 0.1)
        tops.append(H + rise)
        mb.pop()
    # 空中连廊
    mb.box("lm_glass_silver", -6.0, 6.0, 150.0, 157.0, -5.0, 5.0)
    mb.box("lm_fins", -6.0, 6.0, 149.2, 150.0, -5.4, 5.4)
    mb.box("lm_fins", -6.0, 6.0, 157.0, 157.8, -5.4, 5.4)
    mb.box("lm_accent", -6.0, 6.0, 149.5, 149.7, -5.45, 5.45)
    return [mb.build("TwinTowers", col)], max(tops)


# ---------------------------------------------------------------- 电视塔

def lathe(mb, mat, r0, r1, y0, y1, seg=48):
    """竖直的圆台侧面，UV：u = 弧长（米），v = 高度"""
    for i in range(seg):
        a0 = 2 * math.pi * i / seg
        a1 = 2 * math.pi * (i + 1) / seg
        pts = [Vector((r0 * math.cos(a0), y0, r0 * math.sin(a0))), Vector((r0 * math.cos(a1), y0, r0 * math.sin(a1))),
               Vector((r1 * math.cos(a1), y1, r1 * math.sin(a1))), Vector((r1 * math.cos(a0), y1, r1 * math.sin(a0)))]
        rm = (r0 + r1) * 0.5
        uvs = [(a0 * rm, y0), (a1 * rm, y0), (a1 * rm, y1), (a0 * rm, y1)]
        am = (a0 + a1) * 0.5
        hint = Vector((math.cos(am), (r0 - r1) / max(y1 - y0, 1e-3), math.sin(am)))
        face_uv(mb, mat, [mb.xf @ p for p in pts], uvs, mb.xf.to_3x3() @ hint)


def disc(mb, mat, r, y, up=True, seg=48):
    pts = [mb.xf @ Vector((r * math.cos(2 * math.pi * i / seg), y, r * math.sin(2 * math.pi * i / seg))) for i in range(seg)]
    face_uv(mb, mat, pts, [(p.x, p.z) for p in pts], mb.xf.to_3x3() @ Vector((0, 1 if up else -1, 0)))


def deck(mb, y0, h, r):
    """圆形展望台：上下两层玻璃带 + 金属檐口 + 灯带"""
    disc(mb, "lm_steel_white", r - 1.5, y0, up=False)
    lathe(mb, "lm_steel_white", r - 1.5, r, y0, y0 + 1.8)
    lathe(mb, "lm_deck_glass", r, r + 1.2, y0 + 1.8, y0 + h * 0.45)
    lathe(mb, "lm_steel_white", r + 1.2, r + 1.2, y0 + h * 0.45, y0 + h * 0.45 + 1.0)
    lathe(mb, "lm_deck_glass", r + 1.2, r, y0 + h * 0.45 + 1.0, y0 + h - 1.6)
    lathe(mb, "lm_steel_white", r, r - 2.0, y0 + h - 1.6, y0 + h)
    disc(mb, "lm_steel_white", r - 2.0, y0 + h, up=True)
    lathe(mb, "lm_accent", r + 1.25, r + 1.25, y0 + h * 0.45 + 0.35, y0 + h * 0.45 + 0.65)
    lathe(mb, "lm_accent", r - 1.45, r - 1.45, y0 + 0.6, y0 + 0.9)


def sky_tower(col):
    mb = MB()
    H = 300.0
    r_base, r_top = 36.0, 5.0

    def leg_r(y):
        t = y / H
        return r_top + (r_base - r_top) * (1.0 - t) ** 1.7

    def leg_p(k, y):
        a = math.radians(90 + 120 * k)
        r = leg_r(y)
        return (r * math.cos(a), y, r * math.sin(a))

    levels = [0.0, 10.0, 22.0, 36.0, 52.0, 70.0, 90.0, 112.0, 136.0, 160.0, 185.0, 210.0, 235.0, 258.0, 280.0, 300.0]
    for i in range(len(levels) - 1):
        ya, yb = levels[i], levels[i + 1]
        rad = 2.2 - 1.5 * (ya / H)
        for k in range(3):
            mb.cyl("lm_steel_white", leg_p(k, ya), leg_p(k, yb), rad, rad - 1.5 * (yb - ya) / H, seg=10)
        for k in range(3):
            k2 = (k + 1) % 3
            br = max(0.25, 0.55 - 0.3 * ya / H)
            mb.cyl("lm_steel_white", leg_p(k, ya), leg_p(k2, yb), br, br, seg=6, caps=False)
            mb.cyl("lm_steel_white", leg_p(k2, ya), leg_p(k, yb), br, br, seg=6, caps=False)
            mb.cyl("lm_steel_gray", leg_p(k, yb), leg_p(k2, yb), br * 0.9, br * 0.9, seg=6, caps=False)
        # 中心的电梯井
    mb.cyl("lm_steel_gray", (0, 0, 0), (0, H, 0), 4.2, 2.6, seg=16)
    # 基座
    for k in range(3):
        x, _, z = leg_p(k, 0.0)
        mb.boxc("lm_stone", (x, 2.0, z), (9.0, 4.0, 9.0))
    lathe(mb, "lm_glass_dark", 14.0, 14.0, 0.0, 9.0)
    disc(mb, "roof_concrete", 14.0, 9.0)
    # 展望台
    deck(mb, 172.0, 16.0, 18.0)
    deck(mb, 268.0, 10.0, 10.5)
    # 天线
    mb.cyl("lm_steel_white", (0, H, 0), (0, H + 70.0, 0), 2.6, 1.2, seg=12)
    mb.cyl("lm_steel_gray", (0, H + 70.0, 0), (0, H + 128.0, 0), 1.0, 0.25, seg=10)
    for k in range(5):
        yy = H + 8.0 + k * 13.0
        mb.cyl("lm_steel_gray", (0, yy, 0), (0, yy + 1.0, 0), 3.6 - k * 0.3, 3.6 - k * 0.3, seg=16)
    lathe(mb, "lm_accent", 2.75, 2.75, H + 30.0, H + 31.0, seg=16)
    lathe(mb, "lm_accent", 2.4, 2.4, H + 55.0, H + 56.0, seg=16)
    return [mb.build("SkyTower", col)], H + 128.0


# ---------------------------------------------------------------- 主流程

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    os.makedirs(OUT_DIR, exist_ok=True)
    tops = {}
    for name, fn in (("crown_tower", crown_tower), ("twist_tower", twist_tower), ("twin_towers", twin_towers), ("sky_tower", sky_tower)):
        col = bpy.data.collections.new(name)
        scene.collection.children.link(col)
        objs, top = fn(col)
        tops[name] = top
        print(name, "tris", bs.stats(objs), "top", round(top, 1))
        bs.export(objs, os.path.join(OUT_DIR, name + ".glb"))
    print("TOPS", tops)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)


if __name__ == "__main__":
    main()
