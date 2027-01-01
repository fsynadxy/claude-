"""Blink and talk frames: only the eyes or the mouth of the edited pictures go onto the base; the two
beauty marks, which the closed-eye edits dropped, are put back. Run in the work dir after base3.py."""
import numpy as np, cv2
from scipy import ndimage as ndi
from PIL import Image
base = np.array(Image.open('out/idle_full.png')).astype(np.float64)
ref = np.array(Image.open('ref.png').convert('RGB')).astype(np.float32)
H, W = ref.shape[:2]
yy, xx = np.mgrid[0:H, 0:W]
EYES = [(407, 495, 72, 46), (582, 460, 80, 50)]      # cx, cy, rx, ry
MOUTH = [(508, 539, 34, 22)]
MARKS = [(409, 528), (420, 528)]

def composite(name, ellipses, marks_dy=None):
    ed = np.array(Image.open(f'raw/{name}.png').convert('RGB').resize((W, H), Image.LANCZOS)).astype(np.float32)
    g1, g2 = (cv2.GaussianBlur(cv2.cvtColor(i, cv2.COLOR_RGB2GRAY), (5, 5), 0) for i in (ref, ed))
    cc, warp = cv2.findTransformECC(g1, g2, np.eye(2, 3, dtype=np.float32), cv2.MOTION_AFFINE, (3, 100, 1e-5), None, 5)
    al = cv2.warpAffine(ed, warp, (W, H), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP, borderValue=(255, 255, 255)).astype(np.float64)
    m = np.zeros((H, W))
    for cx, cy, rx, ry in ellipses: m[((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1] = 1
    soft = ndi.gaussian_filter(m, 3)[..., None]
    out = base.copy(); out[..., :3] = base[..., :3] * (1 - soft) + al * soft
    if marks_dy is not None:
        # a thin pale halo the edit may leave where lashes cross the hair: take the nearest hair or line colour instead
        light = out[..., :3].min(2) > 200; disk = np.hypot(*np.mgrid[-4:5, -4:5]) <= 4.3
        halo = light & ~ndi.binary_dilation(ndi.binary_opening(light, disk), iterations=1) & (m > 0) & ((xx < 396) | (xx > 600))
        thick = ndi.binary_dilation(ndi.binary_opening(light, disk), iterations=1); halo = ndi.binary_dilation(halo, iterations=3) & (out[..., :3].min(2) > 105) & (np.ptp(out[..., :3], axis=2) < 95) & ~thick
        near = ndi.distance_transform_edt(halo | light | (out[..., :3].min(2) > 135), return_distances=False, return_indices=True)
        out[halo, :3] = out[near[0][halo], near[1][halo], :3]
        # marks the edit kept (sometimes only one of them, sometimes moved) go first
        box = np.s_[518:552, 396:436]; d, k = ndi.label(out[box][..., :3].max(2) < 150)
        for q in range(1, k + 1):
            g = d == q
            if g.sum() < 160 and not (g[0].any() or g[:, 0].any() or g[:, -1].any()):
                g = ndi.binary_dilation(g, iterations=3); skin = np.median(out[box][..., :3][(out[box][..., :3].min(2) > 200)], axis=0); v = out[box]; v[g, :3] = skin; out[box] = v
    if marks_dy is not None:
        for cx, cy in MARKS:
            r = 7
            dot = ref[cy - r:cy + r + 1, cx - r:cx + r + 1].astype(np.float64)
            g = np.hypot(*np.mgrid[-r:r + 1, -r:r + 1])[..., None]
            dark = np.clip((215 - dot.mean(2, keepdims=True)) / 90, 0, 1) * np.clip(5.5 - g, 0, 1)
            y = cy + marks_dy
            s = np.s_[y - r:y + r + 1, cx - r:cx + r + 1, :3]
            out[s] = out[s] * (1 - dark) + dot * dark
    Image.fromarray(out.round().clip(0, 255).astype(np.uint8), 'RGBA').save(f'out/{name}_full.png')
    print(name, 'ecc', round(cc, 3))

composite('blink_half', EYES, 7)
composite('blink_closed', EYES, 9)
composite('talk', MOUTH)
composite('talk_half', MOUTH)
