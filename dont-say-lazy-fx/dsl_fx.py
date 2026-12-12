#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Don't say "lazy" —— 轻音风 · 双语特效字幕生成器 (ASS)

  python3 dsl_fx.py build   lyrics.txt -o out.ass                       # 歌词表 → 特效 ASS
  python3 dsl_fx.py preview lyrics.txt -o preview.mp4 [--video v.mp4]   # 预览（无视频时用纯色背景）
  python3 dsl_fx.py burn    lyrics.txt -i video.mp4 -o out.mp4          # 压制硬字幕
  python3 dsl_fx.py lrc2txt song.lrc [--trans zh.lrc] > lyrics.txt      # LRC → 歌词表

风格：马卡龙配色的“贴纸字”（白字 + 彩色内描边 + 墨色外描边），果冻弹跳卡拉OK，
音符 / 泡泡 / 星星粒子，副歌彩带礼炮。只依赖 Python 3 标准库；有 Pillow 时按真实字体度量排版。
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
#  调色板：马卡龙
# ════════════════════════════════════════════════════════════════════
INK = "3A3157"        # 外描边（偏紫的墨色，白底黑底都清楚）
WHITE = "FFFFFF"
CREAM = "FFF7E8"
SOFT = "CFC8DE"       # 未唱的内描边
PINK = "FF79AE"
PEACH = "FFA477"
LEMON = "FFD23F"
MINT = "4FD8B0"
SKY = "5CBCFF"
LAV = "A98BFF"
RAINBOW = [PINK, PEACH, LEMON, MINT, SKY, LAV]
THEMES = [PINK, SKY, MINT, LAV, PEACH]

CFG = {
    "res": (1920, 1080),
    "offset": 0,
    "font_ja": ("MotoyaLMaru", True),
    "font_en": ("Comfortaa", True),
    "font_zh": ("LXGW WenKai", True),
    "font_note": ("Noto Sans CJK JP", True),
    "title": "", "title_ja": "", "title_zh": "", "title_time": None,
    "credit": "",
    "lyric_y": 0.835,
    "title_y": 0.80,
    "seed": 20091,
}


def W():
    return CFG["res"][0]


def H():
    return CFG["res"][1]


def col(rgb):
    return "&H%s%s%s&" % (rgb[4:6], rgb[2:4], rgb[0:2])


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
#  字体度量（复刻 libass 的 \fs 语义：usWinAscent+usWinDescent = fs）
# ════════════════════════════════════════════════════════════════════
def _sfnt_metrics(path, index):
    try:
        with open(path, "rb") as fp:
            data = fp.read()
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
            self.cache[ch] = self.pil.getlength(ch) / 1000.0 if self.pil is not None else _guess_em(ch)
        return self.cache[ch] * self.k * fs


def _guess_em(ch):
    if is_wide(ch):
        return 1.0
    if ch == " ":
        return 0.28
    if ch in "il.,:;'!|":
        return 0.3
    return 0.72 if (ch.isupper() or ch in "mwMW") else 0.58


FONTS = {}


def font(lang):
    if lang not in FONTS:
        FONTS[lang] = Font(*CFG["font_" + lang])
    return FONTS[lang]


# ════════════════════════════════════════════════════════════════════
#  文本切分
# ════════════════════════════════════════════════════════════════════
def is_wide(ch):
    return unicodedata.east_asian_width(ch) in ("W", "F")


ATTACH_PREV = set("ゃゅょっぁぃぅぇぉゎゕゖャュョッァィゥェォヮヵヶーゝゞヽヾ〜～、。，．！？!?,.・…‥」』）〕】》〉”’)\"' ")
ATTACH_NEXT = set("「『（〔【《〈“‘(")


def latin_line(text):
    lat = sum(1 for c in text if c.isascii() and c.isalpha())
    wide = sum(1 for c in text if is_wide(c))
    return lat > wide


def parse_syllables(text):
    text = text.strip()
    if "/" in text:
        out = []
        for part in text.split("/"):
            m = re.match(r"^(.*?)<(\d+)>\s*$", part)
            if m:
                out.append((m.group(1), int(m.group(2))))
            elif part != "":
                out.append((part, None))
        return out
    if latin_line(text):
        return [(w, None) for w in re.findall(r"\S+\s*", text)]
    units, pend = [], ""
    for ch in text:
        if ch in ATTACH_NEXT:
            pend += ch
        elif ch in ATTACH_PREV and units:
            units[-1] += ch
        else:
            units.append(pend + ch)
            pend = ""
    if pend:
        units.append(pend)
    return [(u, None) for u in units]


def syl_weight(s):
    core = s.strip()
    if not core:
        return 0.0
    if latin_line(core):
        return 0.55 + 0.17 * sum(c.isalpha() for c in core)
    return sum(0.45 if c in ATTACH_PREV else (0.0 if c in ATTACH_NEXT else 1.0) for c in core)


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


def shape_star(r):
    i = r * 0.3
    return "m 0 %s l %s %s %s 0 %s %s 0 %s %s %s %s 0 %s %s" % tuple(
        f(v) for v in (-r, i, -i, r, i, i, r, -i, i, -r, -i, -i))


def shape_capsule(w, h):
    r = h / 2.0
    c = r * 0.5523
    return ("m %s 0 l %s 0 b %s 0 %s %s %s %s b %s %s %s %s %s %s l %s %s b %s %s 0 %s 0 %s b 0 %s %s 0 %s 0"
            % tuple(f(v) for v in (r, w - r, w - r + c, w, r - c, w, r, w, r + c, w - r + c, h, w - r, h,
                                   r, h, r - c, h, r + c, r, r - c, r - c, r)))


