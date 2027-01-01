"""Clears what cut.cutout() leaves of the white paper in Claudette's first drawing: pockets between strands of hair and
between her feet, and pale crumbs on the outlines. Her dress, skin and eyes are (nearly) white too, so a white patch only
counts as paper when it is ringed by outline or hair, not by pink."""
import numpy as np
from scipy import ndimage as ndi
import cut

def pockets(rgb, a, face):
    mn = rgb.min(2); ch = rgb.max(2) - mn
    lab, n = ndi.label((mn >= 243) & (ch < 12) & (a > 0.05)); out = np.zeros(a.shape, bool)
    if not n: return out
    size = ndi.sum(lab > 0, lab, range(1, n + 1)); H, W = a.shape
    for i, s in enumerate(ndi.find_objects(lab), 1):
        if size[i - 1] < 24: continue
        sub = (slice(max(s[0].start - 14, 0), s[0].stop + 14), slice(max(s[1].start - 14, 0), s[1].stop + 14)); m = lab[sub] == i
        ys, xs = np.nonzero(m)
        if face[sub][ys, xs].mean() > 0.3: continue
        d = ndi.distance_transform_edt(~m); ring = rgb[sub][(d > 5) & (d <= 11)]
        if ((ring[:, 0] > 235) & (ring[:, 2] > 200)).mean() < 0.3: out[sub] |= m
    return out

def clear(rgb, a, face, T=70.0, reach=9):
    """rgb: the sheet as drawn, a: alpha from cut.cutout. Returns (fg, alpha) with the remaining paper taken out."""
    mn = rgb.min(2); ch = rgb.max(2) - mn; hole = pockets(rgb, a, face)
    hole = ndi.binary_propagation(hole, mask=hole | ((mn > 222) & (ch < 16) & (ndi.distance_transform_edt(~hole) <= 16 if hole.any() else hole)))      # into the narrow corners
    bg = hole | (a < 0.02)
    # crumbs: pale neutral pixels that touch the background, followed a few pixels inwards along the outline
    pale = (mn > 205) & (ch < 16) & ~face; near = ndi.distance_transform_edt(~bg) <= reach
    crumbs = ndi.binary_propagation(ndi.binary_dilation(bg, iterations=2) & pale & near, mask=pale & near)
    zone = (ndi.distance_transform_edt(~hole) <= 5 if hole.any() else hole) | (ndi.binary_dilation(crumbs, iterations=1) & ~face)
    soft = np.where(zone, np.minimum(a, np.clip((255.0 - mn) / T, 0, 1)), a); soft[hole & (mn >= 246)] = 0
    k = np.maximum(soft, 1e-6)[..., None]; base = np.clip((rgb - (1 - k) * 255.0) / k, 0, 255)
    return base, soft
