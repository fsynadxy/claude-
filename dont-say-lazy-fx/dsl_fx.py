#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Don't say "lazy" —— 聚 · 散  动态歌词字幕（v3，单语）

  python3 dsl_fx.py build  lyrics_timed.txt --video src.mp4 -o out.ass
  python3 dsl_fx.py burn   lyrics_timed.txt -i src.mp4 -o out.mp4 [--start 60 --dur 20]

设计：
  · 动效词汇表（入场 / 退场成对）：
      聚拢 gather ↔ 飘散 scatter        旋涡 swirl ↔ 卷走 vortex       粒子凝聚 particles ↔ 化尘 dust
      波浪 wave ↔ 上浮 float            景深 zoom ↔ 穿镜 zoomout        坠落 drop ↔ 落下 fall
      滑入 slide ↔ 风吹 wind            翻牌 flip ↔ 翻走 flipout        书写 write ↔ 擦除 wipe
      墨晕 ink ↔ 墨散 inkout            弧行 orbit ↔ 弧去 orbitout      解码 scramble ↔ 飘散 scatter
    每句由“导演”按句子性格 + 排版形状 + 不重复原则挑选。
  · 缓动位移：给字设一个极远的旋转中心（4 万像素外），绕它转零点几度 ≈ 直线平移，
    而 \\t 的加速参数就成了缓动曲线 —— 让 ASS 也能做 ease-in / ease-out 和回弹。
  · 字体随句性格：主歌 Klee One（铅笔手写）、四字熟语句 明朝、副歌 M PLUS 1 粗黑 + Montserrat、
    lazy / crazy 用 Dancing Script 花体。
  · 排版：按画面留白自动选位（横排 / 竖排 / 拱形弧 / 微笑弧 / 副歌双行海报），亮暗自适应配色。
  · 停留时整句轻微水波起伏；演唱时逐字从左到右（竖排从上到下）扫亮。
  · 关键词语义动效：lazy 犯困躺倒、crazy 乱抖、見えない 空心、バタ足 扑腾、ピッチ 走音、赤点 红点、
    美 孔雀开屏、砕け/割れた 碎裂、全力 重击、七変化 变色、眠って 打瞌睡 …

