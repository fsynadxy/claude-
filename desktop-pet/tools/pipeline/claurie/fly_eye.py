"""fly4 was drawn with a washed-out right eye. Puts the left iris there (under the right eyelid): fly_eye.py <out folder>"""
import sys
import cv2, numpy as np
from PIL import Image
from scipy import ndimage as ndi
D = sys.argv[1]; ref = np.array(Image.open(f'{D}/fly_01.png')).astype(np.float32); L = (268, 262, 308, 300)      # the left eye on the first frame
T = ref[L[1]:L[3], L[0]:L[2], :3]; SHIFT = (62, -10); CX, CY, RX, RY = 288.5, 281.5, 14.0, 14.5                     # from eye to eye; the iris
for k in range(1, 5):
    f = f'{D}/fly_{k:02d}.png'; w = np.array(Image.open(f)).astype(np.float32); area = w[240:330, 240:340, :3]; _, v, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(area, T, cv2.TM_CCOEFF_NORMED)); dx, dy = x + 240 - L[0], y + 240 - L[1]
    yy, xx = np.indices(w.shape[:2]); cx, cy = CX + dx + SHIFT[0], CY + dy + SHIFT[1]; m = (((xx - cx) / RX) ** 2 + ((yy - cy) / RY) ** 2 <= 1).astype(np.float32); m = ndi.gaussian_filter(m, 0.7)
    src = np.roll(w[..., :3], (SHIFT[1], SHIFT[0]), (0, 1)); lid = ndi.gaussian_filter((w[..., :3].mean(2) < 118).astype(np.float32), 0.5); m = np.clip(m - lid, 0, 1)[..., None]
    w[..., :3] = w[..., :3] * (1 - m) + src * m; Image.fromarray(w.round().clip(0, 255).astype(np.uint8), 'RGBA').save(f); print(f'fly_{k:02d} match {v:.2f} moved {dx},{dy}')
