"""Cuts the base picture out of its off-white paper: work dir has ref.png; writes out/idle_full.png."""
import os, sys, numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import cut
rgb = np.array(Image.open('ref.png').convert('RGB')).astype(np.float64)
H, W, _ = rgb.shape
fg, a = cut.cutout(rgb)
ys, xs = np.where(a > 0.5); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
h, w = y1 - y0, x1 - x0
prot = np.zeros((H, W), bool); prot[y0 + int(h * .17):y0 + int(h * .38), x0 + int(w * .28):x0 + int(w * .68)] = True
fg, a = cut.cutout(rgb, protect=prot)
lab, comps = cut.components(a)
keep = max(comps, key=lambda c: c[1])[0]
a = np.where(lab == keep, a, 0)
os.makedirs('out', exist_ok=True)
Image.fromarray(np.dstack([fg, a * 255]).round().astype(np.uint8), 'RGBA').save('out/idle_full.png')
ys, xs = np.where(a > 0.05); print('bbox', xs.min(), ys.min(), xs.max(), ys.max())
