"""Turn the hand-drawn walk frames into HD-2D style pixel sprites.

Input : source_art/walk/walk_{right,left}_NN.jpg  (341x512, white background)
        source_art/front.png                         (1024x1536, white background)
Output: game/assets/sprites/girl/{right,left}_0..7.png   pixel sprites
        game/assets/sprites/girl/sheet_preview.png
        game/assets/ui/portrait.png, title_art.png, flower_icon.png
        game/assets/sprites/flower.png               collectible (from the hair flower)

Usage: python3 tools/process_sprites.py [scale]   (default scale 4 -> 61x112 px frames)
"""
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "source_art"
OUT_SPR = ROOT / "game/assets/sprites"
OUT_UI = ROOT / "game/assets/ui"

SCALE = int(sys.argv[1]) if len(sys.argv) > 1 else 4
PALETTE_COLORS = 48
OUTLINE = np.array([58, 34, 30], float)  # warm dark brown from the line art


# ---------------------------------------------------------------- background
def _components(mask):
    """4-connected components of a boolean mask -> list of (ys, xs) arrays."""
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    comps = []
    for sy, sx in zip(*np.nonzero(mask)):
        if seen[sy, sx]:
            continue
        q = deque([(sy, sx)])
        seen[sy, sx] = True
        pts = []
        while q:
            y, x = q.popleft()
            pts.append((y, x))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        p = np.array(pts)
        comps.append((p[:, 0], p[:, 1]))
    return comps


def _dilate(m, r=1):
    out = m.copy()
    for _ in range(r):
        o = out.copy()
        o[1:] |= out[:-1]; o[:-1] |= out[1:]
        o[:, 1:] |= out[:, :-1]; o[:, :-1] |= out[:, 1:]
        out = o
    return out


def remove_background(rgb):
    """Return alpha mask (bool) for a drawing on a white background."""
    a = rgb.astype(int)
    mn, mx = a.min(2), a.max(2)
    near_white = (mn >= 238) & ((mx - mn) < 14)
    bg = np.zeros(near_white.shape, bool)
    for ys, xs in _components(near_white):
        touches_border = (ys.min() == 0 or xs.min() == 0 or
                          ys.max() == a.shape[0] - 1 or xs.max() == a.shape[1] - 1)
        if touches_border:
            bg[ys, xs] = True
            continue
        if len(ys) < 6:
            continue
        # enclosed region: background if it is surrounded by hair (orange),
        # fabric highlight if surrounded by cream cloth.
        comp = np.zeros_like(near_white)
        comp[ys, xs] = True
        ring = _dilate(comp, 2) & ~comp
        rc = a[ring].mean(0)
        if rc[1] < 195 or len(ys) > 60:
            bg[ys, xs] = True
    fg = ~bg
    # strip the light anti-aliased fringe left by the white background
    edge = fg & _dilate(bg, 1)
    fringe = edge & (mn > 215)
    fg &= ~fringe
    return fg


# ---------------------------------------------------------------- pixelize
def downsample(rgb, alpha, scale, line_weight=6.0):
    """Box-filter downsample that favours dark pixels, so thin line art and
    eyes survive the reduction instead of being averaged into the fill."""
    h, w = alpha.shape
    h2, w2 = h // scale, w // scale
    rgb = rgb[: h2 * scale, : w2 * scale].astype(float)
    al = alpha[: h2 * scale, : w2 * scale].astype(float)
    lum = (rgb @ np.array([0.299, 0.587, 0.114])) / 255.0
    wgt = al * (1.0 + line_weight * (1.0 - lum) ** 2)
    pre = (rgb * wgt[..., None]).reshape(h2, scale, w2, scale, 3).sum((1, 3))
    wsum = wgt.reshape(h2, scale, w2, scale).sum((1, 3))
    cov = al.reshape(h2, scale, w2, scale).sum((1, 3)) / (scale * scale)
    col = pre / np.maximum(wsum, 1e-6)[..., None]
    return col, cov


def grade(col, sat=1.15, contrast=1.08):
    """Slight saturation / contrast lift so the small sprite reads clearly."""
    lum = (col @ np.array([0.299, 0.587, 0.114]))[..., None]
    col = lum + (col - lum) * sat
    col = (col - 128.0) * contrast + 128.0
    return np.clip(col, 0, 255)


def outline_darken(col, mask, amount=0.55):
    """Darken opaque pixels on the silhouette edge -> crisp pixel-art outline."""
    m = mask
    edge = m & ~(np.pad(m, 1)[2:, 1:-1] & np.pad(m, 1)[:-2, 1:-1] &
                 np.pad(m, 1)[1:-1, 2:] & np.pad(m, 1)[1:-1, :-2])
    out = col.copy()
    out[edge] = out[edge] * (1 - amount) + OUTLINE * amount
    return out


def build_palette(samples, n):
    arr = np.concatenate(samples, 0).astype(np.uint8)
    side = int(np.ceil(np.sqrt(len(arr))))
    pad = np.zeros((side * side - len(arr), 3), np.uint8) + arr[0]
    img = Image.fromarray(np.concatenate([arr, pad]).reshape(side, side, 3))
    return img.quantize(colors=n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def apply_palette(col, mask, pal_img):
    img = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8))
    q = img.quantize(palette=pal_img, dither=Image.Dither.NONE).convert("RGB")
    rgba = np.dstack([np.asarray(q), (mask * 255).astype(np.uint8)])
    return Image.fromarray(rgba, "RGBA")


