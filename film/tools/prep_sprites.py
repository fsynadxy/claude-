#!/usr/bin/env python3
"""Turn NanoBanana outputs into aligned, alpha-matted sprites.

* every variant is registered (ECC affine) onto its group's base image
* small edits (blink / smile) are composited back onto the base only inside the
  changed face region, so nothing else in the sprite jitters between frames
* white background is removed with a border flood-fill + soft edge matting
* all sprites of a group are cropped to the same box -> they overlay exactly
"""
import json, sys
import numpy as np, cv2
from PIL import Image

ROOT = sys.path[0] + "/.."
NB = ROOT + "/assets/nb/"
OUT = ROOT + "/assets/sprites/"
DEBUG = "--debug" in sys.argv


def load(p):
    return np.asarray(Image.open(p).convert("RGB"))


def register(base, img):
    H, W = base.shape[:2]
    img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
    s = 0.25
    g = lambda a: cv2.cvtColor(cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    warp = np.eye(2, 3, dtype=np.float32)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6)
    try:
        cc, warp = cv2.findTransformECC(g(base), g(img), warp, cv2.MOTION_AFFINE, crit, None, 5)
    except cv2.error as e:
        print("  ECC failed, using plain resize", e)
        return img
    warp[:, 2] /= s
    print(f"  ecc={cc:.4f} warp={warp.ravel().round(4).tolist()}")
    return cv2.warpAffine(img, warp, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))


def local_composite(base, var, box, thr=22, grow=19, feather=7):
    x0, y0, x1, y1 = box
    diff = np.abs(base.astype(np.float32) - var.astype(np.float32)).max(2)
    diff = cv2.GaussianBlur(diff, (0, 0), 2.5)
    m = np.zeros(diff.shape, np.uint8)
    m[y0:y1, x0:x1] = (diff[y0:y1, x0:x1] > thr)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (grow, grow))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)
    m = cv2.dilate(m, k)
    # keep the mask strictly inside the box, with a soft falloff
    box_m = np.zeros_like(m); box_m[y0:y1, x0:x1] = 1
    m = (m & box_m).astype(np.float32)
    m = cv2.GaussianBlur(m, (0, 0), feather)
    out = base.astype(np.float32) * (1 - m[..., None]) + var.astype(np.float32) * m[..., None]
    return out.round().clip(0, 255).astype(np.uint8), m


def matte(img, hole_min=1500, t_bg=16):
    d = (255 - img.min(2)).astype(np.float32)
    cand = (d < t_bg).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(cand, connectivity=4)
    H, W = d.shape
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(border))
    # enclosed holes (gaps between arms, chair spindles ...): big & almost pure white
    for i in range(1, n):
        if i in border or stats[i, cv2.CC_STAT_AREA] < hole_min:
            continue
        reg = lab == i
        if np.median(d[reg]) < 4:  # pure white only (keeps the porcelain teacup)
            bg |= reg
    fg = ~bg
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    band = (cv2.dilate(bg.astype(np.uint8), k3) & cv2.dilate(fg.astype(np.uint8), k3)).astype(bool)
    dref = cv2.dilate(np.where(fg, d, 0), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    dref = np.maximum(dref, 24)
    a = np.where(fg, 1.0, 0.0).astype(np.float32)
    soft = np.clip((d - 3) / (dref - 3), 0, 1)
    a[band] = soft[band]
    a = np.where(fg & ~band, 1.0, a)
    # decontaminate the white fringe
    af = np.maximum(a, 1e-3)[..., None]
    col = (img.astype(np.float32) - (1 - af) * 255) / af
    col = np.where(a[..., None] > 0, col, img).clip(0, 255)
    return col.astype(np.uint8), (a * 255).round().astype(np.uint8)


def bbox(alpha, margin=6):
    ys, xs = np.nonzero(alpha > 8)
    return [max(0, xs.min() - margin), max(0, ys.min() - margin), xs.max() + margin + 1, ys.max() + margin + 1]


GROUPS = {
    # name: (base, {sprite: (source, mode, box)})  mode: base | local | full
    "stand": ("../src/character.jpg", {
        "stand": (None, "base", None),
        "stand_blink": ("stand_eyes_closed.jpg", "local", (690, 215, 990, 322)),
        "stand_half": ("stand_eyes_half.jpg", "local", (690, 215, 990, 322)),
        "stand_content": ("stand_eyes_closed.jpg", "local", (680, 200, 1000, 420)),
        "stand_smile": ("stand_smile_open.jpg", "local", (680, 190, 1000, 420)),
    }),
    "sit": ("sit_tea.jpg", {
        "sit_tea": (None, "base", None),
        "sit_tea_blink": ("sit_tea_blink.jpg", "local", (730, 270, 985, 400)),
        "sit_tea_smile": ("sit_tea_smile.jpg", "local", (720, 250, 990, 480)),
        "sit_look": ("sit_look_smile.jpg", "full", None),
        "sit_read": ("sit_read.jpg", "full", None),
        "sit_sleep": ("sit_sleep.jpg", "full", None),
        "sit_wake": ("sit_wake.jpg", "full", None),
        "sit_wake_blink": ("sit_wake_blink.jpg", "local:sit_wake", (690, 200, 1010, 420)),
        "chair": ("chair_empty.jpg", "full", None),
    }),
    "water": ("watering.jpg", {
        "water": (None, "base", None),
        "water_smile": ("watering_blink.jpg", "local", (670, 230, 940, 440)),
    }),
    "back": ("back_view.jpg", {
        "back": (None, "base", None),
    }),
    "back_turn": ("back_turn.jpg", {
        "back_turn": (None, "base", None),
    }),
}
FACE_BOX = {  # filled for groups whose local box is None (head region of base)
    "sit": None, "water": None,
}


def main():
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    meta = {}
    try:
        meta = json.load(open(OUT + "sprites.json"))
    except Exception:
        pass
    for gname, (base_name, sprites) in GROUPS.items():
        if only and gname not in only:
            continue
        print("group", gname)
        base = load(NB + base_name)
        imgs, alphas, raw = {}, {}, {}
        for sname, (src, mode, box) in sprites.items():
            print(" sprite", sname, mode)
            if mode == "base":
                img = base
            else:
                var = register(base, load(NB + src))
                if mode.startswith("local"):
                    ref = raw[mode.split(":")[1]] if ":" in mode else base
                    if ":" in mode:
                        var = register(ref, var)
                    img, m = local_composite(ref, var, box)
                    if DEBUG:
                        Image.fromarray((m * 255).astype(np.uint8)).save(f"/tmp/mask_{sname}.png")
                else:
                    img = var
            raw[sname] = img
            col, a = matte(img)
            imgs[sname], alphas[sname] = col, a
        # common crop for the group
        boxes = [bbox(a) for a in alphas.values()]
        x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
        x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
        for sname in sprites:
            rgba = np.dstack([imgs[sname], alphas[sname]])[y0:y1, x0:x1]
            Image.fromarray(rgba, "RGBA").save(OUT + sname + ".png", optimize=False, compress_level=6)
            meta[sname] = {"group": gname, "w": int(x1 - x0), "h": int(y1 - y0), "crop": [int(x0), int(y0)]}
        print(" crop", x0, y0, x1, y1)
    json.dump(meta, open(OUT + "sprites.json", "w"), indent=1)


FACE_BOX_AUTO = {}
if __name__ == "__main__":
    main()
