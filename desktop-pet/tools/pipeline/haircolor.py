"""Gives a finished set of frames another hair colour, learnt from two versions of the same picture.

    python3 haircolor.py <old base.png> <new base.png> <frames in> <frames out> [--moles]

Every pixel of her hair moves by the difference the two pictures show for that shade; flower, eyes, skin and clothes stay.
--moles also takes away the two dots under her eye (Claurie has none)."""
import glob, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

FX, FY, FR = 642, 287, 97            # the flower in the base pictures: centre and radius
HEIGHT = 1260                        # and how tall she stands there

def load(p):
    w = np.array(Image.open(p).convert('RGBA')).astype(np.float32)
    return w[..., :3], w[..., 3]

def orange(rgb):                     # anything of the orange family, outlines and greys excluded
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return (r > 176) & (r - b > 62) & (r - g > 34)

def flower(rgb, a, size, base):
    """Where the flower is: the one from the base picture, looked for at a few sizes and angles. (score, x, y, radius)"""
    import cv2
    n = int(FR * 1.05); patch = base[FY - n:FY + n + 1, FX - n:FX + n + 1].astype(np.float32); yy, xx = np.mgrid[-n:n + 1, -n:n + 1]; disc = (np.hypot(xx, yy) < FR).astype(np.float32)
    pic = np.where((a > 100)[..., None], rgb, 255).astype(np.float32); best = (-1, 0, 0, 0); q = 320 / size      # searched small, it is quicker
    small = cv2.resize(pic, None, fx=q, fy=q, interpolation=cv2.INTER_AREA)
    for k in (0.84, 0.9, 0.96, 1.02, 1.08, 1.14):
        f = k * size * q / HEIGHT
        for ang in (0, 9, 18, 27):
            m = cv2.getRotationMatrix2D((n, n), ang, 1); t = cv2.warpAffine(patch, m, (2 * n + 1, 2 * n + 1)); t = cv2.resize(t, None, fx=f, fy=f, interpolation=cv2.INTER_AREA); d = cv2.resize(disc, (t.shape[1], t.shape[0]))
            r = cv2.matchTemplate(small, t, cv2.TM_CCOEFF_NORMED, mask=np.repeat((d > 0.5).astype(np.float32)[..., None], 3, 2)); r[~np.isfinite(r)] = -1; _, v, _, (x, y) = cv2.minMaxLoc(r)
            if v > best[0]: best = (v, (x + t.shape[1] / 2) / q, (y + t.shape[0] / 2) / q, FR * f / q)
    return best

def hair(rgb, a, size, base, stripes=True):
    """Mask of her hair: patches of orange between the outlines, kept or dropped as a whole.
    stripes: her clothes have orange parts of their own."""
    o = orange(rgb) & (a > 100); score, fx, fy, fr = flower(rgb, a, size, base); yy, xx = np.indices(o.shape); petals = np.hypot(xx - fx, yy - fy) < fr
    lab, n = ndi.label(o); out = np.zeros(o.shape, bool); k = (size / HEIGHT) ** 2; w = max(2, round(9 * size / HEIGHT))
    pale = (rgb.min(2) > 200) & (a > 128); coal = (rgb.max(2) < 120) & (np.ptp(rgb, 2) < 26) & (a > 128); dropped = np.zeros(o.shape, bool)
    for i, s in enumerate(ndi.find_objects(lab), 1):
        m = lab[s] == i; area = int(m.sum())
        if area < 4 or petals[s][m].mean() > 0.55: continue            # a petal; a lock that runs on behind the flower is not
        b = tuple(slice(max(q.start - w - 1, 0), q.stop + w + 1) for q in s); M = lab[b] == i; r, g, u = np.median(rgb[b][M], 0)
        ring = ndi.binary_dilation(M, iterations=w) & ~M; skin, black = pale[b][ring].mean(), coal[b][ring].mean()
        cloth = g < 92 or g - u < 29 or (r > 234 and g - u < 40) or (stripes and ((g - u > 56 and area < 16000 * k) or (black > 0.2 and area < 9000 * k) or (black > 0.12 and g - u > 52 and area < 16000 * k)))      # ribbons, pink shadows, a blush; the orange in her skirt and on her hoodie
        eye = (area < 2600 * k and skin > 0.2) or (area < 9000 * k and skin > 0.42)                                                                   # irises, blush, mouth
        (dropped if cloth or eye else out)[b] |= M
    return out, (score, fx, fy, fr), dropped

def learn(old, new, mask):
    """Median colour change for every (red, red - blue) among the hair pixels of the two base pictures."""
    N = 24; q = 256 / N; m = ndi.binary_dilation(mask, iterations=2); c = old[m]; d = new[m] - c
    i = np.clip((c[:, 0] / q).astype(int), 0, N - 1); j = np.clip(((c[:, 0] - c[:, 2]) / q).astype(int), 0, N - 1); T = np.zeros((N, N, 3), np.float32); W = np.zeros((N, N), np.float32)
    for x in range(N):
        for y in range(N):
            t = d[(i == x) & (j == y)]
            if len(t) > 40: T[x, y] = np.median(t, 0); W[x, y] = 1
    idx = ndi.distance_transform_edt(W == 0, return_distances=False, return_indices=True); T = T[tuple(idx)]
    return np.stack([ndi.gaussian_filter(T[..., k], 0.8) for k in range(3)], -1)

