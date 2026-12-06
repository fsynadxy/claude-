"""Procedural pixel-art textures for the town (32 texels per metre).

Writes game/assets/textures/*.png. The big ground texture is painted from
blender/layout.py so roads, plaza, stream banks and the farm line up with the
3D geometry that blender/build_town.py builds.

Usage: python3 tools/gen_textures.py
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "blender"))
import layout as L  # noqa: E402

OUT = ROOT / "game/assets/textures"
P = L.PX_PER_M


# ------------------------------------------------------------------ helpers
def noise(h, w, cy, cx, rng):
    """Periodic smooth value noise with cell size (cy, cx) in pixels."""
    gh, gw = max(1, round(h / cy)), max(1, round(w / cx))
    g = rng.random((gh, gw))
    ys, xs = np.arange(h) * gh / h, np.arange(w) * gw / w
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    fy, fx = ys - y0, xs - x0
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    y1, x1 = (y0 + 1) % gh, (x0 + 1) % gw
    y0, x0 = y0 % gh, x0 % gw
    a = g[y0][:, x0] * (1 - fx) + g[y0][:, x1] * fx
    b = g[y1][:, x0] * (1 - fx) + g[y1][:, x1] * fx
    return a * (1 - fy)[:, None] + b * fy[:, None]


def fbm(h, w, rng, cells=(24, 10, 4), weights=(0.6, 0.3, 0.1), stretch=(1, 1)):
    v = np.zeros((h, w))
    for c, wt in zip(cells, weights):
        v += wt * noise(h, w, c * stretch[0], c * stretch[1], rng)
    v -= v.min()
    return v / max(v.max(), 1e-6)


def ramp(v, colors):
    cols = np.array(colors, float)
    idx = np.clip((v * len(cols)).astype(int), 0, len(cols) - 1)
    return cols[idx]


def save(img, name):
    OUT.mkdir(parents=True, exist_ok=True)
    arr = np.clip(img, 0, 255).astype(np.uint8)
    mode = "RGBA" if arr.shape[2] == 4 else "RGB"
    Image.fromarray(arr, mode).save(OUT / f"{name}.png")


def put(img, y, x, color):
    h, w = img.shape[:2]
    img[y % h, x % w, :3] = color


def voronoi(h, w, spacing, rng, jitter=0.8, periodic=True, chunk=256):
    """Jittered-grid Voronoi: returns (cell id, d1, d2-d1, dy, dx to centre)."""
    gh, gw = math.ceil(h / spacing), math.ceil(w / spacing)
    off = (rng.random((gh, gw, 2)) - 0.5) * jitter * spacing
    cid = np.zeros((h, w), int)
    d1 = np.full((h, w), 1e9)
    d2 = np.full((h, w), 1e9)
    ddy = np.zeros((h, w))
    ddx = np.zeros((h, w))
    for r0 in range(0, h, chunk):
        r1 = min(h, r0 + chunk)
        yy, xx = np.mgrid[r0:r1, 0:w].astype(float)
        gy, gx = (yy // spacing).astype(int), (xx // spacing).astype(int)
        b1 = np.full(yy.shape, 1e9); b2 = np.full(yy.shape, 1e9)
        bid = np.zeros(yy.shape, int); by = np.zeros(yy.shape); bx = np.zeros(yy.shape)
        for oy in (-1, 0, 1):
            for ox in (-1, 0, 1):
                cy_, cx_ = gy + oy, gx + ox
                if periodic:
                    wy, wx = cy_ % gh, cx_ % gw
                else:
                    wy, wx = np.clip(cy_, 0, gh - 1), np.clip(cx_, 0, gw - 1)
                py = (cy_ + 0.5) * spacing + off[wy, wx, 0]
                px = (cx_ + 0.5) * spacing + off[wy, wx, 1]
                dy, dx = yy - py, xx - px
                d = np.hypot(dy, dx)
                ids = wy * gw + wx
                closer = d < b1
                b2 = np.where(closer, b1, np.minimum(b2, d))
                bid = np.where(closer, ids, bid)
                by = np.where(closer, dy, by); bx = np.where(closer, dx, bx)
                b1 = np.where(closer, d, b1)
        cid[r0:r1], d1[r0:r1], d2[r0:r1] = bid, b1, b2
        ddy[r0:r1], ddx[r0:r1] = by, bx
    return cid, d1, d2 - d1, ddy, ddx


# ------------------------------------------------------------------ palettes
GRASS = [(66, 88, 42), (88, 108, 48), (112, 128, 56), (136, 146, 64), (160, 158, 76)]
STONE = [(116, 104, 96), (140, 126, 112), (162, 146, 128), (184, 168, 146), (200, 186, 162)]
DIRT = [(112, 80, 56), (132, 96, 66), (150, 112, 78), (166, 128, 90)]
SAND = [(150, 128, 96), (170, 148, 112), (190, 168, 128), (206, 186, 146)]
SOIL = [(76, 52, 38), (92, 64, 44), (108, 76, 52), (124, 90, 60)]
LEAF_DOTS = [(214, 96, 40), (232, 140, 52), (196, 64, 40), (236, 188, 72)]
WOOD = [(96, 62, 40), (118, 78, 50), (138, 94, 60), (158, 110, 70), (176, 128, 84)]
DARKWOOD = [(58, 38, 28), (74, 48, 34), (90, 60, 40), (108, 72, 48)]
MORTAR = (84, 74, 68)


# ------------------------------------------------------------------ surfaces
def grass(h, w, rng, periodic=True):
    v = fbm(h, w, rng, (40, 14, 5), (0.55, 0.3, 0.15))
    v = np.clip(v * 0.9 + rng.random((h, w)) * 0.12, 0, 0.999)
    img = ramp(v, GRASS)
    n = h * w
    # blades: short light strokes and dark specks
    for _ in range(n // 30):
        y, x = rng.integers(0, h), rng.integers(0, w)
        k = min(4, int(v[y, x] * 5) + 1)
        put(img, y, x, GRASS[k]); put(img, y - 1, x, GRASS[k])
    for _ in range(n // 60):
        y, x = rng.integers(0, h), rng.integers(0, w)
        put(img, y, x, GRASS[0])
    # fallen leaves and tiny wild flowers
    for _ in range(n // 260):
        y, x = rng.integers(0, h), rng.integers(0, w)
        c = LEAF_DOTS[rng.integers(0, len(LEAF_DOTS))]
        put(img, y, x, c); put(img, y, x + 1, c)
        put(img, y + 1, x, tuple(int(a * 0.75) for a in c))
    for _ in range(n // 900):
        y, x = rng.integers(0, h), rng.integers(0, w)
        c = [(246, 238, 214), (250, 200, 80), (240, 150, 70)][rng.integers(0, 3)]
        put(img, y, x, c); put(img, y + 1, x, GRASS[0])
    return img


def cobble(h, w, rng, spacing=9, palette=STONE, periodic=True):
    cid, d1, gap, dy, dx = voronoi(h, w, spacing, rng, 0.85, periodic)
    tone = rng.random(cid.max() + 1)
    v = tone[cid] * 0.75 + fbm(h, w, rng, (30, 8), (0.7, 0.3)) * 0.25
    v = np.clip(v, 0, 0.999)
    idx = (v * (len(palette) - 1)).astype(int)
    shade = np.zeros_like(idx)
    shade[(dy + dx) < -spacing * 0.28] = 1        # light from the top-left
    shade[(dy + dx) > spacing * 0.32] = -1
    idx = np.clip(idx + shade, 0, len(palette) - 1)
    img = np.array(palette, float)[idx]
    mortar = gap < 1.25
    img[mortar] = MORTAR
    edge = (gap < 2.2) & ~mortar & ((dy + dx) > 0)
    img[edge] *= 0.85
    return img, cid


def dirt(h, w, rng, palette=DIRT):
    v = fbm(h, w, rng, (20, 8, 3), (0.5, 0.3, 0.2))
    img = ramp(np.clip(v * 0.95 + rng.random((h, w)) * 0.1, 0, 0.999), palette)
    for _ in range(h * w // 120):  # pebbles
        y, x = rng.integers(0, h), rng.integers(0, w)
        put(img, y, x, (186, 170, 150)); put(img, y + 1, x, palette[0])
    return img


# ------------------------------------------------------------------ ground map
def dist_to_polyline(px, py, pts):
    best = np.full(px.shape, 1e9)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx, vy = bx - ax, by - ay
        t = np.clip(((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy), 0, 1)
        best = np.minimum(best, np.hypot(px - (ax + t * vx), py - (ay + t * vy)))
    return best


def ground_map():
    rng = np.random.default_rng(7)
    W = int((L.MAP_X1 - L.MAP_X0) * P)
    H = int((L.MAP_Y1 - L.MAP_Y0) * P)
    xs = L.MAP_X0 + (np.arange(W) + 0.5) / P
    ys = L.MAP_Y1 - (np.arange(H) + 0.5) / P           # row 0 = north edge
    X, Y = np.meshgrid(xs, ys)
    wobble = (fbm(H, W, rng, (24, 8), (0.7, 0.3)) - 0.5) * 0.5

    img = grass(H, W, rng, periodic=False)
    cob, cid = cobble(H, W, rng, spacing=9, periodic=False)
    drt = dirt(H, W, rng)
    snd = dirt(H, W, rng, SAND)
    wet = dirt(H, W, rng, [(70, 74, 66), (86, 92, 80), (104, 108, 94), (122, 124, 106)])

    # stream banks
    sy = np.vectorize(L.stream_y)(xs)[None, :]
    sd = np.abs(Y - sy)
    bank = sd < (L.BANK_HALF + 0.25 + wobble * 0.6)
    img[bank] = snd[bank]
    under = sd < L.STREAM_HALF + 0.35
    img[under] = wet[under]

    # farm field: tilled rows
    f = L.FARM
    farm = (X > f["x0"]) & (X < f["x1"]) & (Y > f["y0"]) & (Y < f["y1"])
    rows = ((Y - f["y0"]) * P) % 20
    soil = ramp(np.clip(fbm(H, W, rng, (12, 4), (0.6, 0.4)) * 0.8 + 0.1, 0, 0.999), SOIL)
    soil[rows < 6] *= 0.72          # furrow shadow
    soil[(rows >= 6) & (rows < 8)] *= 1.12
    img[farm] = soil[farm]

    # roads and paths
    for pts, hw, kind in L.ROADS:
        d = dist_to_polyline(X, Y, pts)
        m = d < hw + wobble * (0.35 if kind == "dirt" else 0.12)
        img[m] = (cob if kind == "cobble" else drt)[m]
        if kind == "cobble":   # curb of darker stones
            curb = m & (d > hw - 0.22)
            img[curb] *= 0.82

    # plaza with decorative rings
    cx, cy, r = L.PLAZA
    rr = np.hypot(X - cx, Y - cy)
    plaza = rr < r + wobble * 0.1
    img[plaza] = cob[plaza]
    rings = plaza & (((rr > 3.0) & (rr < 3.45)) | (rr > r - 0.35))
    warm = np.array([1.12, 0.92, 0.80])
    img[rings] = np.clip(img[rings] * warm, 0, 255)
    # flower inlay: 10 petals of warm stone around the fountain
    ang = np.arctan2(Y - cy, X - cx)
    petal = plaza & (rr > 3.6) & (rr < 4.9) & (np.cos(10 * ang) > 0.55 + (rr - 3.6) * 0.25)
    img[petal] = np.clip(img[petal] * np.array([1.18, 0.98, 0.82]), 0, 255)

    # festival-tree circle on the terrace
    tx, ty = L.TREE
    rt = np.hypot(X - tx, Y - ty)
    circ = rt < L.TREE_CIRCLE + wobble * 0.1
    img[circ] = cob[circ]
    img[circ & (rt > L.TREE_CIRCLE - 0.3)] *= 0.85

    # soft darkening at the foot of the terrace wall and under houses
    wall_shadow = (Y < L.TERRACE_Y) & (Y > L.TERRACE_Y - 0.6)
    img[wall_shadow] *= (0.78 + 0.22 * (L.TERRACE_Y - Y[wall_shadow]) / 0.6)[:, None]
    save(img, "ground_map")
    print("ground_map", W, "x", H)


# ------------------------------------------------------------------ tiles
def tile_textures():
    rng = np.random.default_rng(11)
    save(grass(64, 64, rng), "grass_tile")
    save(cobble(64, 64, rng, 9)[0], "cobble_tile")
    save(dirt(64, 64, rng), "dirt_tile")

    # plaster
    v = fbm(64, 64, rng, (16, 6, 2), (0.5, 0.3, 0.2))
    img = ramp(np.clip(v * 0.7 + 0.2, 0, 0.999),
               [(206, 186, 156), (222, 204, 174), (234, 220, 192), (244, 232, 208)])
    for _ in range(3):  # hairline cracks
        y, x = rng.integers(0, 64), rng.integers(0, 64)
        for k in range(rng.integers(4, 9)):
            put(img, y + k, x + (k // 2) * (1 if rng.random() < 0.6 else -1), (176, 156, 130))
    save(img, "plaster")

    # timber beams (grain along U)
    v = fbm(32, 32, rng, (3, 2), (0.7, 0.3), stretch=(1, 6))
    save(ramp(np.clip(v, 0, 0.999), DARKWOOD), "timber")

    # roof tiles: rows of scalloped tiles, eaves at the bottom of the image
    for name, pal in (("roof_red", [(120, 44, 34), (150, 58, 40), (176, 74, 48), (198, 94, 58), (216, 118, 72)]),
                      ("roof_slate", [(44, 54, 70), (58, 70, 88), (72, 88, 108), (88, 106, 126), (110, 126, 142)]),
                      ("roof_brown", [(76, 48, 36), (96, 62, 44), (118, 78, 52), (140, 96, 62), (160, 114, 74)])):
        img = np.zeros((64, 64, 3))
        for row in range(8):
            shift = 4 if row % 2 else 0
            for col in range(9):
                tone = rng.integers(1, 4)
                x0 = col * 8 - shift
                for yy in range(8):
                    for xx in range(8):
                        lx = xx - 3.5
                        bottom = 5.0 + 2.6 * math.sqrt(max(0.0, 1 - (lx / 4.2) ** 2))
                        if yy > bottom:
                            continue
                        k = tone
                        if xx <= 1 or yy <= 1:
                            k = min(4, tone + 1)
                        if yy >= bottom - 1.2 or xx >= 7:
                            k = 0
                        img[(row * 8 + yy) % 64, (x0 + xx) % 64] = pal[k]
        dark = img.sum(2) == 0
        img[dark] = np.array(pal[0]) * 0.6
        save(img, name)

    # stone wall: running bond with random brick lengths
    def stone_wall(palette, seed):
        r = np.random.default_rng(seed)
        img = np.zeros((64, 64, 3))
        base = fbm(64, 64, r, (8, 3), (0.6, 0.4))
        for row in range(8):
            x = r.integers(0, 16)
            start = x
            while x < start + 64:
                ln = int(r.integers(10, 19))
                if x + ln > start + 64:
                    ln = start + 64 - x
                tone = r.random()
                for yy in range(8):
                    for xx in range(ln):
                        Y_, X_ = row * 8 + yy, (x + xx) % 64
                        if yy == 7 or xx == ln - 1:
                            img[Y_, X_] = MORTAR
                            continue
                        vv = np.clip(tone * 0.7 + base[Y_, X_] * 0.3, 0, 0.999)
                        k = int(vv * (len(palette) - 1))
                        if yy == 0:
                            k = min(len(palette) - 1, k + 1)
                        elif yy == 6:
                            k = max(0, k - 1)
                        img[Y_, X_] = palette[k]
                x += ln
        return img
    save(stone_wall(STONE, 3), "stone_wall")
    save(stone_wall([(150, 140, 128), (172, 162, 148), (194, 184, 168), (214, 204, 186), (228, 220, 202)], 4),
         "stone_light")

    v = fbm(64, 64, rng, (16, 5, 2), (0.5, 0.3, 0.2))
    save(ramp(np.clip(v * 0.6 + 0.3, 0, 0.999),
              [(150, 140, 128), (170, 160, 146), (188, 178, 162), (204, 196, 180)]), "stone_smooth")

    # planks (horizontal), 8 px = 25 cm per plank
    img = np.zeros((64, 64, 3))
    grain = fbm(64, 64, rng, (2, 1), (0.7, 0.3), stretch=(1, 10))
    for row in range(8):
        tone = rng.random()
        joint = rng.integers(0, 64)
        for yy in range(8):
            for xx in range(64):
                Y_ = row * 8 + yy
                vv = np.clip(tone * 0.55 + grain[Y_, xx] * 0.45, 0, 0.999)
                k = int(vv * (len(WOOD) - 1))
                if yy == 0:
                    img[Y_, xx] = DARKWOOD[0]
                    continue
                if yy == 1:
                    k = min(len(WOOD) - 1, k + 1)
                if xx == joint:
                    img[Y_, xx] = DARKWOOD[1]
                    continue
                img[Y_, xx] = WOOD[k]
        put(img, row * 8 + 3, joint + 2, DARKWOOD[0])
        put(img, row * 8 + 3, joint - 2, DARKWOOD[0])
    save(img, "planks")

    # bark (vertical grain)
    v = fbm(64, 32, rng, (2, 1), (0.7, 0.3), stretch=(8, 1))
    img = ramp(np.clip(v, 0, 0.999), [(52, 36, 28), (70, 48, 36), (88, 62, 44), (106, 78, 54)])
    for _ in range(14):
        x = rng.integers(0, 32); y = rng.integers(0, 64)
        for k in range(rng.integers(4, 12)):
            put(img, y + k, x, (40, 28, 22))
    save(img, "bark")

    # foliage: clumps of leaves lit from above
    leaf_pals = {
        "leaves_orange": [(96, 34, 22), (150, 58, 28), (198, 92, 38), (230, 132, 54), (248, 176, 86)],
        "leaves_red": [(80, 24, 28), (132, 36, 34), (176, 56, 42), (208, 86, 54), (234, 128, 80)],
        "leaves_gold": [(110, 72, 22), (164, 112, 30), (206, 154, 44), (234, 192, 70), (250, 222, 122)],
        "leaves_green": [(36, 56, 32), (56, 82, 40), (80, 108, 48), (108, 134, 60), (144, 162, 82)],
        "leaves_pink": [(120, 52, 60), (170, 84, 90), (210, 120, 118), (236, 160, 150), (250, 204, 190)],
    }
    for name, pal in leaf_pals.items():
        r = np.random.default_rng(sum(name.encode()))
        img = np.zeros((64, 64, 3)) + pal[0]
        light = fbm(64, 64, r, (16, 6), (0.7, 0.3))
        for _ in range(520):
            y, x = r.integers(0, 64), r.integers(0, 64)
            k = int(np.clip(light[y, x] * 3.2 + r.random() * 1.4, 1, 4))
            c = pal[k]
            # little leaf: diamond with a darker underside
            for dy, dx in ((0, 0), (0, 1), (-1, 0), (1, 0), (0, -1), (-1, 1)):
                put(img, y + dy, x + dx, c)
            put(img, y + 2, x, pal[k - 1])
            put(img, y + 1, x + 1, pal[k - 1])
        save(img, name)

    # window: warm lit panes inside a wooden frame (also used as emission)
    img = np.zeros((32, 32, 3))
    img[:] = DARKWOOD[1]
    for (y0, x0) in ((3, 3), (3, 17), (17, 3), (17, 17)):
        for yy in range(12):
            for xx in range(12):
                t = yy / 11
                c = np.array([255, 214, 140]) * (1 - t) + np.array([246, 150, 70]) * t
                if xx == 0 or yy == 0:
                    c = c * 0.8
                img[y0 + yy, x0 + xx] = c
        put(img, y0 + 2, x0 + 8, (255, 244, 210)); put(img, y0 + 3, x0 + 9, (255, 244, 210))
    img[0:2] = DARKWOOD[3]; img[30:32] = DARKWOOD[0]
    save(img, "window")

    # door
    img = np.zeros((64, 32, 3))
    grain = fbm(64, 32, rng, (2, 1), (0.7, 0.3), stretch=(8, 1))
    for x in range(32):
        plank = x // 8
        for y in range(64):
            k = int(np.clip(grain[y, x] * 0.6 + (plank % 2) * 0.25 + 0.1, 0, 0.999) * 4)
            img[y, x] = WOOD[k]
        if x % 8 == 0:
            img[:, x] = DARKWOOD[1]
    img[:3] = DARKWOOD[0]; img[:, :2] = DARKWOOD[0]; img[:, 30:] = DARKWOOD[0]
    for y in (12, 50):
        img[y:y + 3, 2:22] = (60, 58, 62); img[y, 2:22] = (96, 94, 98)
    img[34:37, 24:27] = (220, 180, 90)
    save(img, "door")

    # hay
    v = fbm(32, 32, rng, (1, 1), (0.6, 0.4), stretch=(1, 8))
    img = ramp(np.clip(v * 0.8 + rng.random((32, 32)) * 0.2, 0, 0.999),
               [(150, 110, 44), (186, 146, 60), (216, 178, 86), (236, 206, 120)])
    save(img, "hay")

    # pumpkin skin with ridges (U wraps around)
    x = np.arange(32)
    ridge = (np.cos(x / 32 * 2 * math.pi * 8) * 0.5 + 0.5)[None, :].repeat(32, 0)
    v = np.clip(ridge * 0.75 + fbm(32, 32, rng, (8, 3), (0.6, 0.4)) * 0.25, 0, 0.999)
    save(ramp(v, [(150, 56, 18), (196, 88, 28), (228, 120, 40), (248, 154, 64)]), "pumpkin")

    # awning stripes
    img = np.zeros((32, 32, 3))
    for x in range(32):
        img[:, x] = (224, 104, 50) if (x // 8) % 2 == 0 else (242, 228, 202)
    img *= (0.9 + 0.1 * fbm(32, 32, rng, (4, 2), (0.6, 0.4)))[..., None]
    img[28:] *= 0.85
    save(img, "awning")

    # flower bed: leaves with orange / cream / yellow blossoms
    img = ramp(np.clip(fbm(32, 32, rng, (6, 2), (0.6, 0.4)), 0, 0.999), leaf_pals["leaves_green"])
    for _ in range(26):
        y, x = rng.integers(0, 32), rng.integers(0, 32)
        c = [(240, 126, 52), (250, 214, 170), (246, 190, 70), (232, 92, 56)][rng.integers(0, 4)]
        for dy, dx in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            put(img, y + dy, x + dx, c)
        put(img, y, x, (250, 236, 200)); put(img, y + 2, x, (36, 56, 32))
    save(img, "flowerbed")

    # windmill sail: canvas on a wooden lattice
    img = np.zeros((64, 32, 3))
    v = fbm(64, 32, rng, (8, 3), (0.6, 0.4))
    img[:] = ramp(np.clip(v * 0.5 + 0.45, 0, 0.999), [(214, 200, 176), (230, 218, 196), (242, 234, 216)])
    img[::10] = DARKWOOD[2]; img[:, ::10] = DARKWOOD[2]
    img[:, :2] = DARKWOOD[1]
    save(img, "sail")

    # lantern paper (emissive)
    img = np.zeros((32, 32, 3))
    for y in range(32):
        t = abs(y - 16) / 16
        img[y] = np.array([255, 196, 110]) * (1 - t * 0.35)
    img[::8] *= 0.7
    save(img, "lantern")


# ------------------------------------------------------------------ fx sprites (RGBA)
FX = ROOT / "game/assets/sprites/fx"


def save_fx(img, name):
    FX.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGBA").save(FX / f"{name}.png")


def px(img, y, x, c, a=255):
    h, w = img.shape[:2]
    if 0 <= y < h and 0 <= x < w:
        img[y, x] = (*c, a)


def fx_textures():
    rng = np.random.default_rng(5)
    # grass tufts atlas: 4 variants of 16x16
    img = np.zeros((16, 64, 4))
    for v in range(4):
        ox = v * 16
        nblades = 7 if v != 3 else 9
        for b in range(nblades):
            x = ox + 2 + int(rng.integers(0, 12))
            hgt = int(rng.integers(6, 12 if v != 3 else 15))
            lean = rng.choice([-1, 0, 1])
            for k in range(hgt):
                t = k / hgt
                pal = GRASS if v != 3 else [(150, 120, 50), (180, 150, 64), (206, 178, 86), (226, 202, 116), (240, 220, 140)]
                c = pal[min(4, int(t * 4.5))]
                xx = x + int(round(lean * t * t * 2.5))
                px(img, 15 - k, xx, c)
        if v in (1, 2):
            c = (242, 128, 54) if v == 1 else (250, 232, 196)
            fx_, fy = ox + 8, 4
            for dy, dx in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                px(img, fy + dy, fx_ + dx, c)
            px(img, fy, fx_, (250, 210, 90))
            for k in range(fy + 2, 15):
                px(img, k, fx_, GRASS[1])
    save_fx(img, "grass_tufts")

    # falling leaves atlas: 4 leaves of 8x8
    shape = ["...##...",
             ".#.##.#.",
             ".######.",
             "########",
             ".######.",
             "..####..",
             "...##...",
             "...#...."]
    cols = [((236, 130, 52), (176, 72, 30)), ((214, 70, 48), (140, 36, 30)),
            ((242, 196, 74), (184, 128, 34)), ((176, 110, 60), (118, 70, 40))]
    img = np.zeros((8, 32, 4))
    for v, (c1, c2) in enumerate(cols):
        for y, row in enumerate(shape):
            for x, ch in enumerate(row):
                if ch == "#":
                    px(img, y, v * 8 + x, c2 if (y >= 5 or x == 3 or x == 4 and y > 2) else c1)
    save_fx(img, "leaves")

    # petal (soft pink-orange), sparkle, motes, smoke puff, blob shadow
    img = np.zeros((8, 8, 4))
    for y, row in enumerate(["..####..", ".######.", "########", "########", ".######.", "..####..", "...##...", "........"]):
        for x, ch in enumerate(row):
            if ch == "#":
                px(img, y, x, (252, 196, 170) if y < 3 else (240, 150, 110))
    save_fx(img, "petal")
    img = np.zeros((9, 9, 4))
    for k in range(9):
        a = 255 if abs(k - 4) < 3 else 150
        px(img, 4, k, (255, 240, 200), a); px(img, k, 4, (255, 240, 200), a)
    px(img, 3, 3, (255, 220, 160), 170); px(img, 5, 5, (255, 220, 160), 170)
    px(img, 3, 5, (255, 220, 160), 170); px(img, 5, 3, (255, 220, 160), 170)
    save_fx(img, "sparkle")
    img = np.zeros((4, 4, 4))
    for y in range(4):
        for x in range(4):
            d = abs(x - 1.5) + abs(y - 1.5)
            if d < 2.6:
                px(img, y, x, (255, 236, 180), 255 if d < 1.6 else 120)
    save_fx(img, "mote")
    img = np.zeros((16, 16, 4))
    for y in range(16):
        for x in range(16):
            d = math.hypot(x - 7.5, y - 7.5) / 8
            n = rng.random() * 0.25
            if d + n < 0.95:
                shade = 230 if (x + y) < 14 else 196
                px(img, y, x, (shade, shade - 8, shade - 18), 210 if d < 0.6 else 120)
    save_fx(img, "puff")
    img = np.zeros((32, 32, 4))
    for y in range(32):
        for x in range(32):
            d = math.hypot((x - 15.5) / 16, (y - 15.5) / 16)
            if d < 1:
                a = int(np.clip((1 - d) * 1.6, 0, 1) * 4) / 4 * 150   # stepped, pixel-art falloff
                img[y, x] = (30, 18, 20, a)
    save_fx(img, "blob_shadow")


if __name__ == "__main__":
    tile_textures()
    ground_map()
    fx_textures()