# ---------------------------------------------------------------- main
def main():
    (OUT_SPR / "girl").mkdir(parents=True, exist_ok=True)
    OUT_UI.mkdir(parents=True, exist_ok=True)

    # Frames are already registered by the artist: feet on y~485, head centre
    # x~188 (facing right) / x~152 (facing left). Crop a window around that.
    half_w, top, bottom = 122, 44, 492
    frames = {}
    for d, idx, cx in (("right", range(1, 9), 188), ("left", range(9, 17), 152)):
        lst = []
        for i in idx:
            rgb = np.asarray(Image.open(SRC / "walk" / f"walk_{d}_{i:02d}.jpg").convert("RGB"))
            fg = remove_background(rgb)
            x0 = cx - half_w
            rgb = rgb[top:bottom, x0:x0 + 2 * half_w]
            fg = fg[top:bottom, x0:x0 + 2 * half_w]
            col, cov = downsample(rgb, fg, SCALE)
            mask = cov >= 0.5
            col = outline_darken(grade(col), mask)
            lst.append((col, mask))
        frames[d] = lst

    samples = [c[m] for d in frames for c, m in frames[d]]
    pal = build_palette(samples, PALETTE_COLORS)
    sheet_imgs = []
    for d in ("right", "left"):
        row = []
        for k, (col, mask) in enumerate(frames[d]):
            im = apply_palette(col, mask, pal)
            im.save(OUT_SPR / "girl" / f"{d}_{k}.png")
            row.append(im)
        sheet_imgs.append(row)
    fw, fh = sheet_imgs[0][0].size
    sheet = Image.new("RGBA", (fw * 8, fh * 2), (0, 0, 0, 0))
    for r, row in enumerate(sheet_imgs):
        for c, im in enumerate(row):
            sheet.paste(im, (c * fw, r * fh))
    sheet.save(OUT_SPR / "girl" / "sheet.png")
    prev = Image.new("RGBA", sheet.size, (120, 150, 110, 255))
    prev.alpha_composite(sheet)
    prev.resize((sheet.width * 4, sheet.height * 4), Image.NEAREST).save(
        ROOT / "tools" / "sheet_preview.png")
    feet_y = (485 - top) / SCALE
    print(f"frame size {fw}x{fh}, feet at y={feet_y:.2f} px from top")

    # ---- front illustration: portrait, title art, flower collectible
    front = np.asarray(Image.open(SRC / "front.png").convert("RGB"))
    ffg = remove_background(front)
    rgba = np.dstack([front, (ffg * 255).astype(np.uint8)])
    full = Image.fromarray(rgba, "RGBA")
    bbox = full.getbbox()
    title = full.crop(bbox)
    title.thumbnail((640, 960), Image.LANCZOS)
    title.save(OUT_UI / "title_art.png")

    portrait = full.crop((262, 40, 782, 560)).resize((256, 256), Image.LANCZOS)
    portrait.save(OUT_UI / "portrait.png")

    # The hair flower is the collectible. It overlaps the hair in the
    # illustration, so redraw it with the colours sampled from the ornament.
    draw_flower(128, 4).save(OUT_UI / "flower_icon.png")
    pixel_flower(24, 5).save(OUT_SPR / "flower.png")
    pixel_flower(12, 8).save(OUT_SPR / "flower_small.png")
    print("portrait / title art / flower sprites written")


def pixel_flower(size, factor):
    hd = np.asarray(draw_flower(size * factor, 2)).astype(float)
    col, cov = downsample(hd[..., :3], hd[..., 3] > 127, factor, line_weight=3.0)
    m = cov >= 0.45
    col = outline_darken(grade(col, 1.1, 1.05), m, 0.5)
    return Image.fromarray(np.dstack([col.astype(np.uint8), (m * 255).astype(np.uint8)]), "RGBA")


def draw_flower(size, ss, petals=10):
    """Daisy like the hair ornament: peach petals fading to orange, dark
    brown line art, cream centre. ss = supersampling (1 = hard pixel art)."""
    n = size * ss
    c = (n - 1) / 2.0
    y, x = np.mgrid[0:n, 0:n].astype(float)
    dx, dy = x - c, y - c
    r = np.hypot(dx, dy) / (n / 2.0)
    th = np.arctan2(dy, dx) + np.pi / petals
    wave = np.abs(np.cos(petals * th / 2.0))
    edge = 0.62 + 0.36 * wave ** 0.55          # petal tips at ~0.98
    line = 1.6 / size                            # outline thickness (normalised)
    inside = r < edge
    rc = 0.30
    col = np.zeros((n, n, 3))
    t = np.clip((r - rc) / (0.95 - rc), 0, 1)[..., None]
    inner, outer = np.array([236, 112, 64.]), np.array([252, 214, 186.])
    col[:] = inner * (1 - t) + outer * t
    dark = np.array([92, 46, 36.])
    sep = (wave < 0.16 + 0.9 * line) & (r > rc)   # lines between petals
    rim = inside & (r > edge - line * 1.2)
    col[sep | rim] = dark
    centre = r < rc
    col[centre] = np.array([250, 236, 214.])
    col[(r < rc) & (r > rc - line * 1.1)] = dark
    col[(r < 0.12)] = np.array([244, 176, 110.])
    alpha = inside.astype(float)
    if ss > 1:
        col = (col * alpha[..., None]).reshape(size, ss, size, ss, 3).sum((1, 3))
        a = alpha.reshape(size, ss, size, ss).sum((1, 3))
        col = col / np.maximum(a, 1e-6)[..., None]
        alpha = a / (ss * ss)
    rgba = np.dstack([np.clip(col, 0, 255), alpha * 255]).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


if __name__ == "__main__":
    main()