def recolour(rgb, mask, T):
    N = len(T); q = 256 / N; i = rgb[..., 0] / q - 0.5; j = (rgb[..., 0] - rgb[..., 2]) / q - 0.5
    d = np.stack([ndi.map_coordinates(T[..., k], [i, j], order=1, mode='nearest') for k in range(3)], -1)
    soft = ndi.gaussian_filter(ndi.binary_dilation(mask, iterations=1).astype(np.float32), 0.6); soft = np.where(mask, 1, soft)
    return np.clip(rgb + d * soft[..., None], 0, 255)

def moles(rgb, a, size, fl):
    """The two dots under her eye. They sit at a known distance and direction from the flower, so small dark dots
    there are enough; lashes are longer, and drawn thicker."""
    k = size / HEIGHT; lum = rgb.mean(2); r = max(3, round(9 * k)); y, x = np.mgrid[-r:r + 1, -r:r + 1]; hat = ndi.grey_closing(lum, footprint=np.hypot(x, y) <= r + 0.3) - lum
    yy, xx = np.indices(lum.shape); dx, dy = (xx - fl[1]) / k, (yy - fl[2]) / k; dist = np.hypot(dx, dy); ang = np.degrees(np.arctan2(dy, dx)); zone = (dist > 270) & (dist < 395) & (ang > 120) & (ang < 152) & (a > 200)
    skin = (rgb[..., 0] > 232) & (rgb[..., 1] > 185) & (rgb[..., 2] > 160); lab, n = ndi.label((hat > 34) & zone, np.ones((3, 3))); C = []
    for i, s in enumerate(ndi.find_objects(lab), 1):
        h, w = s[0].stop - s[0].start, s[1].stop - s[1].start; M = lab[s] == i; n = int(M.sum())
        if not (1 < h <= 24 * k and 1 < w <= 40 * k) or n < 3 or n / (h * w) < 0.45: continue
        b = tuple(slice(max(q.start - 4, 0), q.stop + 4) for q in s); B = lab[b] == i; ring = ndi.binary_dilation(B, iterations=3) & ~ndi.binary_dilation(B, iterations=1)
        if skin[b][ring].mean() > 0.5 and lum[b][B].min() < 165 and (rgb[b][B].max(1).min() < 200): C.append((abs(dist[s][M].mean() - 338) / 30 + abs(ang[s][M].mean() - 134.5) / 9, (s[1].start + s[1].stop) / 2, (s[0].start + s[0].stop) / 2, i))
    if not C: return np.zeros(lab.shape, bool)
    _, x, y, _ = min(C)                                   # the likeliest one, and its neighbour
    return np.isin(lab, [j for _, u, v, j in C if abs(u - x) < 36 * k and abs(v - y) < 20 * k])

def heal(rgb, m):
    m = ndi.binary_dilation(m, iterations=2); w = (~m).astype(np.float32); near = ndi.binary_dilation(m, iterations=7)
    good = w * ((rgb[..., 0] > 240) & (rgb[..., 1] > 215)); f = np.stack([ndi.gaussian_filter(rgb[..., q] * good, 3) for q in range(3)], -1) / np.maximum(ndi.gaussian_filter(good, 3), 1e-4)[..., None]
    t = ndi.gaussian_filter(m.astype(np.float32), 0.7); t = np.where(m, 1, t * near)[..., None]
    return rgb * (1 - t) + f * t

def _one(job):
    f, out, size, base, T, stripes, dots = job; rgb, a = load(f); m, fl, _ = hair(rgb, a, size, base, stripes); new = recolour(rgb, m, T); n = 0
    if dots: q = moles(rgb, a, size, fl); n = int(q.any()); new = heal(new, q) if n else new
    Image.fromarray(np.dstack([new, a]).round().clip(0, 255).astype(np.uint8), 'RGBA').save(os.path.join(out, os.path.basename(f))); return os.path.basename(f)[:-4], round(float(m.sum() / max(1, (a > 128).sum())), 3), n

if __name__ == '__main__':
    old, _ = load(sys.argv[1]); new, _ = load(sys.argv[2]); src, out = sys.argv[3:5]; dots = '--moles' in sys.argv; stripes = '--stripes' in sys.argv; os.makedirs(out, exist_ok=True)
    F = sorted(f for f in glob.glob(src + '/*.png') if not f.endswith('_full.png')); size = round(Image.open(F[0]).height * 0.8)
    m, _, _ = hair(old, np.full(old.shape[:2], 255.0), HEIGHT, old, stripes); T = learn(old, new, m)
    # walking and climbing are drawn from the side, where the dots sit elsewhere
    with ProcessPoolExecutor(4) as e: R = list(e.map(_one, [(f, out, size, old, T, stripes, dots and not os.path.basename(f).startswith(('walk', 'climb'))) for f in F]))
    print(len(R), 'frames, hair share', min(r[1] for r in R), '-', max(r[1] for r in R), '| moles removed on', sum(r[2] for r in R), '| not found on', [r[0] for r in R if not r[2]] if dots else '')
