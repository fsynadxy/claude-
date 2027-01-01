import json, os, numpy as np
from PIL import Image
from scipy import ndimage as ndi
import sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import cut

CW, CH, BASE, UNIT = 640, 800, 780, 640   # canvas, feet baseline, standing height in px
# anim: src, layout (c,r), cells used, anchor, scale ref
#   ref: ('self', cell) -> that cell's bbox height is a standing height
#        ('borrow', anim, factor) -> reuse another anim's px-scale

F = json.load(open('scales.json')) if os.path.exists('scales.json') else {}
CFG = {
 'walk':   dict(src='walk8', grid=(4, 2), cells=[0, 1, 2, 3, 4, 5, 6, 7], anchor='feet', ref=('self', 0, 1.0)),
 'drag':   dict(src='drag', grid=(1, 1), cells=[0], anchor='air', ref=('self', 0, 1.0)),
 'fall':   dict(src='fall', grid=(1, 1), cells=[0], anchor='air', ref=('borrow', 'poke', F.get('fall', 1.0))),
 'land':   dict(src='land4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('borrow', 'wave', F.get('land', 1.0))),
 'sit':    dict(src='sit', grid=(2, 1), cells=[0, 1], anchor='feet', ref=('fixed', F.get('sit', 0.45))),
 'sleep':  dict(src='sleep', grid=(2, 1), cells=[0, 1], anchor='feet', ref=('fixed', F.get('sleep', 0.45))),
 'poke':   dict(src='poke', grid=(1, 1), cells=[0], anchor='feet', ref=('self', 0, 1.0)),
 'pat':    dict(src='pat4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 1, 1.0)),
 'read':   dict(src=next(n for n in ('music4', 'read4', 'twirl4') if os.path.exists(f'raw/{n}.png')), grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 1, 1.0)),
 'tea':    dict(src='tea4', grid=(2, 2), cells=[0, 1, 2, 0], anchor='feet', ref=('self', 0, 1.0)),
 'yawn':   dict(src='yawn4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 0, 1.0)),
 'curtsy': dict(src='curtsy4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 0, 1.0)),
 'wave':   dict(src='wave4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 1, 1.0)),
 'think':  dict(src='think', grid=(1, 1), cells=[0], anchor='feet', ref=('self', 0, 1.0)),
 'happy':  dict(src='happy4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet_rel', ref=('borrow', 'wave', F.get('happy', 1.0))),
 'angry':  dict(src='angry', grid=(1, 1), cells=[0], anchor='feet', ref=('self', 0, 1.0)),
 'shy':    dict(src='shy', grid=(1, 1), cells=[0], anchor='feet', ref=('self', 0, 1.0)),
 'sad':    dict(src='sad', grid=(1, 1), cells=[0], anchor='feet', ref=('self', 0, 1.0)),
 'dizzy':  dict(src='dizzy4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 1, 1.0)),
 'bored':  dict(src='bored', grid=(1, 1), cells=[0], anchor='feet', ref=('borrow', 'poke', F.get('bored', 1.0))),
 'hair':   dict(src='hair', grid=(1, 1), cells=[0], anchor='feet', ref=('self', 0, 1.0)),
 'climb':  dict(src='climb4', grid=(4, 1), cells=[0, 1, 2, 3], anchor='left', yanchor='top', ref=('fixed', F.get('climb', 0.45))),
 'fly':    dict(src='fly4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='air', ref=('borrow', 'wave', F.get('fly', 1.0))),
 'hang':   dict(src='hang', grid=(2, 1), cells=[0, 1], anchor='top', ref=('fixed', F.get('hang', 0.45))),
}
ORDER = ['poke', 'read', 'wave'] + [k for k in CFG if k not in ('poke', 'read', 'wave')]

def clear_paper(rgb, fg, a, protect):
    """Clears slivers of pure white paper left between strands. Her hoodie, skin and shoes are cream, so only
    the whites of her eyes need protecting; smaller specks are crayon texture."""
    mn, mx = rgb.min(2), rgb.max(2)
    lab, n = ndi.label((mn >= 246) & (mx - mn < 9) & (a > 0.05) & ~protect)
    if not n: return fg, a
    size = ndi.sum(lab > 0, lab, range(1, n + 1))
    paper = np.isin(lab, 1 + np.nonzero(size >= 30)[0])
    zone = ndi.binary_dilation(paper, cut.disk(4)) & ~protect
    soft = np.where(zone, np.minimum(a, np.clip((255.0 - mn) / 70.0, 0, 1)), a)
    soft[paper] = 0
    k = np.maximum(soft, 1e-6)[..., None]
    return np.where(zone[..., None], np.clip((rgb - (1 - k) * 255.0) / k, 0, 255), fg), soft

def load_cells(name, cfg):
    rgb = np.array(Image.open(f'raw/{cfg["src"]}.png').convert('RGB')).astype(np.float64)
    fg, a = cut.cutout(rgb)
    H, W = a.shape
    c, r = cfg['grid']
    # second pass: keep enclosed white areas inside each character's face zone (eye whites)
    protect = np.zeros((H, W), bool)
    lab0, comps0 = cut.components(a, min_px=int(H * W * 0.002))
    for cid, size, sl in comps0:
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        h, w = y1 - y0, x1 - x0
        protect[y0 + int(h * 0.17): y0 + int(h * 0.38), x0 + int(w * 0.33): x0 + int(w * 0.67)] = True
    if name == 'fall':      # her face sits lower here: the hair flies up above it
        protect[:] = False
        for cid, size, sl in comps0:
            y0, x0 = sl[0].start, sl[1].start; h, w = sl[0].stop - y0, sl[1].stop - x0
            protect[y0 + int(h * 0.32): y0 + int(h * 0.52), x0 + int(w * 0.25): x0 + int(w * 0.75)] = True
    fg, a = cut.cutout(rgb, protect=protect)
    face = protect.copy()    # a wider face zone here: sitting and dangling poses have it lower or wider
    for cid, size, sl in comps0:
        y0, x0 = sl[0].start, sl[1].start; h, w = sl[0].stop - y0, sl[1].stop - x0
        if name not in ('walk', 'climb'): face[y0 + int(h * 0.17): y0 + int(h * 0.52), x0 + int(w * (0.38 if name == 'fly' else 0.24)): x0 + int(w * (0.62 if name == 'fly' else 0.72))] = True
    fg, a = clear_paper(rgb, fg, a, face)
    lab, comps = cut.components(a, min_px=int(H * W * 0.00004))
    cells = {i: np.zeros((H, W), bool) for i in range(c * r)}
    for cid, size, s in comps:
        cy = (s[0].start + s[0].stop) / 2; cx = (s[1].start + s[1].stop) / 2
        idx = min(int(cy / (H / r)), r - 1) * c + min(int(cx / (W / c)), c - 1)
        cells[idx][s] |= lab[s] == cid
    out = []
    for idx in cfg['cells']:
        m = cells[idx]
        if name not in ('fall',):        # one connected figure per cell: loose marks (a sigh puff, stray strokes) are dropped
            l2, n2 = ndi.label(ndi.binary_dilation(m, iterations=2))
            if n2 > 1: m = m & (l2 == 1 + np.argmax(ndi.sum(m, l2, range(1, n2 + 1))))
        x0c = (idx % c) * W / c
        ys, xs = np.where(m)
        bb = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        al = np.where(m, a, 0)
        if cfg.get('wall'):
            # drawn wall line: leftmost long thin vertical stroke -> crop it and everything left of it
            sub = m[:, bb[0]:bb[0] + 80]
            colfill = sub.sum(0)
            tall = np.where(colfill > 0.55 * (bb[3] - bb[1]))[0]
            if len(tall):
                cutx = bb[0] + tall.max() + 3
                al[:, :cutx] = 0
                m = al > 0.05
                ys, xs = np.where(m); bb = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        out.append(dict(fg=fg, a=al, bb=bb, cell_x0=x0c, cell_w=W / c, cell_y0=(idx // c) * H / r))
    return out

scales, frames_meta, manifest = {}, {}, {}
for name in ORDER:
    cfg = CFG[name]
    cells = load_cells(name, cfg)
    kind, *rest = cfg['ref']
    if kind == 'self':
        i, f = rest
        bb = cells[i]['bb']; scales[name] = UNIT / (bb[3] - bb[1]) * f
    elif kind == 'fixed':
        scales[name] = rest[0]
    else:
        other, f = rest; scales[name] = scales[other] * f
    s = scales[name]
    # common horizontal placement: cell-relative, then center the union of frames
    rel = []
    for fr in cells:
        x0, y0, x1, y1 = fr['bb']
        rel.append((x0 - fr['cell_x0'], y0 - fr['cell_y0'], x1 - fr['cell_x0'], y1 - fr['cell_y0']))
    ux0 = min(r[0] for r in rel); ux1 = max(r[2] for r in rel)
    uy0 = min(r[1] for r in rel); uy1 = max(r[3] for r in rel)
    files = []
    for k, (fr, rr) in enumerate(zip(cells, rel)):
        x0, y0, x1, y1 = fr['bb']
        if cfg.get('perframe_h'):
            s = cfg['perframe_h'] / (y1 - y0)
        crop_rgb = fr['fg'][y0:y1, x0:x1]; crop_a = fr['a'][y0:y1, x0:x1]
        nw, nh = max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s))
        pre = np.dstack([crop_rgb * crop_a[..., None], crop_a * 255])
        ch = [np.array(Image.fromarray(pre[..., j].astype(np.float32), 'F').resize((nw, nh), Image.LANCZOS)) for j in range(4)]
        A = np.clip(ch[3], 0, 255) / 255.0
        RGB = np.where(A[..., None] > 1e-4, np.dstack(ch[:3]) / np.maximum(A[..., None], 1e-4), 0)
        img = Image.fromarray(np.dstack([np.clip(RGB, 0, 255), A * 255]).round().astype(np.uint8), 'RGBA')
        anchor = cfg['anchor']
        if anchor == 'left':
            px = round((rr[0] - ux0) * s)
        else:
            px = round(CW / 2 - (ux1 - ux0) * s / 2 + (rr[0] - ux0) * s)
        anchor = cfg.get('yanchor', anchor)
        if anchor == 'feet':
            py = BASE - nh
        elif anchor == 'feet_rel':      # keep cell-relative heights (bounce); union bottom on baseline
            py = round(BASE - (uy1 - uy0) * s + (rr[1] - uy0) * s)
        elif anchor == 'top':
            py = round(40 + (rr[1] - uy0) * s)
        else:  # air: centered vertically with the standing figure's center
            py = round(BASE - UNIT / 2 - nh / 2)
        canvas = Image.new('RGBA', (CW, CH), (0, 0, 0, 0))
        if px < 0 or px + nw > CW or py < 0 or py + nh > CH:
            print(f'  ! {name}[{k}] exceeds canvas: px={px} py={py} size={nw}x{nh}')
        canvas.alpha_composite(img, (max(px, 0) if px >= 0 else 0, max(py, 0)) ) if px >= 0 and py >= 0 else canvas.paste(img, (px, py), img)
        fn = f'{name}_{k + 1:02d}.png'
        canvas.save('out/' + fn); files.append(fn)
    manifest[name] = len(files)
    print(f'{name}: scale {s:.3f}, frames {len(files)}')

# idle family from the base: measured height and feet line, kept at the base's own horizontal centre
b = np.array(Image.open('out/idle_full.png'))[..., 3] > 12
ys, xs = np.where(b); top, feet, left, right = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
s = UNIT / (feet - top)
for src, dst in [('idle', 'idle_01'), ('blink_half', 'blink_01'), ('blink_closed', 'blink_02'), ('talk', 'talk_01'), ('talk_half', 'talk_02')]:
    im = Image.open(f'out/{src}_full.png')
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    canvas = Image.new('RGBA', (CW, CH), (0, 0, 0, 0))
    canvas.paste(im, (round(CW / 2 - (left + right) / 2 * s), round(BASE - feet * s)), im)
    canvas.save(f'out/{dst}.png')
manifest.update(idle=1, blink=2, talk=2)
json.dump(manifest, open('out/manifest.json', 'w'), indent=1)
