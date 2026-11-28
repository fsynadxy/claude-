import nb, sys, concurrent.futures as cf
KEEP = """Keep EVERYTHING else exactly as in the original: the character, face, expression, hair, hair ornament, earrings, pose, arm and hand positions, the airy see-through frilly outer layers, the puffy translucent ruffled sleeves, the collar with the small red ribbon bow, the red ribbon lacing and the orange diamond clasp at the waist, the long tiered ruffled skirt that splits open in front, the frilly ankle cuffs with bows, bare feet, crayon line texture, colors and composition.
SIZE: do not shrink or move anything. The head, shoulders, sleeves, upper body width, waist position and the whole silhouette must stay exactly the same size and in exactly the same place as in the original."""
CHANGES = """Change only the front of the dress:
1. Upper body: keep a V-shaped opening from the collar ribbon down to the waist clasp, but bring its left and right edges closer together so it becomes a narrow V, roughly one third as wide as in the original. Inside the V show only a thin strip of a flat, slender chest with a faint hint of the collarbones and breastbone - no breast curves, no cleavage lines, completely flat.
2. Below the waist clasp: an opaque cream-white slip continues down to just above the knees, so the open front of the skirt shows soft fabric instead of skin. Below the knees her lower legs are bare and visible between the skirt panels.
3. The bodice and the skirt must join naturally at the waist clasp as one continuous dress, with the upper and lower body properly aligned and in proportion."""
TAIL = "Remove the small floating orange marks and the little flower in the background. Plain pure white background (#FFFFFF), no shadow."
def run(i):
    if i == 2:
        p = ("Edit the FIRST uploaded image (the original). The second uploaded image only shows the desired narrower neckline; do not copy its smaller upper body.\n"
             + KEEP + "\n" + CHANGES + "\n" + TAIL)
        refs = ["work/user_base.png", "work/user_narrowv.png"]
    else:
        p = "Edit this chibi character illustration.\n" + KEEP + "\n" + CHANGES + "\n" + TAIL
        refs = ["work/user_base.png"]
    r = nb.gen(p, refs, aspect="2:3", size="2K", out=f"raw/base_v{i}.jpg")
    return i, r["usage"].get("cost")
with cf.ThreadPoolExecutor(3) as ex:
    for res in ex.map(run, range(3)): print(res, flush=True)
