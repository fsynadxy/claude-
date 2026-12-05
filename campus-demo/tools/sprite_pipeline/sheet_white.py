#!/usr/bin/env python3
"""白底精灵表：粗切帧 → 每帧用 rembg isnet-anime 抠图 → 去白边 → 按脚底/头顶对齐 → 透明 PNG + 预览。
usage: sheet_white.py SHEET OUTDIR NAME [frames=8] [target_h=1024] [rows=2]"""
import sys, os
import numpy as np
from PIL import Image
from scipy import ndimage
from rembg import new_session, remove

sheet, outdir, name = sys.argv[1:4]
expect = int(sys.argv[4]) if len(sys.argv) > 4 else 8
target_h = int(sys.argv[5]) if len(sys.argv) > 5 else 1024
nrows = int(sys.argv[6]) if len(sys.argv) > 6 else 2
os.makedirs(outdir, exist_ok=True)
src = Image.open(sheet).convert("RGB")
a = np.asarray(src).astype(np.float32)
rough = (255.0 - a.min(axis=2)) > 28
rough = ndimage.binary_opening(rough, iterations=2)
Hh = rough.shape[0]
prof = rough.sum(axis=1).astype(np.float64)
cuts = []
for k in range(1, nrows):
    lo, hi = int(Hh * (k / nrows - 0.15)), int(Hh * (k / nrows + 0.15))
    cuts.append(lo + int(np.argmin(ndimage.uniform_filter1d(prof[lo:hi], 9))))
blob = ndimage.binary_dilation(rough, iterations=30)
for c in cuts:
    blob[c - 1:c + 2] = False
lab, n = ndimage.label(blob)
sizes = ndimage.sum(rough, lab, range(1, n + 1))
keep = [i + 1 for i in np.argsort(-sizes)[:expect]]
boxes = []
for k in keep:
    ys, xs = np.nonzero((lab == k) & rough)
    boxes.append([ys.min(), ys.max(), xs.min(), xs.max()])
# 阅读顺序
boxes.sort(key=lambda b: (b[0] + b[1]) / 2)
rows, cur = [], []
for b in boxes:
    if cur and abs((b[0] + b[1]) / 2 - (cur[0][0] + cur[0][1]) / 2) > (b[1] - b[0]) * 0.5:
        rows.append(cur); cur = []
    cur.append(b)
rows.append(cur)
ordered = [b for r in rows for b in sorted(r, key=lambda b: b[2])]
print("frames", len(ordered), "rows", [len(r) for r in rows])

sess = new_session("isnet-anime")
frames = []
for i, (y0, y1, x0, x1) in enumerate(ordered):
    m = 40
    Y0, Y1, X0, X1 = max(0, y0 - m), min(a.shape[0], y1 + m), max(0, x0 - m), min(a.shape[1], x1 + m)
    crop = src.crop((X0, Y0, X1, Y1))
    cut = np.asarray(remove(crop, session=sess)).astype(np.float32)
    al = cut[..., 3] / 255.0
    rgb = np.asarray(crop).astype(np.float32)
    # 头发卷曲围出来的封闭空隙：纯白中性色、且四周大部分是橙色头发 → 判为背景挖掉（眼白周围是皮肤/睫毛，会保留）
    mn, mx = rgb.min(axis=2), rgb.max(axis=2)
    white = (mn > 236) & ((mx - mn) < 12)
    wl, wn = ndimage.label(white)
    holes = np.zeros_like(white)
    for k in range(1, wn + 1):
        comp = wl == k
        area = comp.sum()
        if area < 30 or area > 200000:
            continue
        ring = ndimage.binary_dilation(comp, iterations=12) & ~ndimage.binary_dilation(comp, iterations=2)
        rr = rgb[ring]
        if len(rr) == 0:
            continue
        orange = ((rr[:, 0] - rr[:, 2]) > 70) & (rr[:, 0] > 170)
        if orange.mean() > 0.5:
            holes |= comp
    if holes.any():
        hard = ndimage.binary_dilation(holes, iterations=1)
        al = np.where(hard, 0.0, al)
        print("  filled hair gaps px:", int(holes.sum()))
    # 去白边：把半透明像素里混进去的白色还原掉
    aa = np.clip(al, 1e-3, 1.0)
    fg = (rgb - (1.0 - aa)[..., None] * 255.0) / aa[..., None]
    rgb = np.where((al > 0.02)[..., None] & (al < 0.98)[..., None], np.clip(fg, 0, 255), rgb)
    # 只保留最大的连通区域（去掉杂点）
    msk = al > 0.5
    l2, n2 = ndimage.label(msk)
    if n2 > 1:
        big = np.argmax(ndimage.sum(msk, l2, range(1, n2 + 1))) + 1
        keepm = ndimage.binary_dilation(l2 == big, iterations=6)
        al = np.where(keepm, al, 0.0)
        msk = al > 0.5
    ys, xs = np.nonzero(msk)
    top, bot = ys.min(), ys.max()
    headx = xs[ys < top + (bot - top) * 0.07].mean()
    frames.append(dict(rgba=np.dstack([rgb, al * 255.0]).clip(0, 255).astype(np.uint8), top=top, bot=bot, left=xs.min(), right=xs.max(), headx=headx))
    print("frame", i, "height", bot - top)

left = max(f["headx"] - f["left"] for f in frames)
right = max(f["right"] - f["headx"] for f in frames)
up = max(f["bot"] - f["top"] for f in frames)
pad = 12
W = int(left + right + pad * 2) + 2
H = int(up + pad * 2) + 2
scale = target_h / H
outs = []
for i, f in enumerate(frames):
    canvas = np.zeros((H, W, 4), np.uint8)
    sub = f["rgba"][f["top"]:f["bot"] + 1, f["left"]:f["right"] + 1]
    ox = int(round(pad + left - (f["headx"] - f["left"])))
    oy = H - pad - sub.shape[0]
    canvas[oy:oy + sub.shape[0], ox:ox + sub.shape[1]] = sub
    im = Image.fromarray(canvas, "RGBA").convert("RGBa").resize((max(1, int(W * scale)), target_h), Image.LANCZOS).convert("RGBA")
    im.save(os.path.join(outdir, f"{name}_{i:02d}.png"))
    outs.append(im)
ph = 320
gif = []
for im in outs:
    bg = Image.new("RGBA", im.size, (120, 140, 165, 255))
    bg.alpha_composite(im)
    gif.append(bg.convert("RGB").resize((int(im.width * ph / im.height), ph), Image.LANCZOS))
gif[0].save(os.path.join(outdir, f"{name}_preview.gif"), save_all=True, append_images=gif[1:], duration=115, loop=0)
strip = Image.new("RGB", (gif[0].width * len(gif), ph), "white")
for i, g in enumerate(gif):
    strip.paste(g, (i * g.width, 0))
strip.save(os.path.join(outdir, f"{name}_strip.jpg"))
print("canvas", W, H, "->", outs[0].size)
