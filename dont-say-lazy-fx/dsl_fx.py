#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Don't say "lazy" —— 留白排版 · 动态字 歌词字幕（v2，单语）

  python3 dsl_fx.py build  lyrics_timed.txt -o out.ass --video src.mp4        # 生成 ASS（按画面留白自动排版）
  python3 dsl_fx.py burn   lyrics_timed.txt -i src.mp4 -o out.mp4             # 压制硬字幕
  python3 dsl_fx.py burn   lyrics_timed.txt -i src.mp4 -o part.mp4 --start 60 --dur 30   # 只渲染一段

  · 每句歌词根据它播放时的画面，挑最“空”的区域放字（左下/右下/左上/右上/左右竖排…），
    暗画面用白字、亮画面用墨字，颜色克制。
  · 字随演唱逐字点亮；关键词有语义动效：lazy 犯困、crazy 乱抖、見えない 空心字、
    バタ足 扑腾、ピッチ 走音、赤点 红点、美 孔雀开屏、砕け/割れた 碎裂、七変化 变色 …
  · 歌词表：start | end | layout | 文本（/ 分音节，<厘秒> 时长；“他人（ひと）”括号为注音）
    layout 写 auto 自动；也可指定 bl br bc tl tr tc ml mr vl vr。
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
#  克制的配色：白 / 墨为主，低饱和点缀
# ════════════════════════════════════════════════════════════════════
INK = "2A2536"
PAPER = "FBF8F3"
ACC = ["E2A6B4", "9DBBD6", "B4CDB0", "E6CF9F", "B9A9D0"]   # 灰粉 灰蓝 灰绿 沙 灰紫
RED = "C9574F"

CFG = {
    "res": (1920, 1080),
    "offset": 0,
    "font_ja": ("MotoyaLMaru", True),
    "font_en": ("Comfortaa", True),
    "title": "", "title_sub": "", "title_time": None,
    "seed": 7,
}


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
        self.name, self.bold = name, bold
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


def font(lang):
    if lang not in FONTS:
        FONTS[lang] = Font(*CFG["font_" + lang])
    return FONTS[lang]


def is_wide(ch):
    return unicodedata.east_asian_width(ch) in ("W", "F")


def is_latin(ch):
    return ch.isascii() and (ch.isalpha() or ch in "'\"")


def is_kanji(ch):
    return "一" <= ch <= "鿿" or ch in "々〆"


# ════════════════════════════════════════════════════════════════════
#  输出 & 图形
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


# ════════════════════════════════════════════════════════════════════
#  画面分析：每句在播放期间哪里最“空”、多亮
# ════════════════════════════════════════════════════════════════════
class Scene:
    GW, GH, FPS = 160, 90, 5

    def __init__(self, video):
        import numpy as np
        self.np = np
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
        # 稍作模糊：让“线条密集区”连成片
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

# 关键词 → (动效, 放大倍数)
KEYWORDS = [
    ("lazy", "lazy", 1.8), ("crazy", "crazy", 2.0), ("見えない", "hollow", 1.0), ("バタ足", "paddle", 1.0),
    ("ピッチ", "pitch", 1.0), ("赤点", "redpoint", 1.0), ("美", "fan", 1.35), ("眠って", "sleep", 1.0),
    ("砕け", "shatter", 1.0), ("割れた", "crack", 1.0), ("全力", "power", 1.2), ("七変化", "seven", 1.12),
    ("翼", "wing", 1.0), ("休憩", "rest", 1.0),
]
NEEDS_ORG = {"lazy", "paddle", "pitch", "wing", "rest"}


class G:
    """一个字"""
    __slots__ = ("ch", "u", "fs", "w", "lang", "fx", "x", "y", "rot", "order", "k", "kend", "wordk", "wordend",
                 "dx_v", "dy_v", "kw_i")