def shape_wave(w, amp=3.2, period=34, thick=3.4):
    top, bot = [], []
    n = max(2, int(w / 6))
    for i in range(n + 1):
        x = w * i / n
        y = amp * math.sin(2 * math.pi * x / period)
        top.append((x, y))
        bot.append((x, y + thick))
    pts = top + bot[::-1]
    return "m %s %s l " % (f(pts[0][0]), f(pts[0][1])) + " ".join("%s %s" % (f(x), f(y)) for x, y in pts[1:])


# ════════════════════════════════════════════════════════════════════
#  “贴纸字”：墨色外描边层 + 白字彩边层，两层共享同一套动画
# ════════════════════════════════════════════════════════════════════
def sticker(layer, t1, t2, style, fs, place, anim, txt, border, fill=WHITE, front_extra="", back_extra="",
            an=2, ink=1.0):
    bi = fs * 0.064
    bo = bi + fs * 0.058 * ink
    common = "\\an%d\\fs%d\\fsp0%s%s" % (an, fs, place, anim)
    ev(layer, t1, t2, style, "{%s\\1c%s\\3c%s\\bord%s\\shad%s\\4c%s\\4a&H98&\\blur0.8%s}%s" % (
        common, col(INK), col(INK), f(bo), f(fs * 0.05), col(INK), back_extra, txt))
    ev(layer + 1, t1, t2, style, "{%s\\1c%s\\3c%s\\bord%s\\shad0\\blur0.5%s}%s" % (
        common, col(fill), col(border), f(bi), front_extra, txt))


def inkline(layer, t1, t2, fs, place, anim, txt, fill=WHITE, halo=INK):
    common = "\\an2\\fs%d\\fsp0%s%s" % (fs, place, anim)
    ev(layer, t1, t2, "ZH", "{%s\\1c%s\\3c%s\\bord%s\\shad0\\blur6\\1a&H50&\\3a&H70&}%s" % (
        common, col(halo), col(halo), f(fs * 0.17), txt))
    ev(layer + 1, t1, t2, "ZH", "{%s\\1c%s\\3c%s\\bord%s\\shad0\\blur0.6}%s" % (
        common, col(fill), col(INK), f(max(2.0, fs * 0.055)), txt))


def jelly(k, amp=1.0):
    a = amp
    return ("\\t(%d,%d,\\fscx%s\\fscy%s)\\t(%d,%d,\\fscx%s\\fscy%s)\\t(%d,%d,\\fscx%s\\fscy%s)\\t(%d,%d,\\fscx100\\fscy100)"
            % (k, k + 70, f(100 + 22 * a), f(100 - 20 * a), k + 70, k + 170, f(100 - 10 * a), f(100 + 26 * a),
               k + 170, k + 290, f(100 + 4 * a), f(100 - 4 * a), k + 290, k + 390))


