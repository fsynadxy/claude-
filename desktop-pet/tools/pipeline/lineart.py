"""Only the lines of a base picture: python3 lineart.py <picture> <out.png>
Transparent PNG with the drawn outlines in one dark brown; dark areas (bows, skirts, pupils) become outlines too."""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi
rgb = np.array(Image.open(sys.argv[1]).convert('RGB').filter(ImageFilter.MedianFilter(5))).astype(np.float32); mx, mn = rgb.max(2), rgb.min(2); chroma = mx - mn
g = lambda x, s: ndi.gaussian_filter(x, s)
soft = np.stack([g(rgb[..., k], 1.2) for k in range(3)], -1); lum = soft.mean(2)
local = ndi.percentile_filter(lum[::2, ::2], 80, size=21).repeat(2, 0).repeat(2, 1)[:lum.shape[0], :lum.shape[1]]; local = g(local, 3)
# a line is much darker than what surrounds it, whatever colour that is
rel = np.clip((local - lum) / np.maximum(local, 1), 0, 1); a = np.clip((rel - 0.24) / 0.22, 0, 1)
# finer lines around her mouth
yy, xx = np.indices(lum.shape); face = g(((((xx - 505) / 85) ** 2 + ((yy - 548) / 22) ** 2) < 1).astype(np.float32), 6); a = np.maximum(a, np.clip((rel - 0.085) / 0.12, 0, 1) * face)
# inside dark cloth there is nothing brighter around: there, only its brown border counts
coal = g(((mx < 128) & (chroma < 46)).astype(np.float32), 3.0); body = ndi.binary_erosion(coal > 0.5, iterations=3); a = np.where(body, 0, a)
a = np.clip((g(a, 0.9) - 0.32) / 0.36, 0, 1); lab, n = ndi.label(a > 0.35); size = ndi.sum(a > 0.35, lab, range(1, n + 1)); peak = ndi.maximum(a, lab, range(1, n + 1)); small = np.isin(lab, 1 + np.nonzero((size < 14) | (peak < 0.72))[0]); a[ndi.binary_dilation(small, iterations=2) & ~ndi.binary_dilation((lab > 0) & ~small, iterations=1)] = 0
out = np.zeros(rgb.shape[:2] + (4,), np.uint8); out[..., :3] = (74, 36, 24); out[..., 3] = (a * 255).round(); Image.fromarray(out, 'RGBA').save(sys.argv[2])
