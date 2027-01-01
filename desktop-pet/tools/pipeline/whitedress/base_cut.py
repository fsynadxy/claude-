"""raw/base.png -> work/base_transparent.png (the idle frame, before blinking and talking are put on it)"""
import os, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')]
import numpy as np, cut, paper
from PIL import Image
rgb = np.array(Image.open('raw/base.png').convert('RGB')).astype(float); face = np.zeros(rgb.shape[:2], bool); face[235:480, 350:700] = True
fg, a = cut.cutout(rgb, protect=face); fg, a = paper.clear(rgb, a, face)
os.makedirs('work', exist_ok=True); Image.fromarray(np.dstack([fg, a * 255]).round().astype(np.uint8), 'RGBA').save('work/base_transparent.png')
