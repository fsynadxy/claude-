import nb, concurrent.futures as cf
P = """Edit this chibi character illustration. Change ONLY the skirt below the orange diamond clasp at the waist; everything above the clasp stays pixel-for-pixel the same.
New skirt:
- remove the beige underskirt panel in the front opening;
- the front of the skirt is closed: several stacked layers of airy, semi-sheer cream ruffle tiers, the same ruffles and dark-brown crayon outlines as the side panels, so the front looks like the rest of the skirt;
- high-low hem: in front the ruffle tiers end just below her knees; at the sides and back they stay long, down to her ankles, exactly as they are now;
- her bare lower legs show below the front hem; the frilly ankle cuffs with bows and the bare feet stay exactly as they are;
- the thin red ribbon hangs down from the waist clasp over the skirt.
IMPORTANT: the waist clasp stays at exactly the same height. The head, hair, hair ornament, face, collar, narrow V neckline, sleeves, hands and arms must not change in size, shape or position. Do not shrink or move the upper body. The character keeps exactly the same overall size and the same position of the feet.
Same art style and colors. Plain pure white background (#FFFFFF), no shadow."""
def run(i):
    r = nb.gen(P, ["raw/base_v0.jpg"], aspect="2:3", size="2K", out=f"raw/base_b{i}.jpg")
    return i, r["usage"].get("cost")
with cf.ThreadPoolExecutor(3) as ex:
    for res in ex.map(run, range(3)): print(res, flush=True)
