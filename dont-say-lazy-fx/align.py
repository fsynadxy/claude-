#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把纯文本歌词（每行一句）对齐到 Whisper 识别结果（含逐词时间戳），输出带逐字时间的歌词表。

  python3 align.py lyrics_raw.txt asr.json > lyrics_timed.txt

原理：歌词与识别文本都转成平假名后做序列匹配（difflib），匹配上的字取识别时间，
其余字在锚点之间按字数插值；英文单词按读音长度估算。
"""
import difflib
import json
import os
import re
import sys
import unicodedata

import pykakasi

KKS = pykakasi.kakasi()
RUBY = re.compile(r"（[^）]*）")


def hira(text):
    out = []
    for tok in KKS.convert(text):
        out.append(tok["hira"])
    return "".join(out)


def norm_char(c):
    c = unicodedata.normalize("NFKC", c).lower()
    if "ァ" <= c <= "ヶ":
        c = chr(ord(c) - 0x60)
    return c if (c.isalnum() or "ぁ" <= c <= "ゖ" or c == "ー") else ""


def units_of_line(line):
    """→ [(display_text, reading)]：日文按字、英文按词；括号注音附在前一个单位上不参与对齐"""
    plain = RUBY.sub("", line)
    units = []
    for tok in KKS.convert(plain):
        orig, rd = tok["orig"], tok["hira"]
        if re.fullmatch(r"[A-Za-z' \"!?,.]+", orig):
            for w in re.findall(r"\S+\s*|\s+", orig):
                letters = re.sub(r"[^a-z]", "", w.lower())
                units.append((w, letters))
            continue
        chars = [c for c in orig]
        if len(chars) == 1 or rd == orig:
            for c in chars:
                units.append((c, "".join(norm_char(x) for x in hira(c))))
        else:
            # 汉字词：把读音按字数均分给各字
            r = "".join(norm_char(x) for x in rd)
            n = len(chars)
            for i, c in enumerate(chars):
                units.append((c, r[len(r) * i // n: len(r) * (i + 1) // n]))
    return units


CH = 0.16   # 外推时每个读音字的时长（秒）


def align_one(lines, L_units, asr):
    stream = []
    for seg in asr:
        for w in seg["words"]:
            rd = "".join(norm_char(x) for x in hira(w["w"]))
            if not rd:
                continue
            n = len(rd)
            for i, ch in enumerate(rd):
                stream.append((ch, w["s"] + (w["e"] - w["s"]) * i / n, w["s"] + (w["e"] - w["s"]) * (i + 1) / n))
    a_str = "".join(c for c, _, _ in stream)
    lchars = [(li, ui, ch) for li, us in enumerate(L_units) for ui, (_, rd) in enumerate(us) for ch in rd]
    l_str = "".join(c for _, _, c in lchars)
    sm = difflib.SequenceMatcher(None, l_str, a_str, autojunk=False)
    anchor = {}
    for blk in sm.get_matching_blocks():
        if blk.size < 2:
            continue
        for k in range(blk.size):
            anchor[blk.a + k] = stream[blk.b + k][1:]
    result = {}
    for li in range(len(lines)):
        idx = [i for i, c in enumerate(lchars) if c[0] == li]
        if not idx:
            continue
        an = [(i, anchor[i]) for i in idx if i in anchor]
        # 去掉离群锚点
        if an:
            ts_ = sorted(t[0] for _, t in an)
            med = ts_[len(ts_) // 2]
            lim = max(3.5, len(idx) * 0.35)
            an = [(i, t) for i, t in an if abs(t[0] - med) <= lim]
            mono, last = [], -1e9
            for i, t in an:
                if t[0] >= last:
                    mono.append((i, t))
                    last = t[0]
            an = mono
        if not an:
            result[li] = (0, None)
            continue
        st = {}
        en = {}
        for i, t in an:
            st[i], en[i] = t
        ai = [i for i, _ in an]
        for i in idx:
            if i in st:
                continue
            prev = [a for a in ai if a < i]
            nxt = [a for a in ai if a > i]
            if prev and nxt:
                a, b = prev[-1], nxt[0]
                st[i] = st[a] + (st[b] - st[a]) * (i - a) / (b - a)
            elif nxt:
                st[i] = st[nxt[0]] - CH * (nxt[0] - i)
            else:
                st[i] = en[prev[-1]] + CH * (i - prev[-1] - 1)
            en[i] = st[i] + CH
        units = {}
        for i in idx:
            _, ui, _ = lchars[i]
            if ui in units:
                units[ui][1] = max(units[ui][1], en[i])
            else:
                units[ui] = [st[i], en[i]]
        result[li] = (len(an), units)
    return result


def main():
    lyr_path, asr_paths = sys.argv[1], sys.argv[2:]
    lines = [l.rstrip("\n") for l in open(lyr_path, encoding="utf-8") if l.strip()]
    L_units = [units_of_line(l) for l in lines]
    best = {}
    for p in asr_paths:
        r = align_one(lines, L_units, json.load(open(p, encoding="utf-8")))
        for li, (cnt, units) in r.items():
            if units and (li not in best or cnt > best[li][0]):
                best[li] = (cnt, units, os.path.basename(p))
    rows = []
    for li in range(len(lines)):
        if li in best:
            units = best[li][1]
            ls = min(v[0] for v in units.values())
            le = max(v[1] for v in units.values())
            rows.append([li, ls, le, units, best[li][0]])
        else:
            rows.append([li, None, None, None, 0])
    # 没对上的句子：在前后句之间均分
    for j, r in enumerate(rows):
        if r[1] is None:
            pe = rows[j - 1][2] if j else 0.0
            ns = next((x[1] for x in rows[j + 1:] if x[1] is not None), pe + 4.0)
            n = len(L_units[r[0]])
            r[1], r[2] = pe + 0.3, max(pe + 1.0, ns - 0.3)
            r[3] = {ui: [r[1] + (r[2] - r[1]) * ui / n, r[1] + (r[2] - r[1]) * (ui + 1) / n] for ui in range(n)}
            print("# [未对上] %s" % lines[r[0]], file=sys.stderr)
    for j in range(1, len(rows)):
        if rows[j][1] < rows[j - 1][1] + 0.4:
            rows[j][1] = rows[j - 1][1] + 0.4
    for j in range(len(rows) - 1):
        rows[j][2] = min(max(rows[j][2], rows[j][1] + 0.6), rows[j + 1][1] - 0.05)
    print("# 自动对齐生成：start | end | layout | 逐字时间歌词（/ 分音节，<厘秒> 为时长；括号为注音）")
    for li, ls, le, units, cnt in rows:
        us = L_units[li]
        st = []
        for ui in range(len(us)):
            v = units.get(ui)
            st.append(v[0] if v else (st[-1] if st else ls))
        st = [max(ls, min(x, le)) for x in st]
        for ui in range(1, len(st)):
            st[ui] = max(st[ui], st[ui - 1])
        parts = []
        for ui, (disp, _) in enumerate(us):
            nxt = st[ui + 1] if ui + 1 < len(us) else le
            parts.append("%s<%d>" % (disp, max(0, int(round((nxt - st[ui]) * 100)))))
        text = "/".join(parts)
        line = lines[li]
        for m in RUBY.finditer(line):
            last = line[:m.start()][-1]
            text = re.sub(r"(%s<\d+>)" % re.escape(last), lambda mm: mm.group(1) + m.group(0), text, count=1)
        print("%02d:%05.2f | %02d:%05.2f | auto | %s" % (ls // 60, ls % 60, le // 60, le % 60, text))


if __name__ == "__main__":
    main()
