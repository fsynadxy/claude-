"""Packs out/ into Clauelle.zip, which the app's look screen imports as a custom look. Run in the work dir after frames3.py."""
import io, json, os, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
for f in ('dizzy_02', 'dizzy_04'):      # a stray light blob the picture has between two strands
    a = np.array(Image.open(f'out/{f}.png')); box = a[420:470, 415:468]
    box[(box[..., :3].min(2) > 185)] = 0
    Image.fromarray(a).save(f'out/{f}.png')
counts = json.load(open('out/manifest.json'))
names = [f'{k}_{i + 1:02d}' for k in sorted(counts) for i in range(counts[k])]

def webp(name):
    b = io.BytesIO(); Image.open(f'out/{name}.png').save(b, 'WEBP', quality=90, method=6)
    return b.getvalue()

with ThreadPoolExecutor(os.cpu_count()) as ex, zipfile.ZipFile('Clauelle.zip', 'w', zipfile.ZIP_STORED) as z:
    z.writestr('skin.json', json.dumps({'name': 'Clauelle'}))
    for name, data in zip(names, ex.map(webp, names)): z.writestr(name + '.webp', data)
print(sum(counts.values()), 'frames', os.path.getsize('Clauelle.zip') // 1024, 'KB')
