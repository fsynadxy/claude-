"""Takes leftover white paper out of finished frames: python3 pockets.py <folder of .webp frames>
Only small pale patches completely ringed by hair or outline, away from the face, are touched (Claude's first drawing:
slivers between strands of hair). Frames without any are left as they are."""
import glob, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

def spots(w):
    ys, xs = np.nonzero(w[..., 3] > 128); y0, h, cx, W = ys.min(), np.ptp(ys), (xs.min() + xs.max()) / 2, np.ptp(xs); rgb = w[..., :3]
    lab, _ = ndi.label((rgb.min(2) >= 226) & (w[..., 3] > 200)); out = np.zeros(lab.shape, bool)
    for i, s in enumerate(ndi.find_objects(lab), 1):
        m = lab[s] == i; a = int(m.sum())
        if not 10 <= a <= 900: continue
        b = (slice(max(s[0].start - 7, 0), s[0].stop + 7), slice(max(s[1].start - 7, 0), s[1].stop + 7)); M = lab[b] == i
        d = ndi.distance_transform_edt(~M); r = w[b][(d > 2.5) & (d <= 6)]; r = r[r[:, 3] > 100][:, :3]
        x, y = (s[1].start + s[1].stop) / 2, (s[0].start + s[0].stop) / 2
        if len(r) < 10 or (r[:, 0] - r[:, 2] > 70).mean() <= 0.8 or (abs(x - cx) < W * .24 and y < y0 + h * .42): continue
        out[b] |= M
    return out

if __name__ == '__main__':
    n = 0
    for f in sorted(glob.glob(sys.argv[1] + '/*.webp')):
        if os.path.basename(f).startswith('fx_'): continue
        w = np.array(Image.open(f).convert('RGBA')).astype(float); m = spots(w)
        if not m.any(): continue
        mn = w[..., :3].min(2); zone = ndi.binary_dilation(m, iterations=2); k = np.clip((250 - mn) / 75, 0, 1); k[m & (mn > 236)] = 0
        a = np.where(zone, np.minimum(w[..., 3] / 255, k), w[..., 3] / 255); q = np.maximum(k, 1e-3)[..., None]
        w[..., :3] = np.where(zone[..., None], np.clip((w[..., :3] - (1 - q) * 250) / q, 0, 255), w[..., :3]); w[..., 3] = a * 255
        Image.fromarray(w.round().astype(np.uint8), 'RGBA').save(f, 'WEBP', quality=92, method=6); n += 1; print(os.path.basename(f), int(m.sum()), 'px')
    print(n, 'frames changed')
