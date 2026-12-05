#!/usr/bin/env python3
"""把若干帧统一到同一身高、同一画布，按“头顶↔脚中间”插值的对齐点排好。
usage: compose.py OUTDIR PREFIX MODE t0:file0 t1:file1 ...
MODE=each   每帧单独缩放到统一身高（站姿帧）
MODE=common 所有帧用同一个缩放系数（走路帧，保留上下起伏）
t: 0 = 按头顶对齐（侧面），1 = 按两脚中间对齐（正面）"""
import sys, os, json
import numpy as np
from PIL import Image
CHAR, PAD, H = 998, 9, 1024
outdir, prefix, mode = sys.argv[1:4]
items = [(float(a.split(':', 1)[0]), a.split(':', 1)[1]) for a in sys.argv[4:]]
os.makedirs(outdir, exist_ok=True)
crops = []
for t, fn in items:
    im = Image.open(fn).convert('RGBA')
    a = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(a > 128)
    crops.append((t, im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))))
common = CHAR / max(c.height for _, c in crops)
frames = []
for t, c in crops:
    s = CHAR / c.height if mode == 'each' else common
    c = c.convert('RGBa').resize((max(1, round(c.width * s)), max(1, round(c.height * s))), Image.LANCZOS).convert('RGBA')
    a = np.asarray(c)[..., 3] > 128
    ys, xs = np.nonzero(a)
    h = ys.max() - ys.min()
    head = xs[ys < ys.min() + h * 0.07].mean()
    feet = xs[ys > ys.max() - h * 0.06].mean()
    frames.append((c, head * (1 - t) + feet * t))
left = max(ax for c, ax in frames) + 6
right = max(c.width - ax for c, ax in frames) + 6
W = int(left + right)
names = []
for i, (c, ax) in enumerate(frames):
    can = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    can.paste(c, (int(round(left - ax)), H - 1 - PAD - c.height + 1), c)
    name = f'{prefix}_{i:02d}.png'
    can.save(os.path.join(outdir, name))
    names.append(name)
print(json.dumps({"frames": names, "anchor_x_px": round(left, 1), "width_px": W, "scale": round(common, 4)}))
