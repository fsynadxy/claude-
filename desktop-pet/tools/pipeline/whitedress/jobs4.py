"""Prompts for Claudette's second, more refined set, drawn from the author's new base picture (run with ../claurie/gen.py).
Actions, grids and face edits are the same as in jobs2.py; only the character description and a few poses change."""
import importlib.util, os
_s = importlib.util.spec_from_file_location("jobs2", os.path.join(os.path.dirname(os.path.abspath(__file__)), "jobs2.py"))
_j = importlib.util.module_from_spec(_s); _s.loader.exec_module(_j)
grid_spec, EDITS, ACTIONS = _j.grid_spec, _j.EDITS, dict(_j.ACTIONS)

LOCK = """[Character reference] Follow the uploaded character image strictly: same character, same design, same art style. Do not change any details.
- Chibi girl, about 3 heads tall. Very long, fluffy, wavy orange hair falling past her knees; long side-swept bangs with strands between her eyes.
- Sleepy half-lidded amber-orange eyes, two tiny beauty marks under the eye on the image-left side, soft pink blush with tiny hatch lines, small calm mouth, deadpan expression.
- Hair ornament on her left side (image right when she faces front): a large orange daisy-like flower with a cream centre over a black ribbon bow, with strings of round cream beads and cream tassels hanging from it. No earring.
- Outfit: an elegant cream-white layered frilly dress. High ruffled collar tied with a small red ribbon bow with a round red bead; the bodice has a smooth plain cream teardrop-shaped panel framed by ruffles; a red sash belt with an orange-and-cream diamond-shaped clasp at the waist and two long thin red ribbons hanging from it over the skirt; puffy long sleeves gathered at the upper arm and at the wrist with small red beads and red bows, ending in wide ruffled cuffs; a skirt of many stacked cream ruffle tiers, CLOSED in front, with a high-low hem: knee length in front and down to the calves at the sides and back; bare lower legs; frilly cream ankle cuffs with red beads and dark-brown-and-red bows; barefoot.
- The skirt is always closed in front and always covers her thighs. Modest, wholesome, child-friendly mascot drawing.
- Art style: hand-drawn crayon / colored-pencil texture, thick grainy dark-brown outlines that fully enclose every shape, soft watercolor-like flat colors with almost no hard shading; warm limited palette (orange, cream, red, black, dark brown). The cream fabric is clearly warmer than the pure white background."""

OUTFIT = " Her outfit, head size and body proportions are exactly those of the reference in every frame."
ACTIONS = {k: v[:6] + (v[6] + OUTFIT,) for k, v in ACTIONS.items()}

def pose(name, text, refs=None):
    c, r, n, aspect, anchor, extra, _ = ACTIONS[name]
    ACTIONS[name] = (c, r, n, aspect, anchor, extra if refs is None else refs, text + OUTFIT)

pose("bored", "Bored, crouching on her feet, body turned slightly toward the image-left in a three-quarter view, so her whole figure is only about two thirds as tall as when standing. Knees together, the ruffled skirt draped smoothly over her knees and pooling on the floor around her, covering her legs so only her bare toes peek out. She rests her cheek on one hand with that elbow on her knee, the other arm lying across her lap; a blank look, even sleepier than usual. Do not draw any marks or circles on the floor.", ["turnaround"])
pose("climb4", "Climbing up a vertical wall that is on her LEFT, pure side view: she faces left toward the wall, we see her left side and the big flower. She has exactly two arms and two legs: two hands and two bare feet, nothing else. Both bare soles press flat against the wall at different heights; the ruffled skirt wraps over her bent knees and hangs down behind her as a simple layered ruffle edge, covering her thighs completely; nothing that looks like another foot or a round lump may appear under the hem. Both hands grip the wall at different heights. Her long hair hangs down behind her; serious, slightly strained expression. 4-frame climbing cycle: 1 reaching: body stretched long, one hand high above her head, the other at chest height, one foot high, the other leg stretched down; 2 pulling up: body compact, both hands at about face height, knees drawn up; 3 reaching with the OTHER arm: the arm nearest to the viewer, drawn in front of her face and hair, is now the one stretched high above her head, the far arm is low, and the leg nearest to the viewer is the high one; 4 pulling up: body compact again. Do not draw the wall, a pole or any vertical line.")
pose("walk8", "Smooth 8-frame walk cycle in pure side profile facing LEFT, exactly like the side view of the turnaround sheet (we see her left side and the big flower). Arms relaxed at her sides. BOTH lower legs, BOTH frilly ankle cuffs and BOTH bare feet are clearly visible in EVERY frame, and at least one foot is always flat or on its toes on the ground line; she is never in the air. The front hem of the skirt stays above the middle of her shins. Frames: 1 contact: front foot reaching forward with the heel touching down, back foot behind on its toes; 2 down: weight on the flat front foot, knee slightly bent, back foot just lifting; 3 passing: standing on one flat foot, the other foot lifted beside the standing ankle; 4 up: standing on the toes of the same foot, the other leg swinging forward in front of it; 5 contact with the OTHER foot forward; 6 down; 7 passing; 8 up, with the legs swapped. The ruffled skirt sways with each step, her long hair and the red ribbons drift behind her, default sleepy half-lidded expression.")

SIZE = {"3:2": "1536x1024 landscape", "2:3": "1024x1536 portrait"}

def build(name):
    """(prompt, reference files, output size)"""
    name = name.split("@")[0]
    if name in EDITS:
        return EDITS[name], ["ref.png"], SIZE["2:3"]
    c, r, n, aspect, anchor, extra, action = ACTIONS[name]
    prompt = LOCK + "\n\n[Content] " + action + "\n\n" + grid_spec(c, r, n, anchor)
    if extra:
        prompt = prompt.replace("[Character reference] Follow the uploaded character image strictly",
                                "[Character reference] The first uploaded image is the main reference and the second is a turnaround sheet of the same character; follow them strictly")
    return prompt, ["ref.png"] + [f"raw/{e}.png" for e in extra], SIZE[aspect]
