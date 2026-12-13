"""How the places with a story look on a local map (see local/places.py).

Two things make a place read as what it is:

- Its **mood**: the ground around it takes a colour of its own, fading out
  towards the edge of its room. Dead brown grass under the gallows tree, cold
  grey around the graves, ash around the burnt hut. So from afar you see that
  something is different here.
- Its **details**: characters drawn on top of the open ground of the place,
  which change nothing in the game: the dead boughs of the gallows tree and
  the crows in them, the mounds of earth before the grave markers, dark drops
  around the stained stone, embers in the ash.
"""

import numpy as np

from pyreheart.local.local_map import Ground, LocalMap
from pyreheart.local.places import (
    BATTLEFIELD, BONES, BURNT_HUT, CAVE, DOLMEN, DROWNED_CHAPEL, FALLEN_STATUE, GALLOWS, GRAVES, OLD_WELL,
    PLAGUE_PIT, ROOM, STONE_CIRCLE, STRUCK_TREE, TOTEMS,
)  # fmt: skip
from pyreheart.worldgen.noise import derive_seed, hash01

PLACE_MOOD = True  # tint the ground around a place
PLACE_DETAILS = True  # draw the details of a place

# The colour the ground around a place takes, and how much of it at the middle.
MOODS = {
    GALLOWS: ((92, 72, 42), 0.7),  # dead, brown grass
    STONE_CIRCLE: ((62, 72, 70), 0.63),  # cold and grey
    GRAVES: ((62, 62, 56), 0.7),
    BURNT_HUT: ((40, 38, 36), 0.75),  # ash and soot
    CAVE: ((30, 30, 32), 0.56),
    BONES: ((74, 62, 44), 0.49),
    BATTLEFIELD: ((78, 60, 42), 0.56),  # rust in the earth
    DROWNED_CHAPEL: ((30, 56, 58), 0.56),
    TOTEMS: ((66, 46, 58), 0.63),  # something rotten
    PLAGUE_PIT: ((92, 92, 60), 0.56),  # a sick yellow
    FALLEN_STATUE: ((70, 72, 66), 0.42),
    OLD_WELL: ((58, 64, 52), 0.35),
    STRUCK_TREE: ((40, 38, 36), 0.7),
    DOLMEN: ((60, 70, 62), 0.56),
}  # fmt: skip
MOOD_ON_TEXT = 0.5  # the characters of the ground take this share of the mood too

WOOD = (128, 118, 104)  # dead, grey wood
CROW = (24, 22, 26)
EARTH = (104, 84, 58)
STAIN = (110, 40, 34)
EMBER = (196, 92, 40)
SOOT = (70, 64, 58)

# Details drawn on top of the ground of a place, as (east, south, character, colour), from its middle.
DETAILS = {
    GALLOWS: ((-1, -1, "\\", WOOD), (0, -1, "│", WOOD), (1, -1, "┐", WOOD), (-1, -2, "v", CROW), (2, -2, "v", CROW)),
    STONE_CIRCLE: ((0, 1, "·", STAIN), (1, 1, "·", STAIN), (-1, 0, "·", STAIN), (2, -1, "·", STAIN)),
    BURNT_HUT: ((2, -2, "■", SOOT), (-1, 0, "°", EMBER), (1, -1, "·", EMBER)),
    BATTLEFIELD: ((0, -1, "▬", STAIN), (-3, -2, "v", CROW), (3, 1, "v", CROW)),
    STRUCK_TREE: ((-1, -1, "\\", SOOT), (1, -1, "/", SOOT), (0, -1, "│", SOOT)),
    TOTEMS: ((0, 1, "·", STAIN), (-1, -1, "·", STAIN)),
}  # fmt: skip
GRAVE_MOUND = ("▬", EARTH)  # the heaped earth before a grave marker


def paint_places(
    local: LocalMap, characters: np.ndarray, text: np.ndarray, ground_colour: np.ndarray, crisp: np.ndarray
) -> None:
    """Give every place with a story on the map its mood and its details, in place."""
    if not local.places:
        return
    size_x, size_y = local.ground.shape
    open_ground = np.isin(
        local.ground, [Ground.GRASS, Ground.UNDERGROWTH, Ground.PATH, Ground.ASH, Ground.BONES, Ground.LIME]
    )
    for place in local.places:
        room = ROOM[place.kind]
        x0, x1 = max(place.x - room - 2, 0), min(place.x + room + 3, size_x)
        y0, y1 = max(place.y - room - 2, 0), min(place.y + room + 3, size_y)
        if PLACE_MOOD and place.kind in MOODS:
            colour, most = MOODS[place.kind]
            xs, ys = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1), indexing="ij")
            distance = np.hypot(xs - place.x, ys - place.y)
            # Full at the middle, fading out to nothing just past the edge of its room, with a ragged edge.
            ragged = 1.0 + 0.4 * (hash01(derive_seed(local.seed, "mood"), xs, ys) - 0.5)
            share = (most * np.clip(1.0 - distance / ((room + 2) * ragged), 0.0, 1.0) ** 0.7)[..., np.newaxis]
            area = (slice(x0, x1), slice(y0, y1))
            mood = np.array(colour, dtype=float)
            ground_colour[area] = ground_colour[area] * (1.0 - share) + mood * share
            text[area] = text[area] * (1.0 - share * MOOD_ON_TEXT) + mood * 1.6 * share * MOOD_ON_TEXT
        if not PLACE_DETAILS:
            continue
        for dx, dy, character, colour in DETAILS.get(place.kind, ()):
            cx, cy = place.x + dx, place.y + dy
            if 0 <= cx < size_x and 0 <= cy < size_y and open_ground[cx, cy]:
                characters[cx, cy] = ord(character)
                text[cx, cy] = colour
                crisp[cx, cy] = True
        if place.kind == GRAVES:
            for cx in range(x0, x1):
                for cy in range(y0, y1 - 1):
                    if local.ground[cx, cy] == Ground.GRAVE and open_ground[cx, cy + 1]:
                        characters[cx, cy + 1] = ord(GRAVE_MOUND[0])
                        text[cx, cy + 1] = GRAVE_MOUND[1]
                        crisp[cx, cy + 1] = True
