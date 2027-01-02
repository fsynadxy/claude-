"""The dots under Claurie's eye that haircolor.py --moles does not find, by hand: last_dots.py <folder of 640x800 frames>"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
DOTS = {'fly_03': [(280.4, 300.9)], 'fly_04': [(281.5, 300)], 'blink_02': [(269.5, 326.5)], 'pat_03': [(283, 300.7), (288.2, 302)], 'read_03': [(284.9, 297.2)], 'sad_01': [(269.1, 326.7)], 'shy_01': [(269, 323), (262.2, 324.6)],
        'dizzy_03': [(299.9, 315.6), (305.4, 318)],
        'climb_01': [(158.2, 177.7), (152, 184.6)], 'climb_02': [(144.5, 187.1), (149.5, 183.7), (147, 197), (140.2, 202)], 'climb_03': [(156.4, 177.9), (148.2, 183.2)], 'climb_04': [(142.2, 186.7), (147.5, 196.9), (146.7, 185.1, 2), (150.3, 183.3, 2), (152.6, 180.8, 1.7)]}       # a third number: how far around the dot, when a lash is close
# a fainter one at the corner of her other eye
FAINT = {'angry_01': [(360, 299.6)], 'bored_01': [(358.4, 398.7)], 'curtsy_01': [(364.5, 302.0)], 'curtsy_02': [(368.0, 297.5)], 'curtsy_03': [(365.5, 302.5)], 'curtsy_04': [(368.0, 304.0)], 'fall_01': [(355.0, 381.0)], 'hair_01': [(374.4, 285.4)], 'hang_02': [(371.5, 244.5)], 'idle_01': [(364.5, 299.5)], 'land_02': [(358.0, 477.5)], 'land_03': [(360.5, 358.5)], 'land_04': [(357.0, 332.5)], 'poke_01': [(364.0, 299.5)], 'sit_01': [(378.5, 426.0)], 'talk_01': [(364.5, 299.5)], 'talk_02': [(364.5, 299.5)], 'tea_01': [(364.5, 303.5)], 'tea_02': [(364.5, 303.5)], 'tea_04': [(364.5, 303.5)], 'think_01': [(367.0, 290.0)], 'yawn_01': [(368.6, 303)]}
for n, v in FAINT.items(): DOTS[n] = DOTS.get(n, []) + v
K = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0          # 1.6 for the film's frames
for n, spots in DOTS.items():
    f = f'{sys.argv[1]}/{n}.png'
    try: w = np.array(Image.open(f)).astype(np.float32)
    except FileNotFoundError: continue
    yy, xx = np.indices(w.shape[:2]); c = w[..., :3]
    for x, y, *q in spots:
        R = q[0] if q else 3.2
        d = np.hypot(xx - x * K, yy - y * K); red = n == 'shy_01'; near = (d > 3.2 * K) & (d < 8 * K)
        good = near & ((c[..., 0] > 235) & (c[..., 1] < 150) & (c[..., 1] > 70) if red else (c[..., 0] > 240) & (c[..., 1] > 218)); col = np.median(c[good], 0); dark = c[..., 1] < col[1] - 9 if not red else c[..., 0] < 232
        m = (d < (R + 0.4) * K) & ndi.binary_dilation(dark & (d < R * K), iterations=round(K)); t = ndi.gaussian_filter(m.astype(np.float32), 0.6 * K); t = np.where(m, 1, t * (d < (R + 1.8) * K))[..., None]; c[:] = c * (1 - t) + col * t
    Image.fromarray(w.round().clip(0, 255).astype(np.uint8), 'RGBA').save(f); print(n, len(spots))
