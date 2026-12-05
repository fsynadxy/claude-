#!/usr/bin/env python3
"""按真实步态关节角度（正向运动学）画 8 帧侧面走路参考图。
每帧给出：支撑腿/摆动腿的 (大腿角, 屈膝角, 脚掌角)，角度单位度；
大腿角以竖直向下为 0、向前为正；脚掌角脚尖上翘为正。最低的脚点贴地，髋部起伏自然算出。"""
import math, sys
from PIL import Image, ImageDraw

W, H = 2752, 1536
cols, rows = 4, 2
cw, ch = W // cols, H // rows
S = 640.0
L = 0.235 * S                     # 大腿 = 小腿
BG = (255, 255, 255)
NEAR, FAR = (120, 124, 130), (196, 199, 204)
BODY = (165, 168, 174)
GROUND = (215, 215, 215)

# (支撑腿 θ, κ, 脚) , (摆动腿 θ, κ, 脚), 近侧手臂摆角
HALF = [
    ((25, 0, 12), (-15, 35, -45), -16),   # 1 contact：前脚跟着地（腿伸直），后脚脚尖蹬地
    ((18, 14, 0), (-6, 45, -28), -8),     # 2 loading：前脚踩实，膝盖微屈缓冲；后脚离地
    ((0, 4, 0), (20, 50, -12), 0),        # 3 mid-stance：支撑腿伸直在身体正下方；摆动腿屈膝经过
    ((-15, 4, -16), (28, 14, 6), 8),      # 4 terminal：支撑腿在后、脚跟抬起；摆动腿向前伸直准备落地
]
frames = []
for st, sw, arm in HALF:                  # 前半周期：近侧（右）腿支撑
    frames.append(dict(near=st, far=sw, arm=arm))
for st, sw, arm in HALF:                  # 后半周期：远侧（左）腿支撑
    frames.append(dict(near=sw, far=st, arm=-arm))

def fk(hip, leg):
    th, kn, fa = leg
    t = math.radians(th)
    s = math.radians(th - kn)
    knee = (hip[0] + L * math.sin(t), hip[1] + L * math.cos(t))
    ankle = (knee[0] + L * math.sin(s), knee[1] + L * math.cos(s))
    a = math.radians(fa)
    pts = [(-0.035, -0.035), (0.02, -0.035), (0.05, 0.0), (0.12, 0.012), (0.12, 0.04), (-0.035, 0.04)]
    foot = []
    for px, py in pts:
        x, y = px * S, py * S
        foot.append((ankle[0] + x * math.cos(a) + y * math.sin(a), ankle[1] - x * math.sin(a) + y * math.cos(a)))
    return knee, ankle, foot

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

def seg(p, q, col, w):
    d.line([p, q], fill=col, width=int(w))
    r = w / 2
    d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=col)

for i, f in enumerate(frames):
    cx0, cy0 = (i % cols) * cw, (i // cols) * ch
    ground = cy0 + ch * 0.93
    hip0 = (cx0 + cw * 0.5, 0.0)
    kn, an, fn = fk(hip0, f["near"])
    kf, af, ff = fk(hip0, f["far"])
    low = max(p[1] for p in fn + ff)
    dy = ground - low
    hip = (hip0[0], dy)
    kn, an, fn = fk(hip, f["near"])
    kf, af, ff = fk(hip, f["far"])
    top = hip[1] - 0.5 * S
    sh = (hip[0] + 0.01 * S, top + 0.27 * S)
    def arm(deg):
        a = math.radians(deg)
        e = (sh[0] + math.sin(a) * 0.15 * S, sh[1] + math.cos(a) * 0.15 * S)
        w2 = (e[0] + math.sin(a + 0.3) * 0.13 * S, e[1] + math.cos(a + 0.3) * 0.13 * S)
        return e, w2
    d.line([(cx0 + 30, ground), (cx0 + cw - 30, ground)], fill=GROUND, width=3)
    # 远侧：手臂、腿、靴子
    e, w2 = arm(-f["arm"])
    seg(sh, e, FAR, 0.04 * S); seg(e, w2, FAR, 0.036 * S)
    seg(hip, kf, FAR, 0.055 * S); seg(kf, af, FAR, 0.045 * S); d.polygon(ff, fill=FAR)
    # 近侧腿
    seg(hip, kn, NEAR, 0.055 * S); seg(kn, an, NEAR, 0.045 * S); d.polygon(fn, fill=NEAR)
    # 身体：躯干、裙子（盖住大腿）、头 + 鼻尖朝右
    waist = top + 0.37 * S
    d.rounded_rectangle([hip[0] - 0.07 * S, top + 0.21 * S, hip[0] + 0.08 * S, waist], radius=int(0.03 * S), fill=BODY)
    hem = hip[1] + 0.19 * S
    sway = (f["near"][0] - f["far"][0]) * 0.0012 * S
    d.polygon([(hip[0] - 0.09 * S, waist), (hip[0] + 0.1 * S, waist), (hip[0] + 0.21 * S + sway, hem), (hip[0] - 0.23 * S + sway, hem)], fill=BODY)
    hr = 0.1 * S
    hc = (hip[0] + 0.01 * S, top + hr)
    d.ellipse([hc[0] - hr, hc[1] - hr, hc[0] + hr, hc[1] + hr], fill=BODY)
    d.polygon([(hc[0] + hr * 0.9, hc[1] - hr * 0.1), (hc[0] + hr * 1.25, hc[1] + hr * 0.15), (hc[0] + hr * 0.9, hc[1] + hr * 0.3)], fill=BODY)
    # 近侧手臂
    e, w2 = arm(f["arm"])
    seg(sh, e, NEAR, 0.04 * S); seg(e, w2, NEAR, 0.036 * S)

out = sys.argv[1] if len(sys.argv) > 1 else "pose_guide_walk.png"
img.save(out)
# 预览动图：逐格裁切
cells = [img.crop(((i % cols) * cw, (i // cols) * ch, (i % cols + 1) * cw, (i // cols + 1) * ch)).resize((cw // 2, ch // 2)) for i in range(8)]
cells[0].save(out.replace(".png", "_anim.gif"), save_all=True, append_images=cells[1:], duration=120, loop=0)
print("ok")
