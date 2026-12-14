"""Short words about what lies on a local map, for when the player looks closer.

ASCII can only show so much: a ``¥`` may be a dead tree with a noose in it, a
``≡`` old bones. With the look key (L) the player puts a mark on a cell and
reads what it is, in a sentence or two in the dark tone of the world, and
what it does in the game: whether it blocks the way, hides what lies behind
it, gives cover or slows a step. That last part comes from ``GROUND_RULES``,
so it always tells the truth.
"""

from pyreheart.local.local_map import GROUND_RULES, Ground
from pyreheart.local.places import (
    BATTLEFIELD,
    BONES,
    BURNT_HUT,
    CAVE,
    DOLMEN,
    DROWNED_CHAPEL,
    FALLEN_STATUE,
    GALLOWS,
    GRAVES,
    OLD_WELL,
    PLAGUE_PIT,
    ROOM,
    STONE_CIRCLE,
    STRUCK_TREE,
    TOTEMS,
)
from pyreheart.local.trees import TreeKind

# Every text below fits in four rows of the look panel (see LOOK_ROWS and LOOK_WIDTH in the map screen).
GROUND_WORDS = {
    Ground.GRASS: "Grass, knee high, bent where something passed not long ago.",
    Ground.UNDERGROWTH: "Leaves, needles and moss. Soft underfoot, and it swallows the sound of your steps.",
    Ground.TRUNK: "A tree.",
    Ground.BUSH: "A thick low bush. You can push through it.",
    Ground.LOG: "A tree that fell long ago, rotting from the inside. Too high to step over.",
    Ground.BROOK: "Cold running water, ankle deep. It pulls at your boots.",
    Ground.FLAGSTONE: "Flat stones laid by hands long dead. Weeds push up between them.",
    Ground.WALL: "A wall that still stands, though nobody remembers what it kept in or out.",
    Ground.PILLAR: "A stone pillar. Whatever roof it held is gone.",
    Ground.RUBBLE: "Stones of a wall that fell. Something has dug among them.",
    Ground.CAMPFIRE: "A fire that is kept burning. Someone means to come back to it.",
    Ground.BOULDER: "A rock as high as a man, fallen from the slope above. Good to hide behind.",
    Ground.DROP: "Here the ground falls away to a lower level. No way down.",
    Ground.SHALLOWS: "Still water, knee deep, with a soft bottom. Wading is slow.",
    Ground.DEEP_WATER: "Dark water, too deep to wade. You cannot see the bottom.",
    Ground.STEPPING_STONES: "Flat stones across the water, worn smooth by many feet.",
    Ground.BANK: "Wet mud along the water, full of prints.",
    Ground.REEDS: "Reeds, taller than a man, rustling even without wind.",
    Ground.FERNS: "Ferns, curled and damp, in the shade of the trees.",
    Ground.BRAMBLES: "A tangle of brambles with long thorns. Pushing through tears at your skin.",
    Ground.MOSS: "A thick bed of moss. It keeps every footprint for a while.",
    Ground.HEATHER: "Low, wiry heather that holds on where little else will.",
    Ground.TALL_GRASS: "Grass up to your chest. Anything could lie down in it.",
    Ground.PATH: "A narrow trail, trodden by animals. Or by something else.",
    Ground.DEAD_TREE: "A dead tree, bare and grey. Nothing grows near it.",
    Ground.NOOSE: "A rope still hangs from the dead tree, frayed, the knot still tied.",
    Ground.BONES: "Bones, gnawed clean and cracked for the marrow. Not all of them are animal.",
    Ground.STANDING_STONE: "A standing stone, taller than you, carved with signs worn too far to read.",
    Ground.ALTAR: "A flat stone, stained dark. The stain does not wash away in the rain.",
    Ground.GRAVE: "A low mound of earth. A grave, unmarked.",
    Ground.OPEN_GRAVE: "A grave dug open. From the inside, it seems.",
    Ground.ASH: "Grey ash. Bits of charred wood and bone lie in it.",
    Ground.CHARRED_BEAM: "A charred beam of a roof that burned.",
    Ground.CAVE_MOUTH: "The mouth of a cave. A cold breath comes out of the dark.",
    Ground.RUSTED_BLADE: "Rusted iron in the grass: a blade, a helm, a buckle. Nobody came for them.",
    Ground.BANNER: "A torn banner on a broken pole. Its colours are long gone.",
    Ground.TOTEM: "A pole hung with bones, feathers and teeth. A warning, or an offering.",
    Ground.CAULDRON: "A cold iron cauldron. Something has dried black at the bottom.",
    Ground.LIME: "White lime, spread over something that had to be buried quickly.",
    Ground.STATUE: "A stone figure, fallen on its face. Its name is broken off the plinth.",
    Ground.WELL: "An old well. A stone dropped in makes no sound.",
    Ground.CHARRED_TRUNK: "A tree split by lightning and burnt black inside.",
    Ground.CAPSTONE: "A great flat stone on three others: an old tomb. Older than any name.",
}

