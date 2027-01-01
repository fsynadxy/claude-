import json, os, sys, numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')]
import cut, paper

K = float(os.environ.get('SCALE', 1))      # 1.6 for the films
CW, CH, BASE, UNIT = round(640 * K), round(800 * K), round(780 * K), round(640 * K)   # canvas, feet baseline, standing height in px
# anim: src, layout (c,r), cells used, anchor, scale ref
#   ref: ('self', cell) -> that cell's bbox height is a standing height
#        ('borrow', anim, factor) -> reuse another anim's px-scale
F = json.load(open('scales.json')) if os.path.exists('scales.json') else {}
F = {k: v * (K if k in ('sit', 'sleep', 'hang', 'climb') else 1) for k, v in F.items()}
CFG = {
 'walk':   dict(src='walk8', grid=(4, 2), cells=[0, 1, 2, 3, 4, 5, 6, 7], anchor='feet', ref=('self', 0, 1.0)),
 'drag':   dict(src='drag', grid=(1, 1), cells=[0], anchor='air', ref=('self', 0, 1.0)),
 'fall':   dict(src='fall', grid=(1, 1), cells=[0], anchor='air', ref=('borrow', 'poke', F.get('fall', 1.0))),
 'land':   dict(src='land4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('borrow', 'wave', F.get('land', 1.0))),
 'sit':    dict(src='sit', grid=(2, 1), cells=[0, 1], anchor='feet', ref=('fixed', F.get('sit', 0.45))),
 'sleep':  dict(src='sleep', grid=(2, 1), cells=[0, 1], anchor='feet', ref=('fixed', F.get('sleep', 0.45))),
 'poke':   dict(src='poke', grid=(1, 1), cells=[0], anchor='feet', ref=('self', 0, 1.0)),
 'pat':    dict(src='pat4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 1, 1.0)),
 'read':   dict(src='twirl4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 1, 1.0)),
 'tea':    dict(src='tea4', grid=(2, 2), cells=[0, 1, 2, 3], anchor='feet', ref=('self', 0, 1.0)),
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
if len(sys.argv) > 1: ORDER = [k for k in ORDER if k in sys.argv[1:]]     # only some of them, to try something

def load_cells(name, cfg):
    rgb = np.array(Image.open(f'raw/{cfg["src"]}.jpg').convert('RGB')).astype(np.float64)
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
    fg, a = cut.cutout(rgb, protect=protect)
    face = protect.copy()
    for cid, size, sl in comps0:      # the face sits lower or further aside in some poses
        y0, x0 = sl[0].start, sl[1].start; h, w = sl[0].stop - y0, sl[1].stop - x0
        if name not in ('walk', 'climb'): face[y0 + int(h * 0.14): y0 + int(h * (0.40 if name not in ('sit', 'sleep', 'hang', 'land', 'bored', 'fall') else 0.52)), x0 + int(w * 0.33): x0 + int(w * 0.67)] = True
    fg, a = paper.clear(rgb, a, face)
    lab, comps = cut.components(a, min_px=int(H * W * 0.00004))
    cells = {i: np.zeros((H, W), bool) for i in range(c * r)}
    for cid, size, s in comps:
        cy = (s[0].start + s[0].stop) / 2; cx = (s[1].start + s[1].stop) / 2
        idx = min(int(cy / (H / r)), r - 1) * c + min(int(cx / (W / c)), c - 1)
        cells[idx][s] |= lab[s] == cid
    out = []
    for idx in cfg['cells']:
        m = cells[idx]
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

def mend_feet(cells, good=2):
    """The upper row of wave4 was drawn over the edge of its cell: her feet are cut off and, without a closed outline,
    come out hollow. The lower row has the same legs with whole feet, so those are put underneath."""
    import cv2
    def crop(fr): x0, y0, x1, y1 = fr['bb']; return fr['fg'][y0:y1, x0:x1], fr['a'][y0:y1, x0:x1]
    white = lambda f, a: (f * a[..., None] + 255 * (1 - a[..., None])).astype(np.float32).mean(2)
    gf, ga = crop(cells[good]); gw = white(gf, ga)
    for fr in cells[:2]:
        f, a = crop(fr); w = white(f, a); H, W = a.shape; cx = W // 2
        y0, y1, x0, x1 = H - 260, H - 90, max(cx - 260, 0), min(cx + 260, W)
        res = cv2.matchTemplate(gw, w[y0:y1, x0:x1], cv2.TM_CCOEFF_NORMED); _, v, _, (mx, my) = cv2.minMaxLoc(res)
        dy, dx = my - y0, mx - x0                                     # (x, y) here is (x + dx, y + dy) in the good one
        join = H - 84; n = ga.shape[0] - dy                            # height once the feet are whole
        nf = np.zeros((n, W, 3)); na = np.zeros((n, W)); nf[:join], na[:join] = f[:join], a[:join]
        for y in range(join, n):
            k = min(1.0, (y - join) / 10)                              # a short cross-fade over the ankles
            for src, dst in ((gf, nf), (ga, na)):
                row = np.zeros_like(dst[y]); xs = np.arange(W); ok = (xs + dx >= 0) & (xs + dx < ga.shape[1]); row[ok] = src[y + dy][xs[ok] + dx]
                dst[y] = row if k == 1 or y >= H else row * k + (f if dst is nf else a)[y] * (1 - k)
        x, y, *_ = fr['bb']; print(f'  feet added: match {v:.3f}, offset {dx},{dy}, {n - H} px longer')
        full_f = np.zeros((y + n, x + W, 3)); full_a = np.zeros((y + n, x + W)); full_f[y:, x:], full_a[y:, x:] = nf, na
        fr.update(fg=full_f, a=full_a, bb=(x, y, x + W, y + n))

scales, frames_meta, manifest = {}, {}, {}
for name in ORDER:
    cfg = CFG[name]
    cells = load_cells(name, cfg)
    whole = cells[1]['bb'][3] - cells[1]['bb'][1] if name == 'wave' else 0
    if name == 'wave':
        mend_feet(cells)
        for fr in cells: fr['s'] = UNIT / (fr['bb'][3] - fr['bb'][1] if fr is cells[0] or fr is cells[1] else whole)     # all four stand equally tall
    kind, *rest = cfg['ref']
    if kind == 'self':
        i, f = rest
        bb = cells[i]['bb']; scales[name] = UNIT / (bb[3] - bb[1]) * f
    elif kind == 'fixed':
        scales[name] = rest[0]
    else:
        other, f = rest; scales[name] = scales[other] * f
    s = scales[name]
    if name == 'wave': scales['wave'] = UNIT / whole      # what the other poses were sized by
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
        s = fr.get('s', s)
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
            py = round(40 * K + (rr[1] - uy0) * s)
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

# idle family from the pixel-exact base (character height 1488 in 1024x1536, feet at 1505)
s = UNIT / 1488
for src, dst in [('idle', 'idle_01'), ('blink_half', 'blink_01'), ('blink_closed', 'blink_02'), ('talk', 'talk_01'), ('talk_half', 'talk_02')]:
    im = Image.open(f'out/{src}_full.png')
    im = im.resize((round(1024 * s), round(1536 * s)), Image.LANCZOS)
    canvas = Image.new('RGBA', (CW, CH), (0, 0, 0, 0))
    canvas.alpha_composite(im, (round(CW / 2 - im.width / 2), round(BASE - 1505 * s)))
    canvas.save(f'out/{dst}.png')
manifest.update(idle=1, blink=2, talk=2)
json.dump(manifest, open('out/manifest.json', 'w'), indent=1)