歌词表：start | end | layout | 文本（/ 分音节，<厘秒> 为时长；“他人（ひと）”括号为注音）
"""
import argparse
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import unicodedata

# ════════════════════════════════════════════════════════════════════
#  配色（克制：白 / 墨为主）
# ════════════════════════════════════════════════════════════════════
INK = "2A2536"
PAPER = "FBF8F3"
ACC = ["E2A6B4", "9DBBD6", "B4CDB0", "E6CF9F", "B9A9D0"]
RED = "C9574F"

FONTSET = {
    "hand": ("Klee One SemiBold", False),      # 铅笔手写
    "mincho": ("Noto Serif CJK JP", True),     # 明朝
    "gothic": ("M PLUS 1 ExtraBold", False),   # 粗黑
    "sans": ("Montserrat", True),              # 英文无衬线
    "script": ("Dancing Script", True),        # 花体
}
SIZE_K = {"hand": 1.0, "mincho": 1.02, "gothic": 1.0, "sans": 0.92, "script": 1.0}

CFG = {"res": (1920, 1080), "offset": 0, "title": "", "title_sub": "", "title_time": None, "end_time": None,
       "seed": 11}


def W():
    return CFG["res"][0]


def H():
    return CFG["res"][1]


def col(rgb):
    return "&H%s%s%s&" % (rgb[4:6], rgb[2:4], rgb[0:2])


def al(v):
    return "&H%02X&" % max(0, min(255, int(v)))


def ts(ms):
    cs = max(0, int(round(ms / 10.0)))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return "%d:%02d:%02d.%02d" % (h, m, s, cs)


def f(v):
    v = round(v, 2)
    return ("%d" % v) if v == int(v) else ("%.2f" % v).rstrip("0").rstrip(".")


def f4(v):
    v = round(v, 4)
    return ("%d" % v) if v == int(v) else ("%.4f" % v).rstrip("0").rstrip(".")


def esc(s):
    return s.replace("\\", "＼").replace("{", "｛").replace("}", "｝")


# ════════════════════════════════════════════════════════════════════
#  字体度量（libass：usWinAscent+usWinDescent = \fs）
# ════════════════════════════════════════════════════════════════════
def _sfnt_metrics(path, index):
    try:
        data = open(path, "rb").read()
        base = 0
        if data[:4] == b"ttcf":
            n = struct.unpack(">I", data[8:12])[0]
            i = min(index, n - 1)
            base = struct.unpack(">I", data[12 + 4 * i:16 + 4 * i])[0]
        ntab = struct.unpack(">H", data[base + 4:base + 6])[0]
        tabs = {}
        for i in range(ntab):
            rec = data[base + 12 + 16 * i: base + 28 + 16 * i]
            tabs[rec[:4]] = struct.unpack(">I", rec[8:12])[0]
        upm = struct.unpack(">H", data[tabs[b"head"] + 18: tabs[b"head"] + 20])[0]
        o = tabs[b"OS/2"]
        wa, wd = struct.unpack(">HH", data[o + 74: o + 78])
        return upm, wa + wd
    except Exception:
        return None


class Font:
    def __init__(self, name, bold):
        self.pil, self.k, self.cache = None, 0.70, {}
        try:
            out = subprocess.run(["fc-match", "-f", "%{file}\t%{index}", name + (":bold" if bold else "")],
                                 capture_output=True, text=True, timeout=10).stdout
            path, idx = out.split("\t")
            idx = int(idx or 0)
            m = _sfnt_metrics(path, idx)
            if m:
                self.k = m[0] / float(m[1])
            from PIL import ImageFont
            self.pil = ImageFont.truetype(path, 1000, index=idx)
        except Exception:
            self.pil = None

    def adv(self, ch, fs):
        if ch not in self.cache:
            if self.pil is not None:
                self.cache[ch] = self.pil.getlength(ch) / 1000.0
            else:
                self.cache[ch] = 1.0 if is_wide(ch) else (0.3 if ch == " " else 0.6)
        return self.cache[ch] * self.k * fs


FONTS = {}


def font(key):
    if key not in FONTS:
        FONTS[key] = Font(*FONTSET[key])
    return FONTS[key]


def is_wide(ch):
    return unicodedata.east_asian_width(ch) in ("W", "F")


def is_kanji(ch):
    return "\u4e00" <= ch <= "\u9fff" or ch in "々〆"


# ════════════════════════════════════════════════════════════════════
#  输出 & 图形 & 运动学
# ════════════════════════════════════════════════════════════════════
EVENTS = []


def ev(layer, t1, t2, style, text):
    if t2 - t1 >= 10:
        EVENTS.append((int(t1), layer, int(t2), style, text))


def draw(layer, t1, t2, tags, shape):
    ev(layer, t1, t2, "FX", "{\\bord0\\shad0%s\\p1}%s" % (tags, shape))


def shape_rect(w, h):
    return "m 0 0 l %s 0 %s %s 0 %s" % (f(w), f(w), f(h), f(h))


def shape_circle(r):
    c = r * 0.5523
    return ("m 0 %s b %s %s %s %s %s 0 b %s %s %s %s 0 %s b %s %s %s %s %s 0 b %s %s %s %s 0 %s"
            % tuple(f(v) for v in (-r, c, -r, r, -c, r, r, c, c, r, r, -c, r, -r, c, -r, -r, -c, -c, -r, -r)))


def shape_petal(s):
    return "m 0 %s b %s %s %s %s 0 %s b %s %s %s %s 0 %s" % tuple(
        f(v * s) for v in (-1, 0.6, -0.6, 0.6, 0.6, 1, -0.6, 0.6, -0.6, -0.6, -1))


FAR = 40000.0


def rot_pt(px, py, ox, oy, deg):
    """libass 的 \\frz：屏幕上逆时针（y 向下）"""
    th = math.radians(deg)
    vx, vy = px - ox, py - oy
    return ox + vx * math.cos(th) + vy * math.sin(th), oy - vx * math.sin(th) + vy * math.cos(th)


def ease_org(px, py, qx, qy):
    """返回 (ox, oy, θ)：把位于 P 的字绕极远的 O 转 θ 度，就落在 Q。θ 很小，字本身几乎不转。"""
    dx, dy = qx - px, qy - py
    d = math.hypot(dx, dy)
    if d < 0.3:
        return px, py - FAR, 0.0
    nx, ny = -dy / d, dx / d
    ox, oy = px + nx * FAR, py + ny * FAR
    th = math.degrees(d / FAR)
    best = None
    for s in (1, -1):
        x, y = rot_pt(px, py, ox, oy, s * th)
        e = math.hypot(x - qx, y - qy)
        if best is None or e < best[0]:
            best = (e, s * th)
    return ox, oy, best[1]


def ease_in(x, y, x0, y0, T, acc=0.35):
    """入场：从 (x0,y0) 缓动到 (x,y)。返回 (place, anim)"""
    ox, oy, th = ease_org(x, y, x0, y0)
    return "\\pos(%s,%s)\\org(%s,%s)" % (f(x), f(y), f(ox), f(oy)), "\\frz%s\\t(0,%d,%s,\\frz0)" % (f4(th), T, f(acc))


def ease_out(x, y, x1, y1, T, acc=1.8, t0=0):
    """退场：从 (x,y) 缓动到 (x1,y1)"""
    ox, oy, th = ease_org(x, y, x1, y1)
    return "\\pos(%s,%s)\\org(%s,%s)" % (f(x), f(y), f(ox), f(oy)), "\\t(%d,%d,%s,\\frz%s)" % (t0, t0 + T, f(acc), f4(th))


# ════════════════════════════════════════════════════════════════════
#  画面分析
# ════════════════════════════════════════════════════════════════════
class Scene:
    GW, GH, FPS = 160, 90, 5

    def __init__(self, video):
        import numpy as np
        cache = os.path.splitext(video)[0] + ".scene160x90.gray"
        if not os.path.exists(cache):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", video, "-vf",
                            "fps=%d,scale=%d:%d:flags=area,format=gray" % (self.FPS, self.GW, self.GH),
                            "-f", "rawvideo", cache], check=True)
        a = np.fromfile(cache, dtype=np.uint8)
        n = a.size // (self.GW * self.GH)
        a = a[:n * self.GW * self.GH].reshape(n, self.GH, self.GW).astype(np.float32)
        busy = np.zeros_like(a)
        busy[:, :, :-1] += np.abs(np.diff(a, axis=2))
        busy[:, :-1, :] += np.abs(np.diff(a, axis=1))
        k = busy.copy()
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k += np.roll(np.roll(busy, dy, axis=1), dx, axis=2)
        busy = k / 5.0
        self.n = n
        self.norm = float(busy.mean()) or 1.0
        z = np.zeros((1, self.GH, self.GW), np.float32)
        self.cb = np.concatenate([z, np.cumsum(busy, axis=0, dtype=np.float32)])
        self.cl = np.concatenate([z, np.cumsum(a, axis=0, dtype=np.float32)])

    def stats(self, t1, t2, box):
        i1 = int(max(0, min(self.n - 1, t1 / 1000.0 * self.FPS)))
        i2 = int(max(i1 + 1, min(self.n, t2 / 1000.0 * self.FPS + 1)))
        sx, sy = self.GW / float(W()), self.GH / float(H())
        x1, y1 = int(max(0, box[0] * sx)), int(max(0, box[1] * sy))
        x2, y2 = int(min(self.GW, math.ceil(box[2] * sx))), int(min(self.GH, math.ceil(box[3] * sy)))
        if x2 <= x1 or y2 <= y1:
            return 9.0, 128.0
        b = (self.cb[i2, y1:y2, x1:x2] - self.cb[i1, y1:y2, x1:x2]).mean() / (i2 - i1)
        l = (self.cl[i2, y1:y2, x1:x2] - self.cl[i1, y1:y2, x1:x2]).mean() / (i2 - i1)
        return float(b) / self.norm, float(l)


# ════════════════════════════════════════════════════════════════════
#  歌词行
# ════════════════════════════════════════════════════════════════════
SMALL = set("ゃゅょっぁぃぅぇぉゎャュョッァィゥェォヮヵヶ")
ROT_V = set("ー〜～…‥「」『』（）()-—")
PUNCT_V = set("、。，．")
IDIOMS = ["従順忠実", "重々承知", "前途洋々", "一生懸命", "絶体絶命", "発展途中", "臨機応変", "七変化", "五臓六腑",
          "満身邁進", "願望", "多発", "全能感", "下方修正"]

KEYWORDS = [
    ("lazy", "lazy", 1.8), ("crazy", "crazy", 1.75), ("見えない", "hollow", 1.0), ("バタ足", "paddle", 1.0),
    ("ピッチ", "pitch", 1.0), ("赤点", "redpoint", 1.0), ("美", "fan", 1.35), ("眠って", "sleep", 1.0),
    ("砕け", "shatter", 1.0), ("割れた", "crack", 1.0), ("全力", "power", 1.2), ("七変化", "seven", 1.12),
    ("翼", "wing", 1.0), ("休憩", "rest", 1.0),
]
NO_FLOAT = {"lazy", "crazy", "paddle", "pitch", "wing", "rest", "sleep", "seven"}


class G:
    __slots__ = ("ch", "u", "fs", "w", "font", "fx", "kw_i", "wordk", "wordend", "x", "y", "rot", "arc",
                 "order", "k", "kend", "j")


class Line:
    def __init__(self, idx, S, E, layout, text):
        self.idx, self.S, self.E, self.layout_req, self.text = idx, S, E, layout, text
        self.rng = random.Random(CFG["seed"] * 1000 + idx)
        self.accent = ACC[idx % len(ACC)]
        self.parse()

    def parse(self):
        units, rubies = [], []
        for part in self.text.split("/"):
            m = re.match(r"^(.*?)(?:<(\d+)>)?((?:（[^）]*）)?)$", part)
            txt, cs, rb = m.group(1), m.group(2), m.group(3)
            if txt == "" and not rb:
                continue
            units.append([txt, int(cs) * 10 if cs else None])
            if rb:
                rubies.append((len(units) - 1, rb[1:-1]))
        known = sum(c for _, c in units if c is not None)
        free = [i for i, (_, c) in enumerate(units) if c is None]
        rest = max(0, (self.E - self.S) - known)
        t = self.S
        self.units = []
        for txt, c in units:
            d = c if c is not None else (rest / len(free) if free else 0)
            self.units.append((txt, t, t + d))
            t += d
        self.glyphs = []
        for ui, (txt, s, e) in enumerate(self.units):
            n = max(1, len([c for c in txt if c.strip()]))
            j = 0
            for c in txt:
                g = G()
                g.ch, g.u, g.fx, g.kw_i, g.wordk, g.wordend, g.arc, g.rot = c, ui, None, 0, None, None, None, 0
                g.k = s + (e - s) * j / n if not c.isascii() else s
                g.kend = s + (e - s) * (j + 1) / n if not c.isascii() else e
                if c.strip():
                    j += 1
                self.glyphs.append(g)
        plain = "".join(g.ch for g in self.glyphs)
        self.plain = plain
        for word, fx, _ in KEYWORDS:
            for m in re.finditer(re.escape(word), plain):
                if m.start() > 0 and plain[m.start() - 1].isascii() and plain[m.start() - 1].isalpha():
                    continue
                gs = self.glyphs[m.start():m.end()]
                for i, g in enumerate(gs):
                    g.fx, g.kw_i, g.wordk, g.wordend = fx, i, gs[0].k, gs[-1].kend
        self.rubies = []
        for ui, rb in rubies:
            gi = [i for i, g in enumerate(self.glyphs) if g.u == ui]
            end = st = gi[-1]
            while st - 1 >= 0 and is_kanji(self.glyphs[st - 1].ch):
                st -= 1
            self.rubies.append((st, end, rb))
        low = plain.lower()
        self.hook = "please don't say" in low
        if self.hook:
            self.role = "hook"
        elif "crazy" in low:
            self.role = "punch"
        else:
            core = [c for c in plain if c.strip()]
            kr = sum(1 for c in core if is_kanji(c)) / float(max(1, len(core)))
            self.role = "mincho" if (any(w in plain for w in IDIOMS) or kr >= 0.6) else "hand"
        for g in self.glyphs:
            if g.ch.isascii() and g.ch.strip():
                g.font = "script" if g.fx in ("lazy", "crazy") else "sans"
            elif self.role in ("hook", "punch"):
                g.font = "gothic"
            else:
                g.font = self.role
        self.has_fx = any(g.fx for g in self.glyphs)
        self.n_latin = sum(1 for g in self.glyphs if g.ch.isascii() and g.ch.isalpha())

    @property
    def vis(self):
        return [g for g in self.glyphs if g.ch.strip()]

    # ── 尺寸 ──
    def sizes(self, base):
        for g in self.glyphs:
            sc = 1.0
            for _, fx, s in KEYWORDS:
                if g.fx == fx:
                    sc = s
            g.fs = int(base * sc * SIZE_K.get(g.font, 1.0))
            g.w = font(g.font).adv(g.ch, g.fs) if g.ch != " " else base * 0.32

    # ── 形状 ──
    def place_h(self, align, ax, yc):
        if self.hook and '"' in self.plain:
            return self.place_stack(align, ax, yc)
        base = 62 if self.role == "punch" else (60 if self.role == "mincho" else 58)
        for _ in range(3):
            self.sizes(base)
            total = sum(g.w for g in self.glyphs) + 3 * (len(self.glyphs) - 1)
            if total <= W() - 240:
                break
            base = int(base * (W() - 240) / total)
        self.base = base
        x = ax if align == "left" else (ax - total if align == "right" else ax - total / 2)
        ybot = yc + base / 2
        for i, g in enumerate(self.glyphs):
            g.x, g.y, g.rot, g.arc, g.order = x + g.w / 2, ybot - g.fs / 2, 0, None, i
            x += g.w + 3
        top = min(g.y - g.fs / 2 for g in self.glyphs) - (base * 0.5 if self.rubies else 0)
        xs = [g.x - g.w / 2 for g in self.glyphs] + [g.x + g.w / 2 for g in self.glyphs]
        self.box = (min(xs) - 24, top - 18, max(xs) + 24, ybot + 22)
        self.orient, self.center = "h", ((min(xs) + max(xs)) / 2, yc)

    def place_stack(self, align, ax, yc):
        q = next(i for i, g in enumerate(self.glyphs) if g.ch == '"')
        rows = [self.glyphs[:q], self.glyphs[q:]]
        base = 60
        self.base = base
        self.sizes(base)
        for r, k in ((rows[0], 0.72), (rows[1], 1.15)):
            for g in r:
                g.fs = int(g.fs * k)
                g.w = font(g.font).adv(g.ch, g.fs) if g.ch != " " else g.fs * 0.32
        h0 = max(g.fs for g in rows[0])
        h1 = max(g.fs for g in rows[1])
        top = (yc - base / 2) if yc < H() / 2 else (yc + base / 2 - h0 - h1 + 8)
        ybots = [top + h0, top + h0 + h1 - 8]
        indent = [0, base * 0.9]
        xs_all, order = [], 0
        self.rows = []
        for r, row in enumerate(rows):
            total = sum(g.w for g in row) + 3 * (len(row) - 1)
            if align == "left":
                x = ax + indent[r]
            elif align == "right":
                x = ax - total - indent[1 - r]
            else:
                x = ax - total / 2 + (indent[r] - base * 0.45)
            x_start = x
            for g in row:
                g.x, g.y, g.rot, g.arc, g.order = x + g.w / 2, ybots[r] - g.fs / 2, 0, None, order
                order += 1
                x += g.w + 3
                xs_all += [g.x - g.w / 2, g.x + g.w / 2]
            self.rows.append((x_start, x, ybots[r]))
        self.box = (min(xs_all) - 24, top - 16, max(xs_all) + 24, ybots[1] + 18)
        self.orient, self.center = "h", ((min(xs_all) + max(xs_all)) / 2, (top + ybots[1]) / 2)

    def place_v(self, xc, ytop):
        base = 54
        self.sizes(base)
        self.base = base
        y = ytop
        for i, g in enumerate(self.glyphs):
            slot = base * 0.45 if g.ch == " " else (g.w if g.ch.isascii() else g.fs)
            g.x, g.y, g.rot, g.arc, g.order = xc, y + slot / 2, 0, None, i
            if g.ch.isascii() or g.ch in ROT_V:
                g.rot = -90
            if g.ch in SMALL:
                g.x += g.fs * 0.1
                g.y -= g.fs * 0.1
            if g.ch in PUNCT_V:
                g.x += g.fs * 0.32
                g.y -= g.fs * 0.32
            y += slot + 5
        maxfs = max(g.fs for g in self.glyphs)
        self.box = (xc - maxfs / 2 - 22 - (base * 0.5 if self.rubies else 0), ytop - 16, xc + maxfs / 2 + 22, y + 10)
        self.orient, self.center, self.vlen = "v", (xc, (ytop + y) / 2), y - ytop

    def place_arc(self, cx, yedge, up):
        """up=True：拱形（圆心在下方，字排在圆顶）；False：微笑弧（圆心在上方）"""
        base = 58
        self.sizes(base)
        self.base = base
        total = sum(g.w for g in self.glyphs) + 3 * (len(self.glyphs) - 1)
        R = max(1100.0, total * 1.25)
        oy = yedge + R if up else yedge - R
        s = -total / 2
        xs, ys = [], []
        for i, g in enumerate(self.glyphs):
            mid = s + g.w / 2
            s += g.w + 3
            ang = math.degrees(mid / R) * (-1 if up else 1)
            px, py = cx, yedge
            g.arc = (px, py, cx, oy, ang)
            g.x, g.y = rot_pt(px, py, cx, oy, ang)
            g.rot, g.order = 0, i
            xs += [g.x - g.fs / 2, g.x + g.fs / 2]
            ys += [g.y - g.fs / 2, g.y + g.fs / 2]
        self.box = (min(xs) - 20, min(ys) - 20, max(xs) + 20, max(ys) + 20)
        self.orient, self.center, self.R = "arc", (cx, (min(ys) + max(ys)) / 2), R

    CANDS = {
        "bl": ("h", "left", 120, 0.845), "br": ("h", "right", -120, 0.845), "bc": ("h", "center", 0.5, 0.865),
        "tl": ("h", "left", 120, 0.15), "tr": ("h", "right", -120, 0.15), "tc": ("h", "center", 0.5, 0.125),
        "ml": ("h", "left", 120, 0.5), "mr": ("h", "right", -120, 0.5),
        "vl": ("v", None, 112, 0.1), "vr": ("v", None, -112, 0.1),
        "at": ("arc", True, 0.5, 0.11), "ab": ("arc", False, 0.5, 0.9),
    }
    PRIOR = {"bl": 0.0, "br": 0.0, "bc": 0.22, "tl": 0.1, "tr": 0.1, "tc": 0.3, "ml": 0.5, "mr": 0.5,
             "vl": 0.08, "vr": 0.08, "at": 0.02, "ab": 0.05}

    def apply(self, name):
        o, a, x, y = self.CANDS[name]
        if o == "h":
            ax = x if a == "left" else (W() + x if a == "right" else W() * x)
            self.place_h(a, ax, H() * y)
        elif o == "v":
            self.place_v(x if x > 0 else W() + x, H() * y)
        else:
            self.place_arc(W() * x, H() * y, a)
        self.layout = name

    def v_ok(self):
        if self.hook or self.n_latin > 6:
            return False
        self.place_v(100, 100)
        return self.vlen <= H() * 0.8

    def arc_ok(self):
        n = len(self.vis)
        return (not self.hook and self.role != "punch" and not self.has_fx and not self.rubies and 5 <= n <= 14
                and self.n_latin == 0)


def boxes_hit(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def choose_layouts(lines, scene):
    hist = []
    tt = CFG["title_time"]
    for L in lines:
        if L.layout_req and L.layout_req != "auto":
            L.apply(L.layout_req)
            hist.append(L)
            continue
        names = [n for n in Line.CANDS if Line.CANDS[n][0] == "h"]
        if L.v_ok():
            names += ["vl", "vr"]
        if L.arc_ok():
            names += ["at", "ab"]
        if L.hook:
            names = [n for n in names if n not in ("ml", "mr")]
        best = None
        for n in names:
            L.apply(n)
            if tt and L.S - 400 < tt[1] + 300 and n in ("tl", "tc", "vl", "at"):
                continue
            if any(P.E + 700 > L.S - 800 and boxes_hit(P.box, L.box) for P in hist[-2:]):
                continue
            cost = Line.PRIOR[n]
            if hist and hist[-1].layout == n:
                cost += 0.8
            if len(hist) > 1 and hist[-2].layout == n:
                cost += 0.25
            if scene is not None:
                cost += scene.stats(L.S - 600, L.E + 500, L.box)[0]
            cost += L.rng.uniform(0, 0.12)
            if best is None or cost < best[0]:
                best = (cost, n)
        L.apply(best[1] if best else "bc")
        hist.append(L)
    for L in lines:
        lum = scene.stats(L.S, L.E, L.box)[1] if scene is not None else 60.0
        L.dark = lum > 145


# ════════════════════════════════════════════════════════════════════
#  导演：为每句挑选入场 / 退场 / 卡拉OK方式
# ════════════════════════════════════════════════════════════════════
PAIRS = {
    "gather": "scatter", "swirl": "vortex", "particles": "dust", "wave": "float", "zoom": "zoomout",
    "drop": "fall", "slide": "wind", "flip": "flipout", "write": "wipe", "ink": "inkout", "orbit": "orbitout",
    "scramble": "scatter",
}
ENT = {"gather": 720, "swirl": 820, "particles": 680, "wave": 520, "zoom": 560, "drop": 640, "slide": 520,
       "flip": 420, "write": 240, "ink": 760, "orbit": 900, "scramble": 330}
EXD = {"scatter": 760, "vortex": 700, "dust": 720, "float": 520, "zoomout": 440, "fall": 620, "wind": 680,
       "flipout": 380, "wipe": 380, "inkout": 640, "orbitout": 720}


def direct(lines):
    last_used = {}
    for i, L in enumerate(lines):
        if L.orient == "arc":
            opts = ["orbit", "zoom", "particles"]
        elif L.hook:
            opts = ["gather"]
        elif L.role == "punch":
            opts = ["scramble", "zoom", "slide", "swirl"] if L.orient == "h" else ["scramble", "zoom", "drop"]
        elif L.role == "mincho":
            opts = ["ink", "zoom", "particles", "drop", "gather"]
        elif L.orient == "v":
            opts = ["write", "drop", "ink", "particles", "flip", "zoom", "gather"]
        else:
            opts = ["write", "wave", "swirl", "particles", "slide", "flip", "drop", "gather", "zoom"]
        if L.has_fx:
            opts = [o for o in opts if o not in ("swirl",)] or opts
        rng = L.rng
        if L.role == "punch":
            last_used["_punch"] = last_used.get("_punch", -1) + 1
            L.enter = opts[last_used["_punch"] % len(opts)]
        else:
            opts.sort(key=lambda o: (last_used.get(o, -99), rng.random()))
            L.enter = opts[0]
        L.exit = PAIRS[L.enter]
        last_used[L.enter] = i
        if L.orient == "arc":
            L.kara = "glow"
        elif L.role in ("hook", "punch"):
            L.kara = "ripple"
        else:
            L.kara = "sweep"


# ════════════════════════════════════════════════════════════════════
#  渲染
# ════════════════════════════════════════════════════════════════════
UNSUNG = 0x5C


def scheme(L):
    thin = L.role == "hand"
    if L.dark:
        return dict(fill=INK, edge=PAPER, halo=PAPER, ha_un=0x90, ha_sung=0x40, bw=0.036 if thin else 0.03,
                    hb=0.18 if thin else 0.15, hblur=7)
    return dict(fill=PAPER, edge=INK, halo=INK, ha_un=0xA8, ha_sung=0x68, bw=0.042 if thin else 0.034,
                hb=0.16 if thin else 0.13, hblur=6)


def pair(L, layer, t1, t2, g, place, anim, main_x, halo_x, a_main, a_halo, txt=None, halo=True):
    sc = L.sc
    txt = esc(g.ch) if txt is None else txt
    base = "\\an5\\fs%d\\fsp0%s%s" % (g.fs, place, anim)
    if halo:
        ev(layer, t1, t2, g.font, "{%s\\1c%s\\3c%s\\bord%s\\shad0\\blur%s\\alpha%s%s}%s" % (
            base, col(sc["halo"]), col(sc["halo"]), f(g.fs * sc["hb"]), sc["hblur"], al(a_halo), halo_x, txt))
    ev(layer + 1, t1, t2, g.font, "{%s\\1c%s\\3c%s\\bord%s\\shad0\\blur0.6\\alpha%s%s}%s" % (
        base, col(sc["fill"]), col(sc["edge"]), f(max(1.5, g.fs * sc["bw"])), al(a_main), main_x, txt))


def static_place(g):
    if g.arc:
        px, py, ox, oy, ang = g.arc
        return "\\pos(%s,%s)\\org(%s,%s)" % (f(px), f(py), f(ox), f(oy)), "\\frz%s" % f4(ang)
    return "\\pos(%s,%s)" % (f(g.x), f(g.y)), ("\\frz-90" if g.rot else "")


def can_ease(g):
    return not g.arc and not g.rot


# ── 停留时的水波起伏 ──
def float_tags(L, g, ev_start, t_end):
    if L.orient == "arc" or g.rot or g.fx in NO_FLOAT:
        return None
    A, P = 3.6, 1900.0
    ph = (g.order * 140.0) % P
    horiz = L.orient == "h"
    ox, oy = (g.x - FAR, g.y) if horiz else (g.x, g.y - FAR)

    def ang(t):
        u = ((t + ph) / P + 0.25) % 1.0
        v = A * (1 - 4 * abs(u - 0.5))
        return math.degrees(v / FAR)

    tags = "\\frz%s" % f4(ang(ev_start))
    m = math.ceil(((ev_start + ph) / P - 0.25) * 2)
    prev = 0
    cnt = 0
    while cnt < 14:
        tm = (0.25 + 0.5 * m) * P - ph
        if tm >= t_end - 300:
            break
        rel = int(tm - ev_start)
        if rel > prev:
            tags += "\\t(%d,%d,\\frz%s)" % (prev, rel, f4(ang(tm)))
            prev = rel
        m += 1
        cnt += 1
    tags += "\\t(%d,%d,\\frz0)" % (prev, max(prev + 100, int(t_end - ev_start)))
    return "\\org(%s,%s)" % (f(ox), f(oy)), tags


def stag_of(L):
    n = max(1, len(L.vis))
    return {"gather": min(42, 440 / n), "swirl": min(30, 360 / n), "particles": min(40, 480 / n),
            "wave": min(45, 520 / n), "zoom": min(35, 420 / n), "drop": min(50, 560 / n), "slide": min(30, 380 / n),
            "flip": min(40, 460 / n), "write": min(105, 1100 / n), "ink": min(70, 700 / n),
            "orbit": min(45, 520 / n), "scramble": min(30, 360 / n)}[L.enter]


def render_line(L):
    L.sc = sc = scheme(L)
    gl = L.vis
    n = max(1, len(gl))
    for j, g in enumerate(gl):
        g.j = j
    cx, cy = L.center
    rng = L.rng
    # 入场顺序
    en = L.enter
    stag = stag_of(L)
    if en in ("gather", "drop"):
        perm = list(range(n))
        rng.shuffle(perm)
    elif en == "zoom":
        perm = sorted(range(n), key=lambda j: abs(gl[j].x - cx) + abs(gl[j].y - cy))
        perm = [perm.index(j) for j in range(n)]
    else:
        perm = list(range(n))
    ex = L.exit
    ed = EXD[ex]
    stag_o = min(26, 320 / n)
    if ex in ("scatter", "fall"):
        operm = list(range(n))
        rng.shuffle(operm)
    else:
        operm = list(range(n))
    for j, g in enumerate(gl):
        t_in = L.in_t + perm[j] * stag
        t_live = t_in + ENT[en]
        t_out = L.out_t + operm[j] * stag_o
        if t_out <= t_live + 60:
            t_out = t_live + 60
        sung0 = g.k <= t_live
        a_m = 0 if sung0 else UNSUNG
        a_h = sc["ha_sung"] if sung0 else sc["ha_un"]
        enter_glyph(L, g, en, t_in, ENT[en], a_m, a_h)
        split_at = live_glyph(L, g, t_live, t_out, sung0)
        if split_at is not None:
            continue
        sung_end = g.k < t_out
        exit_glyph(L, g, ex, t_out, ed, 0 if sung_end else UNSUNG, sc["ha_sung"] if sung_end else sc["ha_un"])
    render_ruby(L)
    if L.hook and getattr(L, "rows", None):
        x1, x2, yb = L.rows[0]
        ln = x2 - x1
        draw(1, L.in_t + 300, L.out_t + 500,
             "\\an4\\pos(%s,%s)\\1c%s\\alpha&H40&\\fscx0\\t(0,600,0.5,\\fscx100)\\t(%d,%d,1.5,\\fscx0\\alpha&HFF&)" % (
                 f(x1), f(yb + 8), col(L.accent), L.out_t - L.in_t - 300, L.out_t - L.in_t + 200), shape_rect(ln, 2))


# ── 入场 ──
SCR_LAT = "ABCDEFGHJKLMNPQRSTUVWXYZ#$%&@!?*"
SCR_KANA = "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモラリルレロワン"


def enter_glyph(L, g, en, t0, T, a_m, a_h):
    sc, rng = L.sc, random.Random(L.idx * 7919 + g.order)
    cx, cy = L.center
    pl, rot = static_place(g)
    main_in = "\\alpha&HFF&\\t(0,%d,\\alpha%s)" % (int(T * 0.6), al(a_m))
    halo_in = "\\alpha&HFF&\\t(%d,%d,\\alpha%s)" % (int(T * 0.4), T, al(a_h))
    hollow = g.fx == "hollow" and a_m != 0
    if hollow:
        main_in = "\\3c%s\\1a&HFF&\\3a&HFF&\\t(0,%d,\\3a%s)" % (col(sc["fill"]), int(T * 0.6), al(a_m))
        halo_in = "\\alpha&HFF&"
    if en == "gather":
        a = math.atan2(g.y - cy, g.x - cx) + rng.uniform(-1.0, 1.0)
        d = rng.uniform(260, 560)
        x0, y0 = g.x + math.cos(a) * d, g.y + math.sin(a) * d
        if can_ease(g):
            place, mv = ease_in(g.x, g.y, x0, y0, T, 0.32)
        else:
            place, mv = "\\move(%s,%s,%s,%s,0,%d)" % (f(x0), f(y0), f(g.x), f(g.y), T) if not g.arc else pl, rot
            if g.rot:
                mv += "\\frz-90"
        anim = mv + "\\fscx50\\fscy50\\t(0,%d,0.5,\\fscx100\\fscy100)" % T
        pair(L, 2, t0, t0 + T, g, place, anim, main_in + "\\blur7\\t(0,%d,0.5,\\blur0.6)" % T, halo_in, 0xFF, 0xFF)
    elif en == "swirl":
        d = math.hypot(g.x - cx, g.y - cy)
        th = (1 if L.idx % 2 else -1) * (150 - 70 * min(1.0, d / 600.0))
        place = "\\pos(%s,%s)\\org(%s,%s)" % (f(g.x), f(g.y), f(cx), f(cy))
        anim = "\\frz%s\\t(0,%d,0.3,\\frz0)\\fscx30\\fscy30\\t(0,%d,0.6,\\fscx100\\fscy100)" % (f(th), T, T)
        pair(L, 2, t0, t0 + T, g, place, anim, main_in + "\\blur5\\t(0,%d,\\blur0.6)" % T, halo_in, 0xFF, 0xFF)
    elif en == "particles":
        for p in range(5):
            a = rng.uniform(0, 2 * math.pi)
            d = rng.uniform(70, 200)
            x0, y0 = g.x + math.cos(a) * d, g.y + math.sin(a) * d
            dd = rng.randint(380, 460)
            ox, oy, th = ease_org(g.x, g.y, x0, y0)
            draw(4, t0, t0 + dd, "\\an5\\pos(%s,%s)\\org(%s,%s)\\frz%s\\t(0,%d,0.4,\\frz0)\\1c%s\\blur1"
                                 "\\alpha&H30&\\t(%d,%d,\\alpha&HFF&)" % (
                     f(g.x), f(g.y), f(ox), f(oy), f4(th), dd, col(sc["fill"]), dd - 120, dd), shape_circle(rng.uniform(1.8, 3.4)))
        pop = 360
        anim = rot + "\\fscx0\\fscy0\\t(%d,%d,\\fscx118\\fscy118)\\t(%d,%d,\\fscx100\\fscy100)" % (pop, pop + 170, pop + 170, T)
        pair(L, 2, t0, t0 + T, g, pl, anim,
             "\\alpha&HFF&\\t(%d,%d,\\alpha%s)\\blur4\\t(%d,%d,\\blur0.6)" % (pop, pop + 120, al(a_m), pop, T),
             "\\alpha&HFF&\\t(%d,%d,\\alpha%s)" % (pop, T, al(a_h)), 0xFF, 0xFF)
    elif en == "wave":
        if L.orient == "v":
            x0, y0 = g.x + 46, g.y
        else:
            x0, y0 = g.x, g.y + 46
        if can_ease(g):
            ox, oy, th = ease_org(g.x, g.y, x0, y0)
            place = "\\pos(%s,%s)\\org(%s,%s)" % (f(g.x), f(g.y), f(ox), f(oy))
            k1 = int(T * 0.68)
            anim = "\\frz%s\\t(0,%d,0.5,\\frz%s)\\t(%d,%d,\\frz0)" % (f4(th), k1, f4(-th * 0.14), k1, T)
        else:
            place, anim = "\\move(%s,%s,%s,%s,0,%d)" % (f(x0), f(y0), f(g.x), f(g.y), T), rot
        anim += "\\fscy70\\t(0,%d,\\fscy100)" % T
        pair(L, 2, t0, t0 + T, g, place, anim, main_in + "\\blur4\\t(0,%d,\\blur0.6)" % T, halo_in, 0xFF, 0xFF)
    elif en == "zoom":
        anim = rot + "\\fscx360\\fscy360\\t(0,%d,0.35,\\fscx100\\fscy100)" % T
        pair(L, 2, t0, t0 + T, g, pl, anim, main_in + "\\blur10\\t(0,%d,0.5,\\blur0.6)" % T, halo_in, 0xFF, 0xFF)
    elif en == "drop":
        x0, y0 = g.x, g.y - 150
        if can_ease(g):
            ox, oy, th = ease_org(g.x, g.y, x0, y0)
            _, _, thb = ease_org(g.x, g.y, g.x, g.y - 16)
            k1, k2 = int(T * 0.6), int(T * 0.8)
            place = "\\pos(%s,%s)\\org(%s,%s)" % (f(g.x), f(g.y), f(ox), f(oy))
            # 同一个 org 方向（竖直），回弹角度按比例
            anim = "\\frz%s\\t(0,%d,1.8,\\frz0)\\t(%d,%d,0.5,\\frz%s)\\t(%d,%d,1.6,\\frz0)" % (
                f4(th), k1, k1, k2, f4(th * 16 / 150.0), k2, T)
            anim += "\\t(%d,%d,\\fscx114\\fscy86)\\t(%d,%d,\\fscx100\\fscy100)" % (k1 - 30, k1 + 40, k1 + 40, k2)
        else:
            place, anim = "\\move(%s,%s,%s,%s,0,%d)" % (f(x0), f(y0), f(g.x), f(g.y), int(T * 0.6)), rot
        pair(L, 2, t0, t0 + T, g, place, anim, "\\alpha&HFF&\\t(0,%d,\\alpha%s)" % (int(T * 0.3), al(a_m)),
             halo_in, 0xFF, 0xFF)
    elif en == "slide":
        x0, y0 = (g.x + 280, g.y) if L.orient == "h" else (g.x, g.y + 240)
        if can_ease(g):
            place, mv = ease_in(g.x, g.y, x0, y0, T, 0.3)
        else:
            place, mv = "\\move(%s,%s,%s,%s,0,%d)" % (f(x0), f(y0), f(g.x), f(g.y), T), rot
        st = "\\fscx230\\t(0,%d,0.4,\\fscx100)" % T if L.orient == "h" else "\\fscy230\\t(0,%d,0.4,\\fscy100)" % T
        pair(L, 2, t0, t0 + T, g, place, mv + st, main_in + "\\blur8\\t(0,%d,\\blur0.6)" % T, halo_in, 0xFF, 0xFF)
    elif en == "flip":
        anim = rot + "\\fry-100\\t(0,%d,0.5,\\fry0)" % T
        pair(L, 2, t0, t0 + T, g, pl, anim, main_in, halo_in, 0xFF, 0xFF)
    elif en == "write":
        h = g.fs * 0.8
        if L.orient == "v":
            x1, y1, x2, y2 = g.x - h, g.y - g.fs * 0.55, g.x + h, g.y + g.fs * 0.55
            c0 = "\\clip(%s,%s,%s,%s)" % (f(x1), f(y1), f(x2), f(y1 + 1))
        else:
            x1, y1, x2, y2 = g.x - g.w / 2 - 4, g.y - h, g.x + g.w / 2 + 4, g.y + h
            c0 = "\\clip(%s,%s,%s,%s)" % (f(x1), f(y1), f(x1 + 1), f(y2))
        clip = c0 + "\\t(0,%d,0.8,\\clip(%s,%s,%s,%s))" % (T, f(x1), f(y1), f(x2), f(y2))
        pair(L, 2, t0, t0 + T, g, pl, rot + clip, "\\alpha%s" % al(a_m) + ("\\3c%s\\1a&HFF&" % col(sc["fill"]) if hollow else ""),
             "\\alpha%s" % al(0xFF if hollow else a_h), 0xFF, 0xFF)
        # 笔尖
        if L.orient == "v":
            draw(5, t0, t0 + T, "\\an5\\move(%s,%s,%s,%s)\\1c%s\\blur1.5\\alpha&H30&" % (
                f(g.x + g.fs * 0.45), f(y1), f(g.x + g.fs * 0.45), f(y2), col(L.accent)), shape_circle(3))
        else:
            draw(5, t0, t0 + T, "\\an5\\move(%s,%s,%s,%s)\\1c%s\\blur1.5\\alpha&H30&" % (
                f(x1), f(g.y + g.fs * 0.42), f(x2), f(g.y + g.fs * 0.42), col(L.accent)), shape_circle(3))
    elif en == "ink":
        anim = rot + "\\fscx114\\fscy114\\t(0,%d,0.5,\\fscx100\\fscy100)" % T
        pair(L, 2, t0, t0 + T, g, pl, anim, main_in + "\\blur18\\t(0,%d,0.4,\\blur0.6)" % T,
             halo_in + "\\bord0\\t(0,%d,\\bord%s)" % (T, f(g.fs * sc["hb"])), 0xFF, 0xFF)
    elif en == "orbit":
        px, py, ox, oy, ang = g.arc
        place = "\\pos(%s,%s)\\org(%s,%s)" % (f(px), f(py), f(ox), f(oy))
        off = 48 * (1 if L.idx % 2 else -1)
        anim = "\\frz%s\\t(0,%d,0.3,\\frz%s)" % (f4(ang + off), T, f4(ang))
        pair(L, 2, t0, t0 + T, g, place, anim, main_in + "\\blur5\\t(0,%d,\\blur0.6)" % T, halo_in, 0xFF, 0xFF)
    elif en == "scramble":
        pool = SCR_LAT if g.ch.isascii() else SCR_KANA
        fr = 4
        for i in range(fr):
            pair(L, 2, t0 + i * 50, t0 + (i + 1) * 50, g, pl, rot, "\\1c%s" % col(L.accent if i % 2 else sc["fill"]),
                 "", 0x30, 0xD0, txt=esc(rng.choice(pool)))
        anim = rot + "\\fscx125\\fscy125\\t(%d,%d,\\fscx100\\fscy100)" % (fr * 50, T)
        pair(L, 2, t0 + fr * 50, t0 + T, g, pl, anim, "\\alpha%s" % al(a_m), "\\alpha%s" % al(a_h), 0xFF, 0xFF)


# ── 演唱中 ──
def live_glyph(L, g, t_live, t_out, sung0):
    sc = L.sc
    life = t_out - t_live
    k = int(max(0, g.k - t_live))
    a_m = 0 if sung0 else UNSUNG
    a_h = sc["ha_sung"] if sung0 else sc["ha_un"]
    pl, rot = static_place(g)
    fl = float_tags(L, g, t_live, t_out)
    if fl:
        place = "\\pos(%s,%s)%s" % (f(g.x), f(g.y), fl[0])
        anim = fl[1]
    else:
        place, anim = pl, rot
        if L.orient == "arc":
            anim = "\\frz%s\\t(0,%d,\\frz%s)" % (f4(g.arc[4]), life, f4(g.arc[4] + L.swing))
    main_x, halo_x = "", ""
    if not sung0:
        if L.kara == "sweep" and can_ease(g):
            halo_x += "\\t(%d,%d,\\alpha%s)" % (k, k + 120, al(sc["ha_sung"]))
        else:
            main_x += "\\t(%d,%d,\\alpha&H00&\\fscx110\\fscy110)\\t(%d,%d,\\fscx100\\fscy100)" % (k, k + 90, k + 90, k + 300)
            halo_x += "\\t(%d,%d,\\alpha%s)" % (k, k + 90, al(sc["ha_sung"]))
        if g.fx == "hollow":
            main_x = "\\3c%s\\1a&HFF&" % col(sc["fill"]) + main_x + "\\t(%d,%d,\\1a&H00&\\3c%s)" % (k, k + 160, col(sc["edge"]))
            halo_x = "\\t(0,1,\\alpha&HFF&)" + halo_x
    fx_main, fx_halo, fx_both, split_at = kinetic(L, g, t_live, k, life)
    if fx_both and "\\org" in fx_both:
        place = pl
        anim = rot
    live_end = t_out if split_at is None else t_live + split_at
    pair(L, 2, t_live, live_end, g, place, anim + fx_both, main_x + fx_main, halo_x + fx_halo,
         a_m if g.fx != "hollow" or sung0 else UNSUNG, a_h if g.fx != "hollow" or sung0 else 0xFF)
    # 逐字扫亮（独立一层，跟随同样的起伏）
    if not sung0 and L.kara == "sweep" and can_ease(g) and g.k < live_end:
        ts_ = max(t_live, int(g.k))
        dur = int(max(120, min(900, g.kend - g.k)))
        if L.orient == "v":
            x1, y1, x2, y2 = g.x - g.fs, g.y - g.fs * 0.55, g.x + g.fs, g.y + g.fs * 0.55
            clip = "\\clip(%s,%s,%s,%s)\\t(0,%d,\\clip(%s,%s,%s,%s))" % (f(x1), f(y1), f(x2), f(y1 + 1), dur, f(x1), f(y1), f(x2), f(y2))
        else:
            x1, y1, x2, y2 = g.x - g.w / 2 - 3, g.y - g.fs * 0.8, g.x + g.w / 2 + 3, g.y + g.fs * 0.8
            clip = "\\clip(%s,%s,%s,%s)\\t(0,%d,\\clip(%s,%s,%s,%s))" % (f(x1), f(y1), f(x1 + 1), f(y2), dur, f(x1), f(y1), f(x2), f(y2))
        fl2 = float_tags(L, g, ts_, t_out)
        p2, a2 = ("\\pos(%s,%s)%s" % (f(g.x), f(g.y), fl2[0]), fl2[1]) if fl2 else (pl, rot)
        if fx_both and "\\org" in fx_both:
            p2, a2 = pl, rot
        pair(L, 3, ts_, live_end, g, p2, a2 + clip + (shift_t(fx_both, t_live - ts_) if fx_both else ""),
             shift_t(fx_main, t_live - ts_) if fx_main else "", "", 0, 0xFF, halo=False)
    if L.kara == "ripple" and not sung0 and g.k < t_out and first_of_unit(L, g):
        t0 = int(g.k)
        draw(4, t0, t0 + 560, "\\an5\\pos(%s,%s)\\1a&HFF&\\3c%s\\bord2\\blur0.8\\3a&H50&\\fscx30\\fscy30"
                              "\\t(0,560,0.5,\\fscx180\\fscy180\\bord0\\3a&HFF&)" % (f(g.x), f(g.y), col(sc["fill"])),
             shape_circle(g.fs * 0.55))
    if split_at is not None:
        split_pieces(L, g, t_live + split_at, t_out)
    return split_at


def shift_t(tags, delta):
    """把 \\t(a,b,...) 的时间整体平移 delta（毫秒），用于换了起点的事件"""
    def rep(m):
        a, b = int(m.group(1)) + delta, int(m.group(2)) + delta
        return "\\t(%d,%d," % (max(0, a), max(1, b))
    return re.sub(r"\\t\((-?\d+),(-?\d+),", rep, tags)


def first_of_unit(L, g):
    return next(h for h in L.vis if h.u == g.u) is g


# ── 退场 ──
def exit_glyph(L, g, ex, t0, T, a_m, a_h):
    sc, rng = L.sc, random.Random(L.idx * 104729 + g.order)
    cx, cy = L.center
    pl, rot = static_place(g)
    fin = final_state(L, g)
    fade = "\\t(%d,%d,\\alpha&HFF&)" % (int(T * 0.25), T)
    hfade = "\\t(0,%d,\\alpha&HFF&)" % int(T * 0.7)
    if ex == "scatter":
        a = math.atan2(g.y - cy, g.x - cx) + rng.uniform(-0.9, 0.9)
        d = rng.uniform(140, 340)
        x1, y1 = g.x + math.cos(a) * d, g.y + math.sin(a) * d - 40
        if can_ease(g) and not fin:
            place, mv = ease_out(g.x, g.y, x1, y1, T, 1.7)
        else:
            place, mv = ("\\move(%s,%s,%s,%s)" % (f(g.x), f(g.y), f(x1), f(y1)) if not g.arc else pl), rot + fin
        pair(L, 2, t0, t0 + T, g, place, mv + "\\t(0,%d,\\fscx65\\fscy65)" % T,
             fade + "\\t(0,%d,\\blur6)" % T, hfade, a_m, a_h)
        dust(L, g, t0, 2, sc, rng)
    elif ex == "vortex":
        th = (1 if L.idx % 2 else -1) * rng.uniform(70, 120)
        place = "\\pos(%s,%s)\\org(%s,%s)" % (f(g.x), f(g.y), f(cx), f(cy))
        pair(L, 2, t0, t0 + T, g, place, "\\t(0,%d,1.7,\\frz%s\\fscx40\\fscy40)" % (T, f(th)),
             fade + "\\t(0,%d,\\blur5)" % T, hfade, a_m, a_h)
    elif ex == "dust":
        pair(L, 2, t0, t0 + T, g, pl, rot + fin + "\\t(0,%d,\\fscx112\\fscy112)" % T,
             "\\t(0,%d,0.7,\\blur9\\alpha&HFF&)" % T, hfade, a_m, a_h)
        dust(L, g, t0, 5, sc, rng)
    elif ex == "float":
        x1, y1 = (g.x, g.y - 34) if L.orient != "v" else (g.x + 26, g.y)
        if can_ease(g) and not fin:
            place, mv = ease_out(g.x, g.y, x1, y1, T, 0.7)
        else:
            place, mv = pl, rot + fin
        pair(L, 2, t0, t0 + T, g, place, mv, fade + "\\t(0,%d,\\blur5)" % T, hfade, a_m, a_h)
    elif ex == "zoomout":
        pair(L, 2, t0, t0 + T, g, pl, rot + fin + "\\t(0,%d,1.6,\\fscx260\\fscy260)" % T,
             "\\t(0,%d,1.3,\\alpha&HFF&\\blur7)" % T, hfade, a_m, a_h)
    elif ex == "fall":
        x1, y1 = g.x + rng.uniform(-24, 24), g.y + rng.uniform(150, 220)
        if can_ease(g) and not fin:
            place, mv = ease_out(g.x, g.y, x1, y1, T, 2.2)
        else:
            place, mv = ("\\move(%s,%s,%s,%s)" % (f(g.x), f(g.y), f(x1), f(y1)) if not g.arc else pl), rot + fin
        pair(L, 2, t0, t0 + T, g, place, mv, "\\t(%d,%d,\\alpha&HFF&)" % (int(T * 0.45), T), hfade, a_m, a_h)
    elif ex == "wind":
        x1, y1 = (g.x + 320 + g.j * 12, g.y - rng.uniform(10, 60)) if L.orient == "h" else (g.x + rng.uniform(80, 160), g.y - 200)
        if can_ease(g) and not fin:
            place, mv = ease_out(g.x, g.y, x1, y1, T, 1.9)
        else:
            place, mv = ("\\move(%s,%s,%s,%s)" % (f(g.x), f(g.y), f(x1), f(y1)) if not g.arc else pl), rot + fin
        pair(L, 2, t0, t0 + T, g, place, mv + "\\t(0,%d,1.5,\\fscx180)" % T,
             fade + "\\t(0,%d,\\blur8)" % T, hfade, a_m, a_h)
    elif ex == "flipout":
        pair(L, 2, t0, t0 + T, g, pl, rot + fin + "\\t(0,%d,0.8,\\frx90)" % T, fade, hfade, a_m, a_h)
    elif ex == "wipe":
        h = g.fs * 0.8
        if L.orient == "v":
            x1, y1, x2, y2 = g.x - g.fs, g.y - g.fs * 0.55, g.x + g.fs, g.y + g.fs * 0.55
            clip = "\\clip(%s,%s,%s,%s)\\t(0,%d,\\clip(%s,%s,%s,%s))" % (f(x1), f(y1), f(x2), f(y2), T, f(x1), f(y2 - 1), f(x2), f(y2))
        else:
            x1, y1, x2, y2 = g.x - g.w / 2 - 4, g.y - h, g.x + g.w / 2 + 4, g.y + h
            clip = "\\clip(%s,%s,%s,%s)\\t(0,%d,\\clip(%s,%s,%s,%s))" % (f(x1), f(y1), f(x2), f(y2), T, f(x2 - 1), f(y1), f(x2), f(y2))
        pair(L, 2, t0, t0 + T, g, pl, rot + fin + clip, "", hfade, a_m, a_h)
    elif ex == "inkout":
        pair(L, 2, t0, t0 + T, g, pl, rot + fin + "\\t(0,%d,\\fscx106\\fscy106)" % T,
             "\\t(0,%d,0.8,\\blur14\\alpha&HFF&)" % T,
             "\\t(0,%d,\\bord%s\\alpha&HFF&)" % (T, f(g.fs * 0.3)), a_m, a_h)
    elif ex == "orbitout":
        px, py, ox, oy, ang = g.arc
        a0 = ang + L.swing
        off = -50 * (1 if L.idx % 2 else -1)
        pair(L, 2, t0, t0 + T, g, "\\pos(%s,%s)\\org(%s,%s)" % (f(px), f(py), f(ox), f(oy)),
             "\\frz%s\\t(0,%d,1.6,\\frz%s)" % (f4(a0), T, f4(a0 + off)), fade + "\\t(0,%d,\\blur5)" % T, hfade, a_m, a_h)


def dust(L, g, t0, n, sc, rng):
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(40, 150)
        x1, y1 = g.x + math.cos(a) * d, g.y + math.sin(a) * d - rng.uniform(20, 70)
        dd = rng.randint(600, 1000)
        x0, y0 = g.x + rng.uniform(-g.fs * 0.3, g.fs * 0.3), g.y + rng.uniform(-g.fs * 0.3, g.fs * 0.3)
        ox, oy, th = ease_org(x0, y0, x1, y1)
        shp = shape_circle(rng.uniform(1.4, 3.2)) if rng.random() < 0.7 else shape_petal(rng.uniform(3, 5))
        draw(4, t0, t0 + dd, "\\an5\\pos(%s,%s)\\org(%s,%s)\\t(0,%d,0.5,\\frz%s)\\1c%s\\blur0.8\\alpha&H40&"
                             "\\t(%d,%d,\\alpha&HFF&)" % (f(x0), f(y0), f(ox), f(oy), dd, f4(th), col(sc["fill"]),
                                                         dd // 3, dd), shp)


# ════════════════════════════════════════════════════════════════════
#  关键词语义动效（沿用 v2）
# ════════════════════════════════════════════════════════════════════
LAZY_ANG = [8, 17, 28, 44]


def crazy_final(L, g):
    return random.Random(L.idx * 97 + g.kw_i).uniform(-8, 8)


def final_state(L, g):
    if g.fx == "lazy":
        return "\\org(%s,%s)\\frz%s\\fscy94" % (f(g.x), f(g.y + g.fs * 0.42), f(-LAZY_ANG[g.kw_i % 4]))
    if g.fx == "crazy":
        return "\\frz%s" % f(crazy_final(L, g))
    if g.fx == "redpoint":
        return "\\1c%s" % col(RED)
    return ""


def org_far(g):
    return "\\org(%s,%s)" % (f(g.x - FAR), f(g.y))


def dy_deg(px):
    return math.degrees(px / FAR)


def kinetic(L, g, t_live, k, life):
    fx = g.fx
    if not fx or L.orient == "arc":
        return "", "", "", None
    sc = L.sc
    rng = random.Random(L.idx * 131 + g.order)
    we = int(max(0, g.wordend - t_live)) if g.wordend is not None else k + 300
    both, main, halo = "", "", ""
    if fx == "lazy":
        K = k + 140 + g.kw_i * 90
        both = "\\org(%s,%s)\\t(%d,%d,0.6,\\frz%s\\fscy94)" % (f(g.x), f(g.y + g.fs * 0.42), K, K + 520,
                                                               f(-LAZY_ANG[g.kw_i % 4]))
        if g.kw_i == 3:
            for zi in range(3):
                zt = t_live + K + 120 + zi * 300
                zx, zy = g.x + g.fs * 0.35, g.y - g.fs * 0.6
                ev(5, zt, zt + 1300, "script", "{\\an5\\fs%d\\move(%s,%s,%s,%s)\\1c%s\\3c%s\\bord1.6\\shad0\\alpha&HFF&"
                                               "\\t(0,200,\\alpha&H10&)\\t(700,1300,\\alpha&HFF&)\\frz12}z" % (
                       36 + zi * 10, f(zx), f(zy), f(zx + 40 + zi * 12), f(zy - 70 - zi * 10), col(L.accent),
                       col(sc["edge"])))
    elif fx == "crazy":
        t, seq = k + 60, ""
        while t < k + 1210:
            seq += "\\t(%d,%d,\\frz%s\\fscx%d\\fscy%d)" % (t, t + 70, f(rng.uniform(-15, 15)), rng.randint(86, 120),
                                                         rng.randint(86, 120))
            t += 70
        both = "\\org(%s,%s)" % (f(g.x), f(g.y)) + seq + "\\t(%d,%d,\\frz%s\\fscx100\\fscy100)" % (t, t + 200, f(crazy_final(L, g)))
    elif fx == "paddle":
        both = org_far(g)
        t, s, cnt = we + 60, (1 if g.kw_i % 2 == 0 else -1), 0
        while t < life - 200 and cnt < 40:
            both += "\\t(%d,%d,\\frz%s)" % (t, t + 150, f4(s * dy_deg(9)))
            s, t, cnt = -s, t + 160, cnt + 1
        both += "\\t(%d,%d,\\frz0)" % (t, t + 150)
    elif fx == "pitch":
        both = org_far(g) + "\\t(%d,%d,0.5,\\frz%s)\\t(%d,%d,\\frz0)" % (
            k + 60, k + 260, f4(dy_deg([14, -11, 18][g.kw_i % 3])), max(k + 300, life - 250), max(k + 400, life - 20))
    elif fx == "wing":
        both = org_far(g) + "\\t(%d,%d,0.6,\\frz%s)\\t(%d,%d,\\frz0)" % (
            k + 80, k + 700, f4(dy_deg(16)), max(k + 800, life - 250), max(k + 900, life - 20))
    elif fx == "rest":
        both = org_far(g) + "\\t(%d,%d,0.5,\\frz%s\\fscy95)\\t(%d,%d,\\frz0\\fscy100)" % (
            we + 200, we + 800, f4(dy_deg(-8)), max(we + 900, life - 250), max(we + 1000, life - 20))
    elif fx == "sleep":
        K = we + 200
        both = "\\org(%s,%s)" % (f(g.x), f(g.y))
        main = "\\t(%d,%d,\\alpha&H88&\\blur1.4\\frz-4)" % (K, K + 1200)
        halo = "\\t(%d,%d,\\frz-4)" % (K, K + 1200)
        if g.kw_i == 0:
            zt = t_live + K
            ev(5, zt, zt + 1400, "script", "{\\an5\\fs30\\move(%s,%s,%s,%s)\\1c%s\\bord0\\shad0\\alpha&HFF&"
                                           "\\t(0,200,\\alpha&H30&)\\t(800,1400,\\alpha&HFF&)}z" % (
                   f(g.x + g.fs), f(g.y - g.fs * 0.7), f(g.x + g.fs * 1.6), f(g.y - g.fs * 1.6), col(L.accent)))
    elif fx == "power":
        both = "\\t(%d,%d,\\fscx138\\fscy138)\\t(%d,%d,0.7,\\fscx100\\fscy100)" % (k, k + 80, k + 80, k + 420)
        halo = "\\t(%d,%d,\\alpha&H10&)\\t(%d,%d,\\alpha%s)" % (k, k + 80, k + 80, k + 600, al(sc["ha_sung"]))
    elif fx == "seven":
        cyc = ACC + [RED]
        rng.shuffle(cyc)
        t = k
        for c in cyc:
            main += "\\t(%d,%d,\\1c%s)" % (t, t + 60, col(c))
            t += 95
        main += "\\t(%d,%d,\\1c%s)" % (t, t + 120, col(sc["fill"]))
        both = "\\org(%s,%s)\\t(%d,%d,\\frx360)" % (f(g.x), f(g.y), k, k + 650)
    elif fx == "redpoint":
        main = "\\t(%d,%d,\\1c%s)" % (k, k + 140, col(RED))
        if g.kw_i == 1:
            t0 = t_live + k + 120
            px, py = g.x + g.w / 2 + 12, g.y - g.fs * 0.42
            rest = max(200, life - k - 120)
            draw(5, t0, t0 + rest + 500, "\\an5\\pos(%s,%s)\\1c%s\\fscx0\\fscy0\\t(0,140,\\fscx150\\fscy150)"
                                        "\\t(140,260,\\fscx100\\fscy100)\\t(%d,%d,\\alpha&HFF&)" % (
                     f(px), f(py), col(RED), rest, rest + 500), shape_circle(8))
            draw(4, t0, t0 + 520, "\\an5\\pos(%s,%s)\\1a&HFF&\\3c%s\\bord3\\fscx30\\fscy30"
                                  "\\t(0,520,0.5,\\fscx260\\fscy260\\bord0\\3a&HFF&)" % (f(px), f(py), col(RED)),
                 shape_circle(10))
    elif fx == "fan":
        both = "\\t(%d,%d,\\fscx125\\fscy125)\\t(%d,%d,\\fscx100\\fscy100)" % (k, k + 120, k + 120, k + 500)
        t0 = t_live + k
        by = g.y + g.fs * 0.55
        for i in range(13):
            ang = -80 + 160 * i / 12.0
            c = sc["fill"] if i % 2 == 0 else ACC[(i // 2) % len(ACC)]
            draw(1, t0, t0 + 1800, "\\an2\\pos(%s,%s)\\1c%s\\3c%s\\bord1\\alpha&HFF&\\frz0\\fscy20\\t(0,120,\\alpha&H30&)"
                                   "\\t(0,480,0.5,\\frz%s\\fscy100)\\t(900,1800,\\alpha&HFF&)" % (
                     f(g.x), f(by), col(c), col(sc["edge"]), f(ang)), shape_rect(4, g.fs * 2.0))
    elif fx in ("shatter", "crack") and g.kw_i == 0:
        return main, halo, both, k + 160
    return main, halo, both, None


def split_pieces(L, g, t_split, t_out):
    x, y, h = g.x, g.y, g.fs * 0.62
    if g.fx == "crack":
        pieces = [((x - h, y - h, x, y + h), (-3, 2), -4), ((x, y - h, x + h, y + h), (4, -2), 4)]
    else:
        pieces = [((x - h, y - h, x, y), (-9, -7), -9), ((x, y - h, x + h, y), (8, -9), 7),
                  ((x - h, y, x, y + h), (-7, 9), 6), ((x, y, x + h, y + h), (9, 8), -7)]
    d, end = 260, max(t_out, t_split + 400)
    for (x1, y1, x2, y2), (ox, oy), rz in pieces:
        clip = "\\clip(%s,%s,%s,%s)\\t(0,%d,\\clip(%s,%s,%s,%s))" % (
            f(x1), f(y1), f(x2), f(y2), d, f(x1 + ox), f(y1 + oy), f(x2 + ox), f(y2 + oy))
        pair(L, 2, t_split, end + 600, g, "\\move(%s,%s,%s,%s,0,%d)" % (f(x), f(y), f(x + ox), f(y + oy), d),
             "%s\\t(0,%d,\\frz%s)\\t(%d,%d,\\alpha&HFF&)" % (clip, d, f(rz * 0.3), end - t_split, end - t_split + 600),
             "", "", 0, L.sc["ha_sung"])


def render_ruby(L):
    sc = L.sc
    for st, en, rb in L.rubies:
        gs = L.glyphs[st:en + 1]
        lat = bool(re.search(r"[A-Za-z]", rb))
        fs = int(L.base * (0.36 if lat else 0.42))
        t1 = L.in_t + 500
        t2 = L.out_t + 600
        if L.orient == "h":
            x = (gs[0].x + gs[-1].x) / 2
            y = min(g.y - g.fs / 2 for g in gs) - fs * 0.6
            rot = ""
        else:
            x = gs[0].x + gs[0].fs * 0.5 + fs * 0.7
            y = (gs[0].y + gs[-1].y) / 2
            rot = "\\frz-90" if lat else ""
            if not lat:
                rb = "\\N".join(rb)
        c = RED if any(g.fx == "redpoint" for g in gs) else sc["fill"]
        ev(3, t1, t2, "sans" if lat else gs[0].font,
           "{\\an5\\fs%d\\pos(%s,%s)%s\\1c%s\\3c%s\\bord%s\\shad0\\blur0.5\\fad(300,400)\\fsp1}%s" % (
               fs, f(x), f(y), rot, col(c), col(sc["edge"]), f(max(1.2, fs * 0.06)), rb if not lat else esc(rb)))


def render_title():
    for key in ("title_time", "end_time"):
        if CFG.get(key) and CFG["title"]:
            T1, T2 = CFG[key]
            x, y = 120, 118
            fill, edge = PAPER, INK
            xx = x
            sf = font("sans")
            for i, c in enumerate(CFG["title"]):
                fs = 40 if c not in "lazy" or i < CFG["title"].find("lazy") else 58
                fk = "script" if i >= CFG["title"].find("lazy") and c.isalpha() else "sans"
                w = font(fk).adv(c, fs)
                t0 = T1 + i * 45
                if c.strip():
                    ox, oy, th = ease_org(xx + w / 2, y, xx + w / 2 + 40, y + 30)
                    ev(3, t0, T2 + 400, fk, "{\\an2\\fs%d\\pos(%s,%s)\\org(%s,%s)\\frz%s\\t(0,500,0.35,\\frz0)\\1c%s\\3c%s"
                                            "\\bord1.8\\shad0\\blur6\\alpha&HFF&\\t(0,400,\\blur0.5\\alpha&H00&)"
                                            "\\t(%d,%d,\\alpha&HFF&\\blur5)}%s" % (
                           fs, f(xx + w / 2), f(y + 14), f(ox), f(oy), f4(th), col(fill), col(edge),
                           T2 - t0, T2 - t0 + 400, esc(c)))
                xx += w + 1
            draw(2, T1 + 500, T2 + 300, "\\an7\\pos(%d,%d)\\1c%s\\alpha&H40&\\fscx0\\t(0,800,0.5,\\fscx100)"
                                        "\\t(%d,%d,\\alpha&HFF&)" % (x, y + 24, col(ACC[0]), T2 - T1 - 500, T2 - T1),
                 shape_rect(xx - x, 2))
            if CFG["title_sub"]:
                ev(3, T1 + 700, T2 + 300, "hand", "{\\an7\\fs26\\pos(%d,%d)\\1c%s\\3c%s\\bord1.4\\shad0\\fsp2\\alpha&HFF&"
                                                  "\\t(0,600,\\alpha&H20&)\\t(%d,%d,\\alpha&HFF&)}%s" % (
                       x, y + 36, col(fill), col(edge), T2 - T1 - 700, T2 - T1 - 200, esc(CFG["title_sub"])))


# ════════════════════════════════════════════════════════════════════
#  读写
# ════════════════════════════════════════════════════════════════════
def parse_time(s):
    s = s.strip()
    if not s:
        return None
    p = s.split(":")
    sec = float(p[-1])
    mins = int(p[-2]) if len(p) >= 2 else 0
    hrs = int(p[-3]) if len(p) >= 3 else 0
    return int(round((hrs * 3600 + mins * 60 + sec) * 1000))


def load(path):
    rows = []
    for raw in open(path, encoding="utf-8-sig"):
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("@"):
            key, _, val = line[1:].partition(" ")
            val = val.strip()
            if key in ("title_time", "end_time"):
                a, b = val.split("-")
                CFG[key] = (parse_time(a), parse_time(b))
            elif key in ("offset", "seed"):
                CFG[key] = int(float(val))
            elif key == "res":
                w, h = val.lower().split("x")
                CFG["res"] = (int(w), int(h))
            else:
                CFG[key] = val
            continue
        c = [x.strip() for x in line.split("|")]
        while len(c) < 4:
            c.append("")
        s, e = parse_time(c[0]), parse_time(c[1])
        if s is None or not c[3]:
            continue
        rows.append([s, e, c[2].lower() or "auto", "|".join(c[3:])])
    rows.sort(key=lambda r: r[0])
    off = CFG["offset"]
    lines = []
    for i, (s, e, lay, text) in enumerate(rows):
        if e is None:
            e = rows[i + 1][0] - 100 if i + 1 < len(rows) else s + 4000
        lines.append(Line(i, s + off, e + off, lay, text))
    return lines


def build(path, out, video=None):
    del EVENTS[:]
    FONTS.clear()
    lines = load(path)
    scene = Scene(video) if video else None
    choose_layouts(lines, scene)
    direct(lines)
    for L in lines:
        n = max(1, len(L.vis))
        L.in_t = int(L.S - (ENT[L.enter] + stag_of(L) * n * 0.45 + 80))
        L.swing = L.rng.choice((-1, 1)) * L.rng.uniform(0.8, 1.6)
    for i, L in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else None
        nn = lines[i + 2] if i + 2 < len(lines) else None
        out_t = L.E + 700
        if nxt:
            out_t = min(out_t, nxt.S + 750)
            if boxes_hit(nxt.box, L.box):
                out_t = min(out_t, nxt.in_t - 80)
        if nn:
            out_t = min(out_t, nn.in_t - 100)
        L.out_t = max(out_t, L.S + 500)
    render_title()
    for L in lines:
        render_line(L)

    def style(name, fnt, bold):
        return ("Style: %s,%s,58,&H00FFFFFF,&H00FFFFFF,&H00%s,&H00000000,%d,0,0,0,100,100,0,0,1,2,0,5,0,0,0,1"
                % (name, fnt, col(INK)[2:-1], -1 if bold else 0))
    head = ["[Script Info]", "; Don't say \"lazy\" — 聚散 · 动态歌词字幕 v3 · generated by dsl_fx.py",
            "Title: Don't say lazy kinetic lyrics v3", "ScriptType: v4.00+", "WrapStyle: 2",
            "ScaledBorderAndShadow: yes", "YCbCr Matrix: TV.709", "PlayResX: %d" % W(), "PlayResY: %d" % H(), "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
            "MarginL, MarginR, MarginV, Encoding"]
    head += [style(k, v[0], v[1]) for k, v in FONTSET.items()]
    head += [style("FX", "Arial", False), "", "[Events]",
             "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    EVENTS.sort(key=lambda e: (e[0], e[1]))
    body = ["Dialogue: %d,%s,%s,%s,,0,0,0,,%s" % (layer, ts(t1), ts(t2), st, tx) for t1, layer, t2, st, tx in EVENTS]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8-sig") as fp:
        fp.write("\n".join(head + body) + "\n")
    print("[ok] %s · %d lines · %d events" % (out, len(lines), len(EVENTS)), file=sys.stderr)
    for L in lines:
        print("   %6.2fs  %-2s %-6s %-9s→%-9s %-6s %s %s" % (L.S / 1000.0, L.layout, L.role, L.enter, L.exit, L.kara,
                                                        "墨" if L.dark else "白", L.plain), file=sys.stderr)
    return lines


def ff_path(p):
    return os.path.abspath(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def burn(lyrics, video, out, start=0.0, dur=0.0, crf=18, preset="medium"):
    if not shutil.which("ffmpeg"):
        sys.exit("需要 ffmpeg（含 libass）")
    ass = os.path.splitext(out)[0] + ".ass"
    build(lyrics, ass, video)
    vf = "ass='%s'" % ff_path(ass)
    if start:
        vf = "setpts=PTS+%s/TB,%s,setpts=PTS-STARTPTS" % (start, vf)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats"]
    if start:
        cmd += ["-ss", str(start)]
    cmd += ["-i", video]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-vf", vf, "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print("[ok] → %s" % out, file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description="Don't say \"lazy\" 聚散动态歌词字幕")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("lyrics")
    b.add_argument("-o", "--out", default="dont_say_lazy.ass")
    b.add_argument("--video", default=None)
    u = sub.add_parser("burn")
    u.add_argument("lyrics")
    u.add_argument("-i", "--video", required=True)
    u.add_argument("-o", "--out", default="dont_say_lazy_hardsub.mp4")
    u.add_argument("--start", type=float, default=0.0)
    u.add_argument("--dur", type=float, default=0.0)
    u.add_argument("--crf", type=int, default=18)
    u.add_argument("--preset", default="medium")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.lyrics, a.out, a.video)
    else:
        burn(a.lyrics, a.video, a.out, a.start, a.dur, a.crf, a.preset)


if __name__ == "__main__":
    main()