TREE_WORDS = {
    TreeKind.OAK: "An oak, broad and gnarled. Its crown hides what is below.",
    TreeKind.OLD_OAK: "An old oak, older than the ruins. Its crown hides what is below.",
    TreeKind.BEECH: "A beech, tall and grey, its crown wide and dark. It hides what is below.",
    TreeKind.BIRCH: "A birch, thin and white. You see through its crown.",
    TreeKind.PINE: "A pine, its crown flat and high. It hides what is below.",
    TreeKind.SPRUCE: "A spruce, dark and dense. It hides what is below.",
    TreeKind.TALL_SPRUCE: "A tall spruce, its top lost against the sky. It hides what is below.",
}

PLACE_WORDS = {
    GALLOWS: "A dead tree that served as a gallows. The crows still come here.",
    STONE_CIRCLE: "A circle of standing stones. The air is still inside it.",
    GRAVES: "Old graves, without names. Someone buried their dead here in a hurry.",
    BURNT_HUT: "What is left of a hut that burned. Nobody rebuilt it.",
    CAVE: "The ground in front of a cave. Something goes in and out here.",
    BONES: "Bones lie scattered here. Whatever eats here lives close by.",
    BATTLEFIELD: "An old battlefield. The grass grows greener here than it should.",
    DROWNED_CHAPEL: "A chapel the water took. Its stones lie under the surface.",
    TOTEMS: "Totems of bone and feathers mark this ground. Someone did not want it crossed.",
    PLAGUE_PIT: "A pit where the dead of a sickness were thrown, and covered with lime.",
    FALLEN_STATUE: "A statue that was pulled down, not one that fell.",
    OLD_WELL: "An old well, far from any house. Who drew water here?",
    STRUCK_TREE: "A tree struck by lightning. The ground around it is still black.",
    DOLMEN: "An old tomb of great stones, from before anyone kept count of years.",
}

MONSTER_WORDS = {
    "Wolf": "A wolf, lean and grey. Where there is one, the pack is not far.",
    "Archer": "An archer in rags. It keeps its distance and waits for a clear shot.",
    "Troll": "A troll, huge and slow. You see its heavy blow coming, if you look.",
    "Shaman": "A shaman, muttering. Break its chant before it ends.",
}

ANIMAL_WORDS = {
    "Deer": "A deer, ears turning. At the first sound the herd is gone.",
    "Boar": "A boar, rooting in the earth. It runs from you now; cornered, it would not.",
    "Hare": "A hare, flat in the grass, ready to bolt.",
    "Fox": "A fox, red and thin, on the trail of something small.",
    "Elk": "An elk, tall as a horse, its antlers like dead branches.",
    "Ibex": "An ibex on the rocks, sure-footed where you would fall.",
    "Lynx": "A lynx, grey and spotted. You see it only because it lets you.",
    "Owl": "An owl in the dark of a tree. Its eyes follow you.",
    "Rat": "A rat, fat on what lies here. It is not afraid of the dead.",
    "Pheasant": "A pheasant, copper and green, pecking in the grass. It sits tight until the last moment.",
}
CARCASS_WORDS = "What a {hunter} left of a {prey}. Flies already, and the crows will come."

NOT_SEEN = "You have not seen what lies there."
REMEMBERED = "(remembered)"
CORPSE = "It will not get up again."
UNDER_A_CROWN = "Below it:"


def what_it_does(ground: Ground) -> str:
    """What a kind of ground does in the game, in a few words: 'Blocks the way. Gives cover.'"""
    rule = GROUND_RULES[ground]
    parts = []
    if not rule.walk:
        parts.append("Blocks the way")
    elif rule.step > 1:
        parts.append("Slow to cross")
    elif rule.step < 1:
        parts.append("Quick to walk")
    if not rule.sight:
        parts.append("Blocks sight")
    if not rule.shot and rule.sight:
        parts.append("Gives cover")
    if ground == Ground.BRAMBLES:
        parts.append("Thorns")
    return ". ".join(parts) + "." if parts else ""


def place_at(places, x: int, y: int):
    """The place with a story whose room holds this cell, or None."""
    for place in places:
        if max(abs(place.x - x), abs(place.y - y)) <= ROOM[place.kind]:
            return place
    return None