class Line:
    def __init__(self, idx, S, E, layout, text):
        self.idx, self.S, self.E, self.layout_req, self.text = idx, S, E, layout, text
        self.rng = random.Random(CFG["seed"] * 1000 + idx)
        self.accent = ACC[idx % len(ACC)]
        self.parse()

    def parse(self):
        units, rubies = [], []          # units: [text, cs]
        for part in self.text.split("/"):
            m = re.match(r"^(.*?)(?:<(\d+)>)?((?:（[^）]*）)?)$", part)
            txt, cs, rb = m.group(1), m.group(2), m.group(3)
            if txt == "" and not rb:
                continue
            units.append([txt, int(cs) * 10 if cs else None])
            if rb:
                rubies.append((len(units) - 1, rb[1:-1]))
        # 音节时间
        known = sum(c for _, c in units if c is not None)
        free = [i for i, (_, c) in enumerate(units) if c is None]
        rest = max(0, (self.E - self.S) - known)
        t = self.S
        self.units = []
        for txt, c in units:
            d = c if c is not None else (rest / len(free) if free else 0)
            self.units.append((txt, t, t + d))
            t += d
        # 字
        self.glyphs = []
        for ui, (txt, s, e) in enumerate(self.units):
            chars = list(txt)
            n = max(1, len([c for c in chars if c.strip()]))
            j = 0
            for c in chars:
                g = G()
                g.ch, g.u = c, ui
                g.lang = "en" if (c.isascii() and not c.isspace()) else "ja"
                g.fx, g.kw_i = None, 0
                g.wordk = g.wordend = None
                g.k = s + (e - s) * j / n if g.lang == "ja" else s
                g.kend = e
                if c.strip():
                    j += 1
                self.glyphs.append(g)
        plain = "".join(g.ch for g in self.glyphs)
        self.plain = plain
        self.big = 1.0
        for word, fx, scale in KEYWORDS:
            for m in re.finditer(re.escape(word), plain):
                if fx in ("lazy", "crazy") and (m.start() > 0 and plain[m.start() - 1].isascii() and plain[m.start() - 1].isalpha()):
                    continue
                gs = self.glyphs[m.start():m.end()]
                for i, g in enumerate(gs):
                    g.fx, g.kw_i = fx, i
                    g.wordk = gs[0].k
                    g.wordend = gs[-1].kend
        # 注音：被注的是注音所在音节往前连续的汉字
        self.rubies = []
        for ui, rb in rubies:
            gi = [i for i, g in enumerate(self.glyphs) if g.u == ui]
            end = gi[-1]
            st = end
            while st - 1 >= 0 and is_kanji(self.glyphs[st - 1].ch):
                st -= 1
            self.rubies.append((st, end, rb))
        self.hook = "please don't say" in plain.lower()
        self.has_latin = sum(1 for g in self.glyphs if g.lang == "en" and g.ch.isalpha())
        self.kinetic = any(g.fx for g in self.glyphs)

    # ── 排版 ──
    def sizes(self, base):
        for g in self.glyphs:
            sc = 1.0
            for word, fx, s in KEYWORDS:
                if g.fx == fx:
                    sc = s
            g.fs = int(base * sc * (1.04 if g.lang == "en" else 1.0))
            g.w = font(g.lang).adv(g.ch, g.fs) if g.ch != " " else base * 0.32

    def place_stack(self, align, ax, yc):
        """副歌主句：上行小字 Please don't say，下行大字 "You are lazy"（海报式错落）"""
        q = next(i for i, g in enumerate(self.glyphs) if g.ch == '"')
        rows = [self.glyphs[:q], self.glyphs[q:]]
        base = 60
        self.base = base
        self.sizes(base)
        for g in rows[0]:
            g.fs = int(g.fs * 0.72)
            g.w = font(g.lang).adv(g.ch, g.fs) if g.ch != " " else g.fs * 0.32
        for g in rows[1]:
            g.fs = int(g.fs * 1.18)
            g.w = font(g.lang).adv(g.ch, g.fs) if g.ch != " " else g.fs * 0.32
        while rows[0] and rows[0][-1].ch == " ":
            rows[0][-1].w = 0
            break
        h0 = max(g.fs for g in rows[0])
        h1 = max(g.fs for g in rows[1])
        top = (yc - base / 2) if yc < H() / 2 else (yc + base / 2 - h0 - h1 + 8)
        ybots = [top + h0, top + h0 + h1 - 8]
        indent = [0, base * 0.9]
        xs_all = []
        order = 0
        for r, row in enumerate(rows):
            total = sum(g.w for g in row) + 2 * (len(row) - 1)
            if align == "left":
                x = ax + indent[r]
            elif align == "right":
                x = ax - total - indent[1 - r]
            else:
                x = ax - total / 2 + (indent[r] - base * 0.45)
            for g in row:
                g.x = x + g.w / 2
                g.y = ybots[r] - g.fs / 2
                g.rot = 0
                g.order = order
                order += 1
                x += g.w + 2
                xs_all += [g.x - g.w / 2, g.x + g.w / 2]
        self.box = (min(xs_all) - 24, top - 16, max(xs_all) + 24, ybots[1] + 18)
        self.orient = "h"
        self.anchor = (ax, yc)

    def place_h(self, align, ax, yc):
        if self.hook and '"' in self.plain:
            return self.place_stack(align, ax, yc)
        base = 64 if self.hook else 58
        for _ in range(3):
            self.sizes(base)
            sp = 2
            total = sum(g.w for g in self.glyphs) + sp * (len(self.glyphs) - 1)
            if total <= W() - 240:
                break
            base = int(base * (W() - 240) / total)
        self.base = base
        x = ax if align == "left" else (ax - total if align == "right" else ax - total / 2)
        ybot = yc + base / 2
        for i, g in enumerate(self.glyphs):
            g.x = x + g.w / 2
            g.y = ybot - g.fs / 2
            g.rot = 0
            g.order = i
            x += g.w + sp
        top = min(g.y - g.fs / 2 for g in self.glyphs) - (base * 0.5 if self.rubies else 0)
        xs = [g.x - g.w / 2 for g in self.glyphs] + [g.x + g.w / 2 for g in self.glyphs]
        self.box = (min(xs) - 24, top - 18, max(xs) + 24, ybot + 22)
        self.orient = "h"
        self.anchor = ((min(xs) if align != "right" else max(xs)), yc)

    def place_v(self, xc, ytop):
        base = 54
        self.sizes(base)
        self.base = base
        sp = 4
        y = ytop
        for i, g in enumerate(self.glyphs):
            if g.ch == " ":
                slot = base * 0.45
            elif g.lang == "en":
                slot = g.w
            else:
                slot = g.fs
            g.x, g.y, g.rot = xc, y + slot / 2, 0
            if g.lang == "en" or g.ch in ROT_V:
                g.rot = -90
            if g.ch in SMALL:
                g.x += g.fs * 0.1
                g.y -= g.fs * 0.1
            if g.ch in PUNCT_V:
                g.x += g.fs * 0.32
                g.y -= g.fs * 0.32
            g.order = i
            y += slot + sp
        maxfs = max(g.fs for g in self.glyphs)
        self.box = (xc - maxfs / 2 - 22 - (base * 0.5 if self.rubies else 0), ytop - 16, xc + maxfs / 2 + 22, y + 10)
        self.orient = "v"
        self.anchor = (xc, ytop)
        self.vlen = y - ytop

    CANDS = {
        "bl": ("h", "left", 120, 0.845), "br": ("h", "right", -120, 0.845), "bc": ("h", "center", 0.5, 0.865),
        "tl": ("h", "left", 120, 0.15), "tr": ("h", "right", -120, 0.15), "tc": ("h", "center", 0.5, 0.125),
        "ml": ("h", "left", 120, 0.5), "mr": ("h", "right", -120, 0.5),
        "vl": ("v", None, 112, 0.1), "vr": ("v", None, -112, 0.1),
    }
    PRIOR = {"bl": 0.0, "br": 0.0, "bc": 0.22, "tl": 0.1, "tr": 0.1, "tc": 0.3, "ml": 0.5, "mr": 0.5,
             "vl": 0.08, "vr": 0.08}

    def apply(self, name):
        o, al_, x, y = self.CANDS[name]
        if o == "h":
            if al_ == "left":
                ax = x
            elif al_ == "right":
                ax = W() + x
            else:
                ax = W() * x
            self.place_h(al_, ax, H() * y)
        else:
            self.place_v(x if x > 0 else W() + x, H() * y)
        self.layout = name

    def v_ok(self):
        if self.hook or self.has_latin > 6:
            return False
        self.place_v(100, 100)
        return self.vlen <= H() * 0.8