# ── 粒子 ──
def p_note(rng, t, x, y, color, size=40):
    d = rng.randint(1300, 1900)
    dx = rng.uniform(-70, 70)
    sw = rng.choice((-1, 1)) * rng.uniform(10, 18)
    ev(4, t, t + d, "NOTE",
       "{\\an5\\fs%d\\move(%s,%s,%s,%s)\\1c%s\\3c%s\\bord3\\shad0\\fscx0\\fscy0\\frz0"
       "\\t(0,160,\\fscx120\\fscy120)\\t(160,260,\\fscx100\\fscy100)"
       "\\t(0,%d,\\frz%s)\\t(%d,%d,\\frz%s)\\t(%d,%d,\\frz%s\\alpha&HFF&)}%s" % (
           size, f(x), f(y), f(x + dx), f(y - rng.uniform(130, 220)), col(color), col(WHITE),
           d // 3, f(sw), d // 3, 2 * d // 3, f(-sw), 2 * d // 3, d, f(sw * 0.6), rng.choice("♪♫♪")))


def p_star(rng, t, x, y, color, spread=90, rise=(30, 140), size=(8, 15), d=(550, 900)):
    dd = rng.randint(*d)
    draw(4, t, t + dd,
         "\\an5\\move(%s,%s,%s,%s)\\1c%s\\blur0.6\\fscx0\\fscy0\\t(0,120,\\fscx130\\fscy130)"
         "\\t(120,%d,0.7,\\frz%s\\fscx0\\fscy0)" % (
             f(x), f(y), f(x + rng.uniform(-spread, spread)), f(y - rng.uniform(*rise)), col(color),
             dd, f(rng.choice((-1, 1)) * 200)), shape_star(rng.uniform(*size)))


def p_bubble(rng, t, x, y, color, r=None):
    d = rng.randint(1100, 1700)
    r = r or rng.uniform(6, 14)
    y2 = y - rng.uniform(90, 180)
    draw(3, t, t + d,
         "\\an5\\move(%s,%s,%s,%s)\\1c%s\\1a&HD0&\\3c%s\\bord2.4\\blur0.5\\fscx0\\fscy0"
         "\\t(0,220,\\fscx100\\fscy100)\\t(%d,%d,\\fscx190\\fscy190\\alpha&HFF&\\bord0)" % (
             f(x), f(y), f(x + rng.uniform(-40, 40)), f(y2), col(WHITE), col(color), d - 160, d),
         shape_circle(r))


def p_ring(t, x, y, color, r=40, d=420, sx=260, sy=260, bord=6):
    draw(3, t, t + d, "\\an5\\pos(%s,%s)\\1a&HFF&\\3c%s\\bord%s\\blur0.6\\fscx20\\fscy20"
                      "\\t(0,%d,0.5,\\fscx%s\\fscy%s\\bord0\\3a&HFF&)" % (
                          f(x), f(y), col(color), f(bord), d, f(sx), f(sy)), shape_circle(r))


def p_confetti(rng, t, n=46):
    """两侧礼炮：先射高（减速感用两段 move），再飘落翻滚"""
    for side in (0, 1):
        x0 = -20 if side == 0 else W() + 20
        for _ in range(n):
            c = rng.choice(RAINBOW + [WHITE])
            up = rng.randint(380, 560)
            fall = rng.randint(1500, 2400)
            px = (rng.uniform(0.12, 0.55) if side == 0 else rng.uniform(0.45, 0.88)) * W()
            py = rng.uniform(0.12, 0.55) * H()
            px2 = px + rng.uniform(-160, 160)
            st = t + rng.randint(0, 120)
            w_, h_ = rng.uniform(8, 15), rng.uniform(14, 24)
            shp = shape_rect(w_, h_) if rng.random() < 0.75 else shape_circle(w_ * 0.55)
            r1, r2, r3 = (rng.uniform(300, 900) * rng.choice((-1, 1)) for _ in range(3))
            spin = "\\frx%s\\fry%s\\frz%s" % (f(r1), f(r2), f(r3))
            draw(5, st, st + up, "\\an5\\move(%s,%s,%s,%s)\\1c%s\\t(0,%d,%s)" % (
                f(x0), f(H() * 0.95), f(px), f(py), col(c), up, spin), shp)
            draw(5, st + up, st + up + fall,
                 "\\an5\\move(%s,%s,%s,%s)\\1c%s%s\\t(0,%d,\\frx%s\\fry%s\\frz%s)\\t(%d,%d,\\alpha&HFF&)" % (
                     f(px), f(py), f(px2), f(py + rng.uniform(380, 620)), col(c), spin, fall,
                     f(r1 * 3), f(r2 * 3), f(r3 * 2), int(fall * 0.6), fall), shp)


# ════════════════════════════════════════════════════════════════════
#  歌词行
# ════════════════════════════════════════════════════════════════════
class Glyph:
    __slots__ = ("ch", "si", "x", "w", "idx")


class Line:
    def __init__(self, start, end, mode, orig, trans):
        self.S, self.E, self.mode, self.orig, self.trans = start, end, mode, orig, trans
        self.prev = self.next = None
        self.block_first = False

    def prepare(self, idx):
        self.idx = idx
        self.rng = random.Random(CFG["seed"] * 1000 + idx)
        self.theme = THEMES[idx % len(THEMES)]
        self.lang = "en" if latin_line(self.orig) else "ja"
        sy = parse_syllables(self.orig)
        span = max(240, (self.E - self.S) * 0.92)
        fixed = sum(cs * 10 for _, cs in sy if cs is not None)
        free_w = sum(syl_weight(s) for s, cs in sy if cs is None) or 1.0
        rest = max(0, span - fixed)
        t, self.syl = self.S, []
        for s, cs in sy:
            d = cs * 10 if cs is not None else rest * syl_weight(s) / free_w
            self.syl.append((t, t + d, s))
            t += d
        base = {"verse": 66, "pre": 64, "chorus": 80, "flip": 66}[self.mode]
        self.sp = {"verse": 2, "pre": 2, "chorus": 4, "flip": 3}[self.mode]
        self.fs = base
        fnt = font(self.lang)
        chars = [(c, si) for si, (_, _, s) in enumerate(self.syl) for c in s]
        for _ in range(3):
            total = sum(fnt.adv(c, self.fs) for c, _ in chars) + self.sp * max(0, len(chars) - 1)
            if total <= W() * 0.88:
                break
            self.fs = int(self.fs * W() * 0.88 / total)
        self.cx = W() / 2
        self.cy = H() * CFG["lyric_y"] - (6 if self.mode == "chorus" else 0)
        self.yb = self.cy + self.fs * 0.5          # \an2 基线
        x = self.cx - total / 2
        self.glyphs = []
        for n, (c, si) in enumerate(chars):
            g = Glyph()
            g.ch, g.si, g.w, g.idx = c, si, fnt.adv(c, self.fs), n
            g.x = x + g.w / 2
            x += g.w + self.sp
            self.glyphs.append(g)
        self.width = total
        self.style = "EN" if self.lang == "en" else "JA"
        self.ty = self.cy + self.fs * 0.5 + (50 if self.mode == "chorus" else 42)

    LEAD = {"verse": 440, "pre": 380, "chorus": 220, "flip": 360}

    def lead_in(self):
        self.in_t = self.S - self.LEAD[self.mode]

    def exit_len(self):
        n = len(self.glyphs)
        return {"verse": min(300, n * 26) + 200, "pre": min(320, n * 26) + 80,
                "chorus": 260, "flip": min(260, n * 22) + 160}[self.mode]

    def timing(self):
        out = self.E + 180
        if self.next:
            out = min(out, self.next.in_t + 120 - self.exit_len())
        self.out_t = max(out, self.S + 0.6 * (self.E - self.S))

    @property
    def visible(self):
        return [g for g in self.glyphs if g.ch.strip()]

    def k(self, g, t0):
        return self.syl[g.si][0] - t0

    def first_of_syl(self, g):
        return next(h for h in self.visible if h.si == g.si) is g


# ───────────────────────── 主歌：泡泡浮起 · 果冻弹跳 · 音符 ─────────────────────────
def fx_verse(L):
    vis = L.visible
    n = max(1, len(vis))
    stag, stag_o = min(42, 500 / n), min(26, 300 / n)
    yb = L.yb
    for i, g in enumerate(vis):
        t0 = L.in_t + i * stag
        end = L.out_t + i * stag_o
        k = L.k(g, t0)
        ent = 380
        kk = max(k, ent)
        txt = esc(g.ch)
        place = "\\move(%s,%s,%s,%s,0,%d)" % (f(g.x), f(yb + 46), f(g.x), f(yb), 260)
        anim = ("\\fscx0\\fscy0\\alpha&HFF&\\t(0,60,\\alpha&H00&)\\t(0,200,\\fscx116\\fscy116)"
                "\\t(200,300,\\fscx93\\fscy93)\\t(300,%d,\\fscx100\\fscy100)%s" % (ent, jelly(kk)))
        sticker(1, t0, end, L.style, L.fs, place, anim, txt, SOFT,
                front_extra="\\t(%d,%d,\\3c%s\\1c%s)" % (k, k + 80, col(L.theme), col(CREAM)))
        # 退场：轻飘飘地升起、缩小
        d = 380
        sung = L.syl[g.si][0] < end
        sticker(1, end, end + d, L.style, L.fs,
                "\\move(%s,%s,%s,%s)" % (f(g.x), f(yb), f(g.x + L.rng.uniform(-18, 18)), f(yb - 46)),
                "\\t(0,%d,1.2,\\fscx40\\fscy40\\frz%s\\alpha&HFF&)" % (d, f(L.rng.uniform(-25, 25))),
                txt, L.theme if sung else SOFT, fill=CREAM if sung else WHITE)
        if L.first_of_syl(g):
            st = L.syl[g.si][0]
            yc = yb - L.fs * 0.55
            if L.rng.random() < 0.55:
                p_note(L.rng, st, g.x + L.rng.uniform(-10, 10), yc - L.fs * 0.4, L.rng.choice((L.theme, LEMON)))
            else:
                p_bubble(L.rng, st, g.x, yc - L.fs * 0.3, L.theme)
            p_star(L.rng, st + 40, g.x, yc - L.fs * 0.2, LEMON, spread=40, rise=(20, 70), size=(6, 10))


# ───────────────────────── 导歌：彩色打字机 · 退格 ─────────────────────────
def fx_pre(L):
    gl = L.glyphs
    n = max(1, len(gl))
    stag, ds = min(55, 620 / n), min(26, 320 / n)
    yb = L.yb
    rev = [L.in_t + i * stag for i in range(n)]
    dele = [L.out_t + (n - 1 - i) * ds for i in range(n)]
    for i, g in enumerate(gl):
        if not g.ch.strip():
            continue
        t0, end = rev[i], dele[i]
        k = L.k(g, t0)
        kk = max(k, 200)
        txt = esc(g.ch)
        anim = "\\fscx140\\fscy140\\t(0,120,\\fscx92\\fscy92)\\t(120,200,\\fscx100\\fscy100)%s" % jelly(kk, 0.8)
        sticker(1, t0, end, L.style, L.fs, "\\pos(%s,%s)" % (f(g.x), f(yb)), anim, txt, L.theme,
                fill=L.theme, front_extra="\\t(0,160,\\1c%s\\3c%s)\\t(%d,%d,\\1c%s\\3c%s)" % (
                    col(WHITE), col(SOFT), k, k + 70, col(CREAM), col(L.theme)))
        # 删除：缩成小点
        sticker(1, end, end + 160, L.style, L.fs, "\\pos(%s,%s)" % (f(g.x), f(yb)),
                "\\t(0,160,\\fscx0\\fscy0\\alpha&HFF&)", txt, L.theme, fill=CREAM)
    # 音节下划线（波浪丝带）
    uy = yb + L.fs * 0.1
    for si, (s, e, _) in enumerate(L.syl):
        gs = [g for g in gl if g.si == si and g.ch.strip()]
        if not gs:
            continue
        xl = gs[0].x - gs[0].w / 2
        xr = gs[-1].x + gs[-1].w / 2
        end = max(s + 200, dele[gl.index(gs[0])])
        draw(1, s, end, "\\an7\\pos(%s,%s)\\1c%s\\clip(%s,0,%s,%d)\\t(0,%d,0.6,\\clip(%s,0,%s,%d))" % (
            f(xl), f(uy), col(L.theme), f(xl), f(xl + 1), H(), max(80, int((e - s) * 0.85)), f(xl), f(xr), H()),
             shape_wave(xr - xl, amp=2.4, period=22, thick=4))
    # 圆角光标
    cw, chh = max(6, L.fs * 0.1), L.fs * 0.9
    cy = yb - L.fs * 0.46

    def edge(i):
        return (gl[0].x - gl[0].w / 2 - 8) if i < 0 else (gl[i].x + gl[i].w / 2 + 8)

    def cursor(t1, t2, x, extra=""):
        draw(5, t1, t2, "\\an5\\pos(%s,%s)\\1c%s\\3c%s\\bord2.5%s" % (f(x), f(cy), col(L.theme), col(INK), extra),
             shape_rect(cw, chh))

    cursor(L.in_t - 240, rev[0], edge(-1), "\\alpha&HFF&\\t(0,120,\\alpha&H00&)")
    for i in range(n - 1):
        cursor(rev[i], rev[i + 1], edge(i))
    blink, t, span = "", 420, dele[-1] - rev[-1]
    while t < span - 60:
        blink += "\\t(%d,%d,\\alpha&HFF&)\\t(%d,%d,\\alpha&H00&)" % (t, t + 1, t + 210, t + 211)
        t += 420
    cursor(rev[-1], dele[-1], edge(n - 1), blink)
    for j in range(n - 1, 0, -1):
        cursor(dele[j], dele[j - 1], edge(j - 1))
    cursor(dele[0], dele[0] + 300, edge(-1), "\\t(0,300,\\alpha&HFF&)")


# ───────────────────────── 副歌：蹦跳入场 · 彩虹贴纸 · 礼炮 ─────────────────────────
def fx_chorus(L):
    vis = L.visible
    n = max(1, len(vis))
    stag = min(30, 360 / n)
    yb, cx = L.yb, L.cx
    for i, g in enumerate(vis):
        c = RAINBOW[(g.idx + L.idx) % len(RAINBOW)]
        t0 = L.in_t + i * stag
        end = L.out_t + L.rng.randint(0, 60) + i * 8
        k = L.k(g, t0)
        kk = max(k, 300)
        txt = esc(g.ch)
        rot = L.rng.uniform(-35, 35)
        place = "\\move(%s,%s,%s,%s,0,200)" % (f(g.x), f(yb + 110), f(g.x), f(yb))
        anim = ("\\frz%s\\fscx30\\fscy30\\alpha&HFF&\\t(0,50,\\alpha&H00&)\\t(0,200,\\frz0\\fscx112\\fscy112)"
                "\\t(200,300,\\fscx100\\fscy100)%s" % (f(rot), jelly(kk, 1.25)))
        sticker(1, t0, end, L.style, L.fs, place, anim, txt, c, fill=WHITE,
                front_extra="\\t(%d,%d,\\1c%s)" % (k, k + 70, col(CREAM)))
        # 已唱字的彩色光晕
        ev(0, t0 + max(0, k), end, L.style,
           "{\\an2\\fs%d\\pos(%s,%s)\\1c%s\\3c%s\\bord%s\\blur12\\alpha&H40&\\t(0,500,\\alpha&HA0&)%s}%s" % (
               L.fs, f(g.x), f(yb), col(c), col(c), f(L.fs * 0.22), jelly(0, 1.25), txt))
        # 退场：蹦起后下落
        d = 480
        sticker(1, end, end + d, L.style, L.fs,
                "\\move(%s,%s,%s,%s)" % (f(g.x), f(yb), f(g.x + L.rng.uniform(-60, 60)), f(yb + L.rng.uniform(120, 200))),
                "\\t(0,%d,1.4,\\frz%s\\fscx60\\fscy60\\alpha&HFF&)" % (d, f(L.rng.choice((-1, 1)) * L.rng.uniform(60, 160))),
                txt, c, fill=CREAM)
        if L.first_of_syl(g):
            st = L.syl[g.si][0]
            yc = yb - L.fs * 0.5
            for _ in range(2):
                p_star(L.rng, st, g.x, yc, L.rng.choice(RAINBOW), spread=80, rise=(40, 150), size=(9, 16))
            if L.rng.random() < 0.4:
                p_note(L.rng, st, g.x, yc - L.fs * 0.4, L.rng.choice((c, LEMON)), size=44)
    S = L.S
    ccy = yb - L.fs * 0.5
    p_ring(S, cx, ccy, L.rng.choice(RAINBOW), r=100, d=560, sx=L.width / 200 * 125, sy=120, bord=8)
    p_ring(S + 90, cx, ccy, WHITE, r=100, d=560, sx=L.width / 200 * 140, sy=150, bord=4)
    if L.block_first:
        p_confetti(L.rng, S - 60)
        for j in range(14):
            a = 2 * math.pi * j / 14
            draw(4, S, S + 520, "\\an5\\move(%s,%s,%s,%s)\\1c%s\\fscx0\\fscy0\\t(0,140,\\fscx120\\fscy120)"
                                "\\t(140,520,\\fscx0\\fscy0\\frz180)" % (
                     f(cx), f(ccy), f(cx + math.cos(a) * L.width * 0.62), f(ccy + math.sin(a) * 150),
                     col(RAINBOW[j % 6])), shape_star(16))


# ───────────────────────── 英文句：翻牌 · 果冻 ─────────────────────────
def fx_flip(L):
    vis = L.visible
    n = max(1, len(vis))
    stag = min(38, 420 / n)
    yb = L.yb
    for i, g in enumerate(vis):
        t0 = L.in_t + i * stag
        end = L.out_t + i * min(22, 260 / n)
        k = L.k(g, t0)
        kk = max(k, 280)
        txt = esc(g.ch)
        anim = "\\fry-90\\alpha&HFF&\\t(0,40,\\alpha&H00&)\\t(0,240,0.6,\\fry0)%s" % jelly(kk)
        sticker(1, t0, end, L.style, L.fs, "\\pos(%s,%s)\\org(%s,%s)" % (f(g.x), f(yb), f(g.x), f(yb)), anim, txt,
                SOFT, front_extra="\\t(%d,%d,\\3c%s\\1c%s)" % (k, k + 80, col(L.theme), col(CREAM)))
        sung = L.syl[g.si][0] < end
        sticker(1, end, end + 260, L.style, L.fs, "\\pos(%s,%s)" % (f(g.x), f(yb)),
                "\\t(0,260,0.7,\\frx90\\alpha&HFF&)", txt, L.theme if sung else SOFT, fill=CREAM if sung else WHITE)
        if L.first_of_syl(g):
            p_star(L.rng, L.syl[g.si][0], g.x, yb - L.fs * 0.6, L.rng.choice((LEMON, L.theme)), spread=50,
                   rise=(30, 100), size=(7, 12))


# ───────────────────────── 中文译文（霞鹜文楷）：逐字晕开 · 波浪丝带 ─────────────────────────
def fx_trans(L):
    text = L.trans.strip()
    if not text:
        return
    z = font("zh")
    fs = 50 if L.mode == "chorus" else 46
    sp = 3
    tw = sum(z.adv(c, fs) for c in text) + sp * (len(text) - 1)
    if tw > W() * 0.9:
        fs = int(fs * W() * 0.9 / tw)
        tw = sum(z.adv(c, fs) for c in text) + sp * (len(text) - 1)
    ty = L.ty + fs * 0.5           # \an2 基线
    x = L.cx - tw / 2
    n = len(text)
    chorus = L.mode == "chorus"
    t_in = (L.S - 60) if chorus else (L.in_t + 200)
    t_out = L.out_t + (100 if L.mode == "pre" else 0)
    stag = min(45 if not chorus else 28, 600 / max(1, n))
    for i, ch in enumerate(text):
        w = z.adv(ch, fs)
        gx = x + w / 2
        x += w + sp
        if not ch.strip():
            continue
        t0 = t_in + i * stag
        end = t_out + i * min(18, 240 / n)
        if chorus:
            anim = ("\\fscx0\\fscy0\\t(0,170,\\fscx118\\fscy118)\\t(170,260,\\fscx100\\fscy100)"
                    "\\t(%d,%d,\\fscx20\\fscy20\\alpha&HFF&)" % (end - t0, end - t0 + 300))
            inkline(2, t0, end + 300, fs, "\\pos(%s,%s)" % (f(gx), f(ty)), anim, esc(ch), fill=CREAM)
        else:
            anim = ("\\blur5\\alpha&HFF&\\t(0,380,0.6,\\blur0.5\\alpha&H00&)"
                    "\\t(%d,%d,\\alpha&HFF&\\blur4)" % (end - t0, end - t0 + 320))
            inkline(2, t0, end + 320, fs, "\\move(%s,%s,%s,%s,0,380)" % (f(gx), f(ty + 10), f(gx), f(ty)),
                    anim, esc(ch))
    # 波浪丝带
    wy = ty + fs * 0.16
    xl = L.cx - tw / 2 - 10
    xr = L.cx + tw / 2 + 10
    t1 = t_in + 120
    e = t_out - t1
    draw(1, t1, t_out + 380,
         "\\an7\\pos(%s,%s)\\1c%s\\alpha&H30&\\clip(%s,0,%s,%d)\\t(0,%d,0.5,\\clip(%s,0,%s,%d))"
         "\\t(%d,%d,\\clip(%s,0,%s,%d))" % (
             f(xl), f(wy), col(L.theme if not chorus else LEMON), f(xl), f(xl + 1), H(),
             min(900, int(stag * n + 300)), f(xl), f(xr), H(), e, e + 380, f(xr), f(xr + 1), H()),
         shape_wave(xr - xl))
    if not chorus:
        for sgn in (-1, 1):
            px = L.cx + sgn * (tw / 2 + 34)
            draw(3, t1 + 300, t_out + 300,
                 "\\an5\\pos(%s,%s)\\1c%s\\3c%s\\bord2\\fscx0\\fscy0\\t(0,260,\\fscx120\\fscy120\\frz%d)"
                 "\\t(260,360,\\fscx100\\fscy100)\\t(%d,%d,\\fscx0\\fscy0\\frz0)" % (
                     f(px), f(ty - fs * 0.42), col(LEMON), col(INK), 90 * sgn, e - 300, e), shape_star(11))


# ───────────────────────── 标题卡 ─────────────────────────
def fx_title():
    if not CFG["title_time"] or not CFG["title"]:
        return
    T1, T2 = CFG["title_time"]
    rng = random.Random(CFG["seed"])
    en = font("en")
    fs = 118
    title = CFG["title"]
    sp = 4
    widths = [en.adv(c, fs) for c in title]
    tw = sum(widths) + sp * (len(title) - 1)
    if tw > W() * 0.84:
        fs = int(fs * W() * 0.84 / tw)
        widths = [en.adv(c, fs) for c in title]
        tw = sum(widths) + sp * (len(title) - 1)
    cx = W() / 2
    yb = H() * CFG["title_y"]
    # 胶囊标签
    if CFG["title_ja"]:
        jfs = 34
        jw = sum(font("ja").adv(c, jfs) for c in CFG["title_ja"]) + 56
        jy = yb - fs * 1.12
        draw(1, T1, T2 + 300,
             "\\an5\\pos(%s,%s)\\1c%s\\3c%s\\bord4\\shad4\\4c%s\\4a&HA0&\\fscx0\\fscy0"
             "\\t(0,220,\\fscx108\\fscy108)\\t(220,320,\\fscx100\\fscy100)\\t(%d,%d,\\fscx0\\fscy0)" % (
                 f(cx), f(jy), col(PINK), col(INK), col(INK), T2 - T1 - 200, T2 - T1 + 100),
             shape_capsule(jw, jfs * 1.7))
        ev(2, T1 + 140, T2 + 300, "JA",
           "{\\an5\\fs%d\\pos(%s,%s)\\1c%s\\bord0\\shad0\\alpha&HFF&\\t(0,200,\\alpha&H00&)"
           "\\t(%d,%d,\\alpha&HFF&)}%s" % (jfs, f(cx), f(jy), col(WHITE), T2 - T1 - 340, T2 - T1 - 160,
                                         esc(CFG["title_ja"])))
    # 字母从天而降，落地压扁回弹
    x = cx - tw / 2
    land0 = T1 + 380
    last = land0
    for i, c in enumerate(title):
        gx = x + widths[i] / 2
        x += widths[i] + sp
        if not c.strip():
            continue
        colr = RAINBOW[i % 6]
        t0 = land0 + i * 75 - 280
        last = t0 + 280
        out = T2 + i * 30 - t0
        anim = ("\\alpha&HFF&\\t(0,40,\\alpha&H00&)\\t(280,350,\\fscx130\\fscy70)\\t(350,460,\\fscx90\\fscy118)"
                "\\t(460,560,\\fscx100\\fscy100)"
                "\\t(%d,%d,\\fscx120\\fscy80)\\t(%d,%d,0.6,\\fscx40\\fscy40\\alpha&HFF&)" % (
                    out, out + 90, out + 90, out + 480))
        place = "\\move(%s,%s,%s,%s,0,280)" % (f(gx), f(yb - 420), f(gx), f(yb))
        sticker(1, t0, T2 + 600 + i * 30, "EN", fs, place, anim, esc(c), colr, ink=1.1)
        for _ in range(2):
            p_star(rng, t0 + 280, gx, yb - 8, rng.choice(RAINBOW), spread=90, rise=(-10, 90), size=(9, 16))
        if i % 3 == 0:
            p_note(rng, t0 + 300, gx, yb - fs * 1.0, colr, size=46)
    # 波浪下划线 + 冲击环
    wl = cx - tw / 2
    draw(1, last, T2 + 300,
         "\\an7\\pos(%s,%s)\\1c%s\\clip(%s,0,%s,%d)\\t(0,500,0.5,\\clip(%s,0,%s,%d))\\t(%d,%d,\\alpha&HFF&)" % (
             f(wl), f(yb + 16), col(LEMON), f(wl), f(wl + 1), H(), f(wl), f(wl + tw), H(),
             T2 - last, T2 - last + 300), shape_wave(tw, amp=5, period=44, thick=7))
    p_ring(last, cx, yb - fs * 0.45, PINK, r=100, d=650, sx=tw / 200 * 150, sy=180, bord=10)
    p_ring(last + 100, cx, yb - fs * 0.45, SKY, r=100, d=650, sx=tw / 200 * 170, sy=220, bord=6)
    for j in range(10):
        p_bubble(rng, last + j * 60, cx + rng.uniform(-tw / 2, tw / 2), yb - fs * 0.3, rng.choice(RAINBOW),
                 r=rng.uniform(8, 18))
    # 中文译名
    if CFG["title_zh"]:
        z = CFG["title_zh"]
        zfs = 58
        zsp = 18
        zf = font("zh")
        zw = sum(zf.adv(c, zfs) for c in z) + zsp * (len(z) - 1)
        zy = yb + zfs * 1.38
        xx = cx - zw / 2
        for i, ch in enumerate(z):
            w = zf.adv(ch, zfs)
            gx = xx + w / 2
            xx += w + zsp
            t0 = last + 200 + i * 110
            out = T2 - t0
            sticker(1, t0, T2 + 400, "ZH", zfs, "\\pos(%s,%s)" % (f(gx), f(zy)),
                    "\\blur6\\alpha&HFF&\\fscx150\\fscy150\\t(0,420,0.5,\\blur0.5\\alpha&H00&\\fscx100\\fscy100)"
                    "\\t(%d,%d,\\alpha&HFF&\\blur5)" % (out, out + 400), esc(ch), RAINBOW[(i * 2) % 6], ink=0.9)
    if CFG["credit"]:
        ev(2, T1 + 600, T2 + 400, "ZH",
           "{\\an3\\fs26\\pos(%d,%d)\\1c%s\\3c%s\\bord2\\shad0\\alpha&HFF&\\t(0,600,\\alpha&H30&)"
           "\\t(%d,%d,\\alpha&HFF&)}%s" % (W() - 40, H() - 28, col(WHITE), col(INK), T2 - T1 - 600, T2 - T1 - 200,
                                         esc(CFG["credit"])))


# ════════════════════════════════════════════════════════════════════
#  解析 / 输出
# ════════════════════════════════════════════════════════════════════
MODES = ("verse", "pre", "chorus", "flip")


def parse_time(s):
    s = s.strip()
    if not s:
        return None
    parts = s.split(":")
    sec = float(parts[-1])
    mins = int(parts[-2]) if len(parts) >= 2 else 0
    hrs = int(parts[-3]) if len(parts) >= 3 else 0
    return int(round((hrs * 3600 + mins * 60 + sec) * 1000))


def load(path):
    rows = []
    with open(path, encoding="utf-8-sig") as fp:
        for raw in fp:
            line = raw.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if line.startswith("@"):
                key, _, val = line[1:].partition(" ")
                val = val.strip()
                if key.startswith("font_"):
                    name, _, b = val.partition("|")
                    CFG[key] = (name.strip(), b.strip().lower() in ("1", "-1", "bold", "true", ""))
                elif key == "res":
                    w, h = val.lower().split("x")
                    CFG["res"] = (int(w), int(h))
                elif key == "title_time":
                    a, b = val.split("-")
                    CFG["title_time"] = (parse_time(a), parse_time(b))
                elif key in ("offset", "seed"):
                    CFG[key] = int(float(val))
                elif key in ("lyric_y", "title_y"):
                    CFG[key] = float(val)
                elif key in CFG:
                    CFG[key] = val
                else:
                    print("[warn] unknown header @%s" % key, file=sys.stderr)
                continue
            cols = [c.strip() for c in line.split("|")]
            while len(cols) < 5:
                cols.append("")
            s, e, mode, orig = parse_time(cols[0]), parse_time(cols[1]), cols[2].lower(), cols[3]
            if s is None or not orig:
                continue
            rows.append([s, e, mode, orig, "|".join(cols[4:]).strip()])
    rows.sort(key=lambda r: r[0])
    off = CFG["offset"]
    if CFG["title_time"]:
        a, b = CFG["title_time"]
        CFG["title_time"] = (a + off, b + off)
    lines = []
    for i, (s, e, mode, orig, trans) in enumerate(rows):
        if e is None:
            e = rows[i + 1][0] - 120 if i + 1 < len(rows) else s + 4000
        if mode == "glitch":
            mode = "flip"
        if mode not in MODES:
            mode = "flip" if latin_line(orig) else "verse"
        lines.append(Line(s + off, e + off, mode, orig, trans))
    return lines


def build(path, out):
    del EVENTS[:]
    FONTS.clear()
    lines = load(path)
    for i, L in enumerate(lines):
        L.prev = lines[i - 1] if i else None
        L.next = lines[i + 1] if i + 1 < len(lines) else None
        L.prepare(i)
        L.lead_in()
    for L in lines:
        L.timing()
        L.block_first = L.mode == "chorus" and (L.prev is None or L.prev.mode != "chorus")
    fx_title()
    for L in lines:
        {"verse": fx_verse, "pre": fx_pre, "chorus": fx_chorus, "flip": fx_flip}[L.mode](L)
        fx_trans(L)

    def style(name, fnt, size, bold):
        return ("Style: %s,%s,%d,&H00FFFFFF,&H00FFFFFF,&H00%s,&H00000000,%d,0,0,0,100,100,0,0,1,3,0,5,40,40,40,1"
                % (name, fnt, size, col(INK)[2:-1], -1 if bold else 0))
    head = [
        "[Script Info]",
        "; Don't say \"lazy\" — 轻音风双语特效字幕 · generated by dsl_fx.py",
        "Title: Don't say lazy FX",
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
        style("JA", CFG["font_ja"][0], 62, CFG["font_ja"][1]),
        style("EN", CFG["font_en"][0], 62, CFG["font_en"][1]),
        style("ZH", CFG["font_zh"][0], 42, CFG["font_zh"][1]),
        style("NOTE", CFG["font_note"][0], 40, CFG["font_note"][1]),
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
    last = max((e[2] for e in EVENTS), default=0)
    print("[ok] %s  ·  %d lines  ·  %d events  ·  %.1fs" % (out, len(lines), len(EVENTS), last / 1000.0),
          file=sys.stderr)
    return last


# ════════════════════════════════════════════════════════════════════
#  LRC → 歌词表
# ════════════════════════════════════════════════════════════════════
TAG = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


def read_lrc(path):
    out = []
    with open(path, encoding="utf-8-sig") as fp:
        for raw in fp:
            tags = TAG.findall(raw)
            text = TAG.sub("", raw).strip()
            for m, s in tags:
                out.append((int(round((int(m) * 60 + float(s)) * 1000)), text))
    out.sort(key=lambda r: r[0])
    return out


def lrc2txt(path, trans_path=None):
    merged = []
    for t, text in read_lrc(path):
        if merged and merged[-1][0] == t and merged[-1][2] == "":
            merged[-1][2] = text
        else:
            merged.append([t, text, ""])
    if trans_path:
        tr = read_lrc(trans_path)
        for r in merged:
            best = min(tr, key=lambda x: abs(x[0] - r[0]), default=None)
            if best and abs(best[0] - r[0]) <= 150:
                r[2] = best[1]
    merged = [r for r in merged if r[1]]
    norm = lambda s: re.sub(r"[\s\W_]+", "", s.lower())
    cnt = {}
    for r in merged:
        cnt[norm(r[1])] = cnt.get(norm(r[1]), 0) + 1
    modes = ["chorus" if cnt[norm(r[1])] >= 2 else ("flip" if latin_line(r[1]) else "verse") for r in merged]
    for i in range(len(modes)):
        if modes[i] == "chorus" and (i == 0 or modes[i - 1] != "chorus"):
            for j in (i - 1, i - 2):
                if j >= 0 and modes[j] == "verse":
                    modes[j] = "pre"
    print("# 由 %s 自动生成：start | end | mode | 原文 | 译文" % os.path.basename(path))
    print("# mode：verse / pre / chorus / flip；原文可用 / 手动切音节，音节后加 <厘秒> 指定时长")
    for (t, text, tr), m in zip(merged, modes):
        mm, ss = divmod(t / 1000.0, 60)
        print("%02d:%05.2f |  | %-6s | %s | %s" % (mm, ss, m, text, tr))


# ════════════════════════════════════════════════════════════════════
#  预览 / 压制
# ════════════════════════════════════════════════════════════════════
def make_bg(path):
    from PIL import Image, ImageDraw
    w, h = W(), H()
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(150 + 80 * t), int(200 + 30 * t), 250))
    img.save(path)


def ff_path(p):
    return os.path.abspath(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def render(lyrics, out, video=None, start=0.0, dur=0.0, fps=30, crf=18, preset="medium"):
    if not shutil.which("ffmpeg"):
        sys.exit("需要 ffmpeg（含 libass）")
    ass = os.path.splitext(out)[0] + ".ass"
    last = build(lyrics, ass)
    vf = "ass='%s'" % ff_path(ass)
    if start:
        vf = "setpts=PTS+%s/TB,%s,setpts=PTS-STARTPTS" % (start, vf)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stats"]
    if video:
        if start:
            cmd += ["-ss", str(start)]
        cmd += ["-i", video]
        if dur:
            cmd += ["-t", str(dur)]
        cmd += ["-vf", vf, "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out]
    else:
        bg = os.path.splitext(out)[0] + "_bg.png"
        make_bg(bg)
        length = dur or (last / 1000.0 - start + 0.5)
        cmd += ["-loop", "1", "-framerate", str(fps), "-i", bg, "-vf", vf, "-t", "%.2f" % length,
                "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", out]
    subprocess.run(cmd, check=True)
    print("[ok] → %s" % out, file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description="Don't say \"lazy\" 轻音风双语特效字幕生成器")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("lyrics")
    b.add_argument("-o", "--out", default="dont_say_lazy_fx.ass")
    for name in ("preview", "burn"):
        p = sub.add_parser(name)
        p.add_argument("lyrics")
        p.add_argument("-i", "--video", default=None, required=(name == "burn"))
        p.add_argument("-o", "--out", default="preview.mp4" if name == "preview" else "dont_say_lazy_hardsub.mp4")
        p.add_argument("--start", type=float, default=0.0)
        p.add_argument("--dur", type=float, default=0.0)
        p.add_argument("--crf", type=int, default=18 if name == "preview" else 16)
    l = sub.add_parser("lrc2txt")
    l.add_argument("lrc")
    l.add_argument("--trans", default=None)
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.lyrics, a.out)
    elif a.cmd in ("preview", "burn"):
        render(a.lyrics, a.out, a.video, a.start, a.dur, crf=a.crf, preset="medium" if a.cmd == "preview" else "slow")
    else:
        lrc2txt(a.lrc, a.trans)


if __name__ == "__main__":
    main()
