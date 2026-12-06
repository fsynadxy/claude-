"""Shared layout of the town, used by tools/gen_textures.py (to paint the
ground texture) and by blender/build_town.py (to build the 3D diorama).

Coordinates are Blender's: X = east, Y = north, Z = up, metres.
(In Godot after glTF import: X = east, -Z = north, Y = up.)
"""
import math

PX_PER_M = 32                       # texel density of every texture
MAP_X0, MAP_X1 = -40.0, 40.0        # painted ground area
MAP_Y0, MAP_Y1 = -30.0, 24.0
PLAY_X = (-23.5, 23.5)              # walkable bounds
PLAY_Y = (-24.0, 22.5)

TERRACE_Y = 11.0                    # retaining wall line, terrace is north of it
TERRACE_H = 1.5
STAIRS = dict(x0=-1.7, x1=1.7, steps=6)
STAIR_RUN = 0.42
STAIRS_Y0 = TERRACE_Y - STAIRS["steps"] * STAIR_RUN

PLAZA = (0.0, 2.5, 6.0)             # cx, cy, radius
FOUNTAIN = (0.0, 2.5)
TREE = (0.0, 17.5)                  # the old festival tree
TREE_CIRCLE = 4.0

WATER_Z = -0.32
BED_Z = -0.75
STREAM_HALF = 1.5                   # water half width
BANK_HALF = 2.7                     # where the bank slope meets the grass


def stream_y(x):
    return -9.5 + 1.6 * math.sin(0.16 * x + 0.3) + 0.7 * math.sin(0.43 * x + 1.2)


BRIDGE_X = (-1.6, 1.6)

# polylines: (points, half width, kind)  kind: cobble | dirt
ROADS = [
    ([(0, -27), (0, -3.2)], 1.6, "cobble"),                       # main street
    ([(0, -16.0), (-6.5, -16.2)], 1.0, "dirt"),                    # to the farm gate
    ([(0, -18.6), (11.4, -18.6), (11.4, -17.2)], 1.0, "dirt"),     # to the farmhouse
    ([(-5.2, 1.0), (-12.0, 1.0), (-12.0, 3.6)], 0.9, "dirt"),      # to house W1
    ([(-3.5, -2.0), (-9.4, -4.7)], 0.9, "dirt"),                   # to house W2
    ([(5.4, 1.2), (11.2, 1.2), (11.2, 3.4)], 0.9, "dirt"),         # to the inn
    ([(3.4, -2.2), (8.3, -4.3), (10.4, -4.3)], 0.9, "dirt"),       # to house E2 / well
    ([(0, 11.0), (0, TREE[1] - TREE_CIRCLE + 0.3)], 1.3, "cobble"),
    ([(-2.4, 14.6), (-9.0, 15.6), (-12.4, 16.2)], 0.9, "dirt"),     # to the windmill
    ([(2.4, 14.6), (9.0, 15.6), (12.4, 16.0)], 0.9, "dirt"),        # to the chapel
]

FARM = dict(x0=-17.5, x1=-7.5, y0=-20.5, y1=-14.8)               # pumpkin patch

# houses: centre, size (x, y), wall height, roof material, door x offset
HOUSES = [
    dict(name="HouseW1", x=-13.0, y=6.2, w=6.0, d=4.6, h=4.2, roof="roof_red", door=1.0, floors=2),
    dict(name="HouseW2", x=-10.6, y=-3.2, w=5.0, d=3.8, h=2.7, roof="roof_slate", door=1.2, floors=1),
    dict(name="Inn", x=12.2, y=6.0, w=7.0, d=5.0, h=4.4, roof="roof_red", door=-1.0, floors=2),
    dict(name="HouseE2", x=11.4, y=-2.2, w=5.0, d=3.8, h=2.7, roof="roof_brown", door=-1.0, floors=1),
    dict(name="Farmhouse", x=12.0, y=-15.0, w=5.6, d=4.2, h=2.9, roof="roof_brown", door=-0.6, floors=1),
]

WINDMILL = (-14.0, 18.2)
CHAPEL = (14.0, 18.4)
WELL = (6.4, -3.0)
STALL = (-4.0, 6.0)

LAMPS = [(2.3, -20.0), (-2.3, -13.6), (2.3, -4.4), (-2.3, -4.4),
         (-4.9, -1.2), (4.9, -1.2), (-4.9, 6.4), (4.9, 6.4),
         (-2.3, 12.6), (2.3, 12.6)]

TREES = [  # (x, y, scale, leaf texture)
    (-20.5, -4.0, 1.1, "leaves_orange"), (-21.0, 8.0, 1.2, "leaves_red"),
    (20.6, -5.0, 1.15, "leaves_gold"), (21.0, 7.5, 1.1, "leaves_orange"),
    (-20.0, 19.5, 1.25, "leaves_gold"), (-7.5, 21.0, 1.0, "leaves_red"),
    (7.2, 21.5, 1.05, "leaves_orange"), (20.0, 19.0, 1.2, "leaves_red"),
    (-20.5, -18.0, 1.0, "leaves_gold"), (20.5, -19.5, 1.1, "leaves_orange"),
    (-17.5, 0.8, 0.85, "leaves_gold"), (17.6, 0.6, 0.9, "leaves_red"),
    (-6.4, -21.5, 0.9, "leaves_orange"), (6.2, -22.6, 0.95, "leaves_gold"),
    (-6.8, 12.6, 0.75, "leaves_orange"), (6.8, 12.8, 0.75, "leaves_gold"),
]

FLOWERS = [  # collectible flower charms
    (-14.6, -17.2), (17.2, -17.8), (-4.6, -13.4), (-17.6, 3.2),
    (8.2, -4.9), (17.4, 3.8), (-17.4, 14.6), (17.6, 14.2),
]

SIGNS = [
    dict(x=2.6, y=-21.6, id="welcome"),
    dict(x=-2.6, y=-5.2, id="crossroads"),
    dict(x=2.6, y=8.2, id="hill"),
]

PLAYER_START = (0.0, -22.6)