def boxes_hit(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def choose_layouts(lines, scene):
    hist = []
    tt = CFG["title_time"]
    for i, L in enumerate(lines):
        if L.layout_req and L.layout_req != "auto":
            L.apply(L.layout_req)
            hist.append(L)
            continue
        names = [n for n in Line.CANDS if Line.CANDS[n][0] == "h"] + (["vl", "vr"] if L.v_ok() else [])
        if L.hook:
            names = [n for n in names if n not in ("ml", "mr")]
        best = None
        for n in names:
            L.apply(n)
            if tt and L.S - 400 < tt[1] + 300 and n in ("tl", "tc", "vl"):
                continue
            cost = L_prior = Line.PRIOR[n]
            # 不与仍在屏幕上的前两句相撞
            clash = False
            for P in hist[-2:]:
                if P.E + 650 > L.S - 400 and boxes_hit(P.box, L.box):
                    clash = True
            if clash:
                continue
            if hist and hist[-1].layout == n:
                cost += 0.8
            if len(hist) > 1 and hist[-2].layout == n:
                cost += 0.25
            if scene is not None:
                b, lum = scene.stats(L.S - 300, L.E + 300, L.box)
                cost += b
            cost += L.rng.uniform(0, 0.12)            # 一点随机，避免机械
            if best is None or cost < best[0]:
                best = (cost, n)
        L.apply(best[1] if best else ("bc" if L.orient == "h" else "bc"))
        hist.append(L)
    # 配色 & 倾斜
    for L in lines:
        lum = 60.0
        if scene is not None:
            _, lum = scene.stats(L.S - 300, L.E + 300, L.box)
        L.dark = lum > 150                     # 亮画面 → 墨字
        L.slant = 0.0
        if L.orient == "h" and not L.kinetic and L.rng.random() < 0.55:
            L.slant = L.rng.choice((-1, 1)) * L.rng.uniform(1.5, 3.0)


# ════════════════════════════════════════════════════════════════════
#  渲染
# ════════════════════════════════════════════════════════════════════
ENT, EXD = 340, 420


def scheme(L):
    if L.dark:
        return dict(fill=INK, edge=PAPER, halo=PAPER, ha_un=0xA8, ha_sung=0x48, bw=0.03, hb=0.15, hblur=7)
    return dict(fill=PAPER, edge=INK, halo=INK, ha_un=0xC4, ha_sung=0x7A, bw=0.036, hb=0.13, hblur=6)


UNSUNG = 0x78


def pair(L, layer, t1, t2, g, place, common, main_x, halo_x, sc, alpha_main, alpha_halo, txt=None):
    style = "EN" if g.lang == "en" else "JA"
    txt = esc(g.ch) if txt is None else txt
    rot = "\\frz%s" % f(g.rot) if g.rot else ""
    base = "\\an5\\fs%d%s%s%s" % (g.fs, place, rot, common)
    ev(layer, t1, t2, style, "{%s\\1c%s\\3c%s\\bord%s\\shad0\\blur%s\\alpha%s%s}%s" % (
        base, col(sc["halo"]), col(sc["halo"]), f(g.fs * sc["hb"]), sc["hblur"], al(alpha_halo), halo_x, txt))
    ev(layer + 1, t1, t2, style, "{%s\\1c%s\\3c%s\\bord%s\\shad0\\blur0.6\\alpha%s%s}%s" % (
        base, col(sc["fill"]), col(sc["edge"]), f(max(1.6, g.fs * sc["bw"])), al(alpha_main), main_x, txt))


def drift_vec(L):
    return {"bl": (16, 0), "tl": (16, 0), "ml": (14, 0), "br": (-16, 0), "tr": (-16, 0), "mr": (-14, 0),
            "bc": (0, -6), "tc": (0, 6), "vl": (0, 14), "vr": (0, 14)}[L.layout]


def render_line(L):
    sc = scheme(L)
    gl = [g for g in L.glyphs if g.ch.strip()]
    n = max(1, len(gl))
    stag = min(34 if L.orient == "h" else 42, 480 / n)
    stag_o = min(22, 300 / n)
    dx, dy = drift_vec(L)
    ex, ey = (0, 18) if L.orient == "h" else (0, -22)
    oex, oey = (0, -12) if L.orient == "h" else (0, 14)
    org = ""
    if L.slant:
        org = "\\org(%s,%s)" % (f(L.anchor[0]), f(L.anchor[1]))
    slant = "\\frz%s" % f(L.slant) if L.slant else ""
    for j, g in enumerate(gl):
        t_in = L.in_t + j * stag
        t_live = t_in + ENT
        t_out = L.out_t + j * stag_o
        if t_out <= t_live + 50:
            t_out = t_live + 50
        life = t_out - t_live
        sung0 = g.k <= t_live
        a_main = 0 if sung0 else UNSUNG
        a_halo = sc["ha_sung"] if sung0 else sc["ha_un"]
        rot_tag = slant if not g.rot else ""
        # 入场
        mv = "\\move(%s,%s,%s,%s,0,%d)" % (f(g.x + ex), f(g.y + ey), f(g.x), f(g.y), ENT)
        common = "%s%s\\fscx92\\fscy92\\t(0,%d,0.5,\\fscx100\\fscy100)" % (org, rot_tag, ENT)
        hollow_pre = g.fx == "hollow" and not sung0
        if hollow_pre:
            mtags = "\\3c%s\\1a&HFF&\\3a&HFF&\\t(0,%d,\\3a%s)" % (col(sc["fill"]), ENT, al(a_main))
        else:
            mtags = "\\t(0,%d,\\alpha%s)" % (ENT, al(a_main))
        mtags += "\\blur6\\t(0,%d,0.6,\\blur0.6)" % ENT
        htags = "\\t(0,%d,\\alpha%s)" % (ENT, al(0xFF if hollow_pre else a_halo))
        pair(L, 2, t_in, t_live, g, mv, common, mtags, htags, sc, 0xFF, 0xFF)
        # 演唱
        k = int(max(0, g.k - t_live))
        endpos = (g.x + dx, g.y + dy)
        place = "\\move(%s,%s,%s,%s)" % (f(g.x), f(g.y), f(endpos[0]), f(endpos[1]))
        main_x, halo_x, common = "", "", "%s%s" % (org, rot_tag)
        if not sung0:
            main_x += "\\t(%d,%d,\\alpha&H00&\\fscx108\\fscy108)\\t(%d,%d,\\fscx100\\fscy100)" % (k, k + 90, k + 90, k + 280)
            halo_x += "\\t(%d,%d,\\alpha%s)" % (k, k + 90, al(sc["ha_sung"]))
            if g.fx == "hollow":
                main_x = "\\3c%s\\1a&HFF&" % col(sc["fill"]) + main_x + "\\t(%d,%d,\\1a&H00&\\3c%s)" % (
                    k, k + 160, col(sc["edge"]))
                halo_x = "\\t(0,1,\\alpha&HFF&)" + halo_x
        fx_main, fx_halo, fx_common, split_at = kinetic(L, g, t_live, k, life, sc)
        main_x += fx_main
        halo_x += fx_halo
        common += fx_common
        live_end = t_out if split_at is None else t_live + split_at
        pair(L, 2, t_live, live_end, g, place, common, main_x, halo_x, sc, a_main if not g.fx == "hollow" or sung0 else UNSUNG,
             a_halo if g.fx != "hollow" or sung0 else 0xFF)
        if split_at is not None:
            split_pieces(L, g, t_live + split_at, t_out, endpos, life, split_at, sc)
            continue
        # 退场
        sung_end = g.k < t_out
        fin = final_state(L, g)
        pair(L, 2, t_out, t_out + EXD, g,
             "\\move(%s,%s,%s,%s)" % (f(endpos[0]), f(endpos[1]), f(endpos[0] + oex), f(endpos[1] + oey)),
             "%s%s%s\\t(0,%d,1.3,\\blur5\\fscx96\\fscy96)" % (org, rot_tag, fin, EXD),
             "\\t(0,%d,\\alpha&HFF&)" % EXD, "\\t(0,%d,\\alpha&HFF&)" % (EXD - 80), sc,
             0 if sung_end else UNSUNG, sc["ha_sung"] if sung_end else sc["ha_un"])
    render_ruby(L, sc, stag, dx, dy)
    render_progress(L, sc, gl, stag, dx, dy)


def final_state(L, g):
    """退场时保持关键词动效的最终姿态"""
    if g.fx == "lazy":
        dx, dy = drift_vec(L)
        return "\\org(%s,%s)\\frz%s\\fscy94" % (f(g.x + dx), f(g.y + dy + g.fs * 0.42), f(-LAZY_ANG[g.kw_i % 4]))
    if g.fx == "crazy":
        return "\\frz%s" % f(crazy_final(L, g))
    if g.fx == "redpoint":
        return "\\1c%s" % col(RED)
    if g.fx == "sleep":
        return "\\frz-4"
    return ""


LAZY_ANG = [8, 17, 28, 44]


def crazy_final(L, g):
    return random.Random(L.idx * 97 + g.kw_i).uniform(-8, 8)


def org_far(g):
    return "\\org(%s,%s)" % (f(g.x - 2600), f(g.y))


def dy_deg(px):
    """org 在左侧 2600px 时，旋转多少度 ≈ 竖直位移 px（正值向上）"""
    return math.degrees(math.asin(max(-1, min(1, px / 2600.0))))


def kinetic(L, g, t_live, k, life, sc):
    """→ (main 额外, halo 额外, 两层共有, 碎裂时刻或 None)"""
    fx = g.fx
    if not fx:
        return "", "", "", None
    rng = random.Random(L.idx * 131 + g.order)
    we = int(max(0, g.wordend - t_live)) if g.wordend is not None else k + 300
    both, main, halo = "", "", ""
    if fx == "lazy":
        K = k + 140 + g.kw_i * 90
        both = "\\org(%s,%s)\\t(%d,%d,0.6,\\frz%s\\fscy94)" % (
            f(g.x + drift_vec(L)[0] * 0.5), f(g.y + g.fs * 0.42), K, K + 520, f(-LAZY_ANG[g.kw_i % 4]))
        if g.kw_i == 3:
            for zi in range(3):
                zt = t_live + K + 120 + zi * 300
                d = 1300
                zx, zy = g.x + g.fs * 0.35, g.y - g.fs * 0.6
                ev(5, zt, zt + d, "EN", "{\\an5\\fs%d\\move(%s,%s,%s,%s)\\1c%s\\3c%s\\bord1.8\\shad0\\alpha&HFF&"
                                        "\\t(0,200,\\alpha&H10&)\\t(700,%d,\\alpha&HFF&)\\frz12}z" % (
                       34 + zi * 10, f(zx), f(zy), f(zx + 40 + zi * 12), f(zy - 70 - zi * 10),
                       col(L.accent), col(INK if not L.dark else PAPER), d))
    elif fx == "crazy":
        K = k + 60
        t = K
        seq = ""
        while t < K + 1150:
            seq += "\\t(%d,%d,\\frz%s\\fscx%d\\fscy%d)" % (t, t + 70, f(rng.uniform(-15, 15)),
                                                         rng.randint(86, 120), rng.randint(86, 120))
            t += 70
        seq += "\\t(%d,%d,\\frz%s\\fscx100\\fscy100)" % (t, t + 200, f(crazy_final(L, g)))
        both = seq
    elif fx == "paddle":
        K = we + 60
        both = org_far(g)
        t, s, cnt = K, (1 if g.kw_i % 2 == 0 else -1), 0
        while t < life - 200 and cnt < 40:
            both += "\\t(%d,%d,\\frz%s)" % (t, t + 150, f(s * dy_deg(9)))
            s, t, cnt = -s, t + 160, cnt + 1
        both += "\\t(%d,%d,\\frz0)" % (t, t + 150)
    elif fx == "pitch":
        off = [14, -11, 18][g.kw_i % 3]
        both = org_far(g) + "\\t(%d,%d,0.5,\\frz%s)" % (k + 60, k + 260, f(dy_deg(off)))
    elif fx == "wing":
        both = org_far(g) + "\\t(%d,%d,0.6,\\frz%s)" % (k + 80, k + 700, f(dy_deg(16)))
    elif fx == "rest":
        both = org_far(g) + "\\t(%d,%d,0.5,\\frz%s\\fscy95)" % (we + 200, we + 800, f(dy_deg(-8)))
    elif fx == "sleep":
        K = we + 200
        main = "\\t(%d,%d,\\alpha&H88&\\blur1.4\\frz-4)" % (K, K + 1200)
        halo = "\\t(%d,%d,\\frz-4)" % (K, K + 1200)
        if g.kw_i == 0:
            zt = t_live + K
            ev(5, zt, zt + 1400, "EN", "{\\an5\\fs26\\move(%s,%s,%s,%s)\\1c%s\\bord0\\shad0\\alpha&HFF&"
                                       "\\t(0,200,\\alpha&H30&)\\t(800,1400,\\alpha&HFF&)}z" % (
                   f(g.x + g.fs), f(g.y - g.fs * 0.7), f(g.x + g.fs * 1.6), f(g.y - g.fs * 1.6), col(L.accent)))
    elif fx == "power":
        both = "\\t(%d,%d,\\fscx138\\fscy138)\\t(%d,%d,0.7,\\fscx100\\fscy100)" % (k, k + 80, k + 80, k + 420)
        halo = "\\t(%d,%d,\\alpha&H10&)\\t(%d,%d,\\alpha%s)" % (k, k + 80, k + 80, k + 600, al(sc["ha_sung"]))
    elif fx == "seven":
        cyc = ACC + [RED, sc["fill"]]
        rng.shuffle(cyc[:-1])
        t = k
        for c in cyc[:-1]:
            main += "\\t(%d,%d,\\1c%s)" % (t, t + 60, col(c))
            t += 95
        main += "\\t(%d,%d,\\1c%s)" % (t, t + 120, col(sc["fill"]))
        both = "\\t(%d,%d,\\frx360)" % (k, k + 650)
    elif fx == "redpoint":
        main = "\\t(%d,%d,\\1c%s)" % (k, k + 140, col(RED))
        if g.kw_i == 1:
            t0 = t_live + k + 120
            dx, dy = drift_vec(L)
            frac = max(0.0, min(1.0, (k + 120) / float(max(1, life))))
            px = g.x + g.w / 2 + 12 + dx * frac
            py = g.y - g.fs * 0.42 + dy * frac
            rest = max(200, life - k - 120)
            draw(5, t0, t0 + rest + EXD,
                 "\\an5\\move(%s,%s,%s,%s,0,%d)\\1c%s\\fscx0\\fscy0\\t(0,140,\\fscx150\\fscy150)\\t(140,260,\\fscx100\\fscy100)"
                 "\\t(%d,%d,\\alpha&HFF&)" % (f(px), f(py), f(px + dx * (1 - frac)), f(py + dy * (1 - frac)), rest,
                                             col(RED), rest, rest + EXD), shape_circle(8))
            draw(4, t0, t0 + 520, "\\an5\\pos(%s,%s)\\1a&HFF&\\3c%s\\bord3\\fscx30\\fscy30"
                                  "\\t(0,520,0.5,\\fscx260\\fscy260\\bord0\\3a&HFF&)" % (f(px), f(py), col(RED)),
                 shape_circle(10))
    elif fx == "fan":
        both = "\\t(%d,%d,\\fscx125\\fscy125)\\t(%d,%d,\\fscx100\\fscy100)" % (k, k + 120, k + 120, k + 500)
        t0 = t_live + k
        cx, by = g.x, g.y + g.fs * 0.55
        for i in range(13):
            ang = -80 + 160 * i / 12.0
            c = sc["fill"] if i % 2 == 0 else ACC[(i // 2) % len(ACC)]
            draw(1, t0, t0 + 1800,
                 "\\an2\\pos(%s,%s)\\1c%s\\3c%s\\bord1\\alpha&HFF&\\frz0\\fscy20\\t(0,120,\\alpha&H30&)"
                 "\\t(0,480,0.5,\\frz%s\\fscy100)\\t(900,1800,\\alpha&HFF&)" % (
                     f(cx), f(by), col(c), col(sc["edge"]), f(ang)),
                 shape_rect(4, g.fs * 2.0))
    elif fx in ("shatter", "crack"):
        if (fx == "shatter" and g.kw_i == 0) or (fx == "crack" and g.kw_i == 0):
            return main, halo, both, k + 160
    return main, halo, both, None


def split_pieces(L, g, t_split, t_out, endpos, life, split_rel, sc):
    """把一个字切成几块，裂开后停住，随行退场"""
    frac = max(0.0, min(1.0, split_rel / float(max(1, life))))
    dx, dy = drift_vec(L)
    x = g.x + dx * frac
    y = g.y + dy * frac
    h = g.fs * 0.62
    if g.fx == "crack":
        pieces = [((x - h, y - h, x, y + h), (-3, 2), -4), ((x, y - h, x + h, y + h), (4, -2), 4)]
    else:
        pieces = [((x - h, y - h, x, y), (-9, -7), -9), ((x, y - h, x + h, y), (8, -9), 7),
                  ((x - h, y, x, y + h), (-7, 9), 6), ((x, y, x + h, y + h), (9, 8), -7)]
    d = 260
    end = max(t_out, t_split + 400)
    for (x1, y1, x2, y2), (ox, oy), rz in pieces:
        clip = "\\clip(%s,%s,%s,%s)\\t(0,%d,\\clip(%s,%s,%s,%s))" % (
            f(x1), f(y1), f(x2), f(y2), d, f(x1 + ox), f(y1 + oy), f(x2 + ox), f(y2 + oy))
        pair(L, 2, t_split, end + EXD, g, "\\move(%s,%s,%s,%s,0,%d)" % (f(x), f(y), f(x + ox), f(y + oy), d),
             "%s\\t(0,%d,\\frz%s)\\t(%d,%d,\\alpha&HFF&)" % (clip, d, f(rz * 0.3), end - t_split, end - t_split + EXD),
             "", "", sc, 0, sc["ha_sung"])


def render_ruby(L, sc, stag, dx, dy):
    for st, en, rb in L.rubies:
        gs = L.glyphs[st:en + 1]
        lang = "en" if re.search(r"[A-Za-z]", rb) else "ja"
        fs = int(L.base * (0.36 if lang == "en" else 0.42))
        t1 = L.in_t + gs[0].order * stag + 140
        t2 = L.out_t + EXD
        if L.orient == "h":
            x = (gs[0].x + gs[-1].x) / 2
            y = min(g.y - g.fs / 2 for g in gs) - fs * 0.6
            rot = ""
        else:
            x = gs[0].x + gs[0].fs * 0.5 + fs * 0.7
            y = (gs[0].y + gs[-1].y) / 2
            rot = "\\frz-90" if lang == "en" else ""
            if lang == "ja":
                rb = "\\N".join(rb)
        org = "\\org(%s,%s)\\frz%s" % (f(L.anchor[0]), f(L.anchor[1]), f(L.slant)) if L.slant else ""
        style = "EN" if lang == "en" else "JA"
        c = RED if any(g.fx == "redpoint" for g in gs) else sc["fill"]
        ev(3, t1, t2, style, "{\\an5\\fs%d\\move(%s,%s,%s,%s)%s%s\\1c%s\\3c%s\\bord%s\\shad0\\blur0.5"
                             "\\fad(250,%d)\\fsp1}%s" % (fs, f(x), f(y), f(x + dx), f(y + dy), org, rot, col(c),
                                                        col(sc["edge"]), f(max(1.2, fs * 0.06)), EXD,
                                                        rb if lang == "ja" else esc(rb)))


def render_progress(L, sc, gl, stag, dx, dy):
    """克制的演唱进度线（点缀色）"""
    if not gl or (L.hook and '"' in L.plain):
        return
    t1 = L.in_t + 200
    t2 = L.out_t + EXD
    rel = lambda t: int(max(0, t - t1))
    org = "\\org(%s,%s)\\frz%s" % (f(L.anchor[0]), f(L.anchor[1]), f(L.slant)) if L.slant else ""
    if L.orient == "h":
        x1 = gl[0].x - gl[0].w / 2
        x2 = gl[-1].x + gl[-1].w / 2
        y = max(g.y + g.fs / 2 for g in gl) + 6
        tot = max(1.0, x2 - x1)
        steps = ""
        for g in gl:
            pct = (g.x + g.w / 2 - x1) / tot * 100
            steps += "\\t(%d,%d,\\fscx%s)" % (rel(g.k), rel(g.k) + 160, f(pct))
        draw(1, t1, t2, "\\an7\\move(%s,%s,%s,%s)%s\\1c%s\\alpha&H58&\\fscx0%s\\t(%d,%d,\\alpha&HFF&)" % (
            f(x1), f(y), f(x1 + dx), f(y + dy), org, col(L.accent), steps, t2 - t1 - EXD, t2 - t1),
             shape_rect(tot, 2.5))
    else:
        y1 = gl[0].y - gl[0].fs / 2
        y2 = gl[-1].y + gl[-1].fs / 2
        x = gl[0].x - L.base * 0.5 - 12
        tot = max(1.0, y2 - y1)
        steps = ""
        for g in gl:
            pct = (g.y + g.fs / 2 - y1) / tot * 100
            steps += "\\t(%d,%d,\\fscy%s)" % (rel(g.k), rel(g.k) + 160, f(pct))
        draw(1, t1, t2, "\\an7\\move(%s,%s,%s,%s)\\1c%s\\alpha&H58&\\fscy0%s\\t(%d,%d,\\alpha&HFF&)" % (
            f(x), f(y1), f(x + dx), f(y1 + dy), col(L.accent), steps, t2 - t1 - EXD, t2 - t1),
             shape_rect(2.5, tot))


def render_title(scene):
    for key in ("title_time", "end_time"):
        if CFG.get(key) and CFG["title"]:
            _title_tag(scene, *CFG[key])


def _title_tag(scene, T1, T2):
    lum = scene.stats(T1, T2, (90, 70, 900, 220))[1] if scene else 60
    fill, edge = (INK, PAPER) if lum > 150 else (PAPER, INK)
    x, y = 120, 120
    en = font("en")
    fs = 42
    xx = x
    for i, c in enumerate(CFG["title"]):
        w = en.adv(c, fs)
        t0 = T1 + i * 40
        if c.strip():
            ev(3, t0, T2 + 300, "EN", "{\\an5\\fs%d\\move(%s,%s,%s,%s,0,300)\\1c%s\\3c%s\\bord1.8\\shad0\\blur6"
                                      "\\alpha&HFF&\\t(0,300,\\blur0.5\\alpha&H00&)\\t(%d,%d,\\alpha&HFF&\\blur4)}%s" % (
                   fs, f(xx + w / 2), f(y + 14), f(xx + w / 2 + 10), f(y), col(fill), col(edge),
                   T2 - t0, T2 - t0 + 300, esc(c)))
        xx += w + 1
    draw(2, T1 + 300, T2 + 300, "\\an7\\pos(%d,%d)\\1c%s\\alpha&H40&\\fscx0\\t(0,700,0.5,\\fscx100)"
                                "\\t(%d,%d,\\alpha&HFF&)" % (x, y + 34, col(ACC[0]), T2 - T1 - 300, T2 - T1),
         shape_rect(xx - x, 2))
    if CFG["title_sub"]:
        ev(3, T1 + 500, T2 + 300, "JA", "{\\an7\\fs24\\pos(%d,%d)\\1c%s\\3c%s\\bord1.4\\shad0\\fsp2\\alpha&HFF&"
                                        "\\t(0,500,\\alpha&H20&)\\t(%d,%d,\\alpha&HFF&)}%s" % (
               x, y + 46, col(fill), col(edge), T2 - T1 - 500, T2 - T1 - 200, esc(CFG["title_sub"])))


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
            if key.startswith("font_"):
                name, _, b = val.partition("|")
                CFG[key] = (name.strip(), b.strip().lower() in ("1", "-1", "bold", "true", ""))
            elif key in ("title_time", "end_time"):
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
    for i, L in enumerate(lines):
        L.in_t = L.S - 380
    for i, L in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else None
        nn = lines[i + 2] if i + 2 < len(lines) else None
        out_t = L.E + 700
        if nxt:
            out_t = min(out_t, nxt.S + 750)
            if boxes_hit(nxt.box, L.box):
                out_t = min(out_t, nxt.in_t - 60)
        if nn:
            out_t = min(out_t, nn.in_t - 80)
        L.out_t = max(out_t, L.S + 400)
    render_title(scene)
    for L in lines:
        render_line(L)

    def style(name, fnt, size, bold):
        return ("Style: %s,%s,%d,&H00FFFFFF,&H00FFFFFF,&H00%s,&H00000000,%d,0,0,0,100,100,0,0,1,2,0,5,0,0,0,1"
                % (name, fnt, size, col(INK)[2:-1], -1 if bold else 0))
    head = [
        "[Script Info]",
        "; Don't say \"lazy\" — 留白排版 · 动态字 歌词字幕 · generated by dsl_fx.py",
        "Title: Don't say lazy kinetic lyrics",
        "ScriptType: v4.00+",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "PlayResX: %d" % W(),
        "PlayResY: %d" % H(),
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        style("JA", CFG["font_ja"][0], 58, CFG["font_ja"][1]),
        style("EN", CFG["font_en"][0], 58, CFG["font_en"][1]),
        style("FX", "Arial", 20, False),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    EVENTS.sort(key=lambda e: (e[0], e[1]))
    body = ["Dialogue: %d,%s,%s,%s,,0,0,0,,%s" % (layer, ts(t1), ts(t2), st, tx) for t1, layer, t2, st, tx in EVENTS]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8-sig") as fp:
        fp.write("\n".join(head + body) + "\n")
    print("[ok] %s · %d lines · %d events" % (out, len(lines), len(EVENTS)), file=sys.stderr)
    for L in lines:
        print("   %6.2fs  %-2s %s %s" % (L.S / 1000.0, L.layout, "墨" if L.dark else "白", L.plain), file=sys.stderr)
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
    ap = argparse.ArgumentParser(description="Don't say \"lazy\" 留白排版·动态字 歌词字幕")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("lyrics")
    b.add_argument("-o", "--out", default="dont_say_lazy.ass")
    b.add_argument("--video", default=None, help="用于分析画面留白（不给则不做画面分析）")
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
