"""Short words about what lies on a local map, for when the player looks closer.

ASCII can only show so much: a ``¥`` may be a dead tree with a noose in it, a
``≡`` old bones. With the look key (L) the player puts a mark on a cell and
reads what it is, in a sentence or two in the dark tone of the world, and
what it does in the game: whether it blocks the way, hides what lies behind
it, gives cover or slows a step. That last part comes from ``GROUND_RULES``,
so it always tells the truth.
"""

from pyreheart.local.landscape import JUNGLE_CHARACTERS, MANGROVE_CHARACTERS, SWAMP_CHARACTERS, Character
from pyreheart.local.local_map import GROUND_NAMES, GROUND_RULES, Ground, LocalMap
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
    Ground.PINNACLE: "A pinnacle of grey limestone, sharp as a blade at the top. Nobody sees past it.",
    Ground.PLANK_ROOT: "A root of the kapok, standing out from the trunk like a wall. Good cover.",
    Ground.SUCKING_MUD: "Smooth, wet mud with a sheen on it. It holds on to every foot: three times as slow.",
    Ground.PAPYRUS: "Papyrus, higher than a man. You push through it slowly, and see nothing beyond the next stem.",
    Ground.FLOATING_MAT: "A mat of roots and grass that floats on deep water. It sways, but it carries you.",
    Ground.CYPRESS_KNEES: "Knobs of cypress root sticking up out of the water. Slow to climb through.",
    Ground.TRACKWAY: "Old planks laid over the water, long ago. Quick to walk, but you walk in the open.",
    Ground.TERMITE_MOUND: "A termite mound, higher than a man and hard as stone. Good cover.",
    Ground.MUDFLAT: "Grey mud the tide has just left, shining. Small holes everywhere: crabs.",
    Ground.BREATHING_ROOTS: "Thousands of roots stick up out of the mud like pencils. The trees breathe through them.",
    Ground.SHELL_RIDGE: "A ridge of sand and broken shells. The tide never comes up here.",
    Ground.SALT_CRUST: "A white crust of salt that cracks under your boots. Nothing lives on it.",
    Ground.GLASSWORT: "Glasswort, low and fleshy, red and green: the only thing that grows on the salt.",
    Ground.OYSTER_BAR: "A bar of oyster shells across the creek: the place to cross, while the tide is low.",
    Ground.STILT_ROOTS: "The roots of a red mangrove, arching into the mud like a cage. You see through, not past.",
}

# In the jungle some ground is something else than in a forest (see JUNGLE_GROUND in local_view.py).
JUNGLE_NAMES = {
    Ground.UNDERGROWTH: "Leaf litter",
    Ground.GRASS: "Young growth",
    Ground.BRAMBLES: "Lianas",
    Ground.HEATHER: "Flowers",
    Ground.TALL_GRASS: "Cane",
}
JUNGLE_WORDS = {
    Ground.UNDERGROWTH: "Dead leaves, brown and damp, over roots. Little grows in the twilight under the roof.",
    Ground.GRASS: "Where the sun reaches the floor, everything grows at once.",
    Ground.BRAMBLES: "Lianas and creepers, hanging and tangled. Pushing through takes time.",
    Ground.HEATHER: "Red and orange flowers in the light of a gap. Something buzzes in them.",
    Ground.TALL_GRASS: "Cane higher than a man. You hear it rattle before you see what moves in it.",
}
# In a swamp too (see SWAMP_GROUND in local_view.py). The seats of the forest are kept where they fit.
SWAMP_NAMES = {
    Ground.UNDERGROWTH: "Firm peat",
    Ground.GRASS: "Sedge",
    Ground.BANK: "Mud",
    Ground.HEATHER: "Pitcher plants",
    Ground.MOSS: "Bog moss",
    Ground.FERNS: "Ferns",
}
SWAMP_WORDS = {
    Ground.UNDERGROWTH: "Dark peat, springy underfoot. Firm enough to stand on, for now.",
    Ground.GRASS: "Sedge and coarse grass on a rise above the water. Dry feet, for once.",
    Ground.BANK: "Grey-brown mud at the edge of the water, full of tracks.",
    Ground.HEATHER: "Pitcher plants, red and green, each a cup of water with drowned flies in it.",
    Ground.MOSS: "A mat of bog moss over the water. It gives under you, and holds.",
}
# In a mangrove (see MANGROVE_GROUND in local_view.py).
MANGROVE_NAMES = {
    Ground.UNDERGROWTH: "Mangrove floor",
    Ground.TALL_GRASS: "Cordgrass",
    Ground.LOG: "Driftwood",
    Ground.DEAD_TREE: "Dead mangrove",
}
MANGROVE_WORDS = {
    Ground.UNDERGROWTH: "Dark mud full of roots and fallen leaves. The high tides still come here.",
    Ground.TALL_GRASS: "Cordgrass at the edge of the ridge, stiff and grey-green, up to your waist.",
    Ground.LOG: "A trunk the sea brought in, bleached white. Too high to step over.",
    Ground.DEAD_TREE: "A mangrove the salt killed, silver-grey. Its roots still hold it up.",
}
# Where the river is brown with silt, the ford is a sandbank.
SANDBANKS = frozenset((Character.DEEP_JUNGLE, Character.RIVER_JUNGLE, Character.BROKEN_JUNGLE))
SANDBANK = "Sandbank"
SANDBANK_WORDS = "A bank of pale sand in the brown water: the place to cross."


def ground_name(local: LocalMap, ground: Ground) -> str:
    """The name of a kind of ground on this map: in a jungle some ground has another name."""
    if local.character in SANDBANKS and ground == Ground.STEPPING_STONES:
        return SANDBANK
    if local.character in JUNGLE_CHARACTERS and ground in JUNGLE_NAMES:
        return JUNGLE_NAMES[ground]
    if local.character in SWAMP_CHARACTERS and ground in SWAMP_NAMES:
        return SWAMP_NAMES[ground]
    if local.character in MANGROVE_CHARACTERS and ground in MANGROVE_NAMES:
        return MANGROVE_NAMES[ground]
    return GROUND_NAMES[ground]


def ground_words(local: LocalMap, ground: Ground) -> str:
    """What the player is told about a kind of ground on this map, when they look closer."""
    if local.character in SANDBANKS and ground == Ground.STEPPING_STONES:
        return SANDBANK_WORDS
    if local.character in JUNGLE_CHARACTERS and ground in JUNGLE_WORDS:
        return JUNGLE_WORDS[ground]
    if local.character in SWAMP_CHARACTERS and ground in SWAMP_WORDS:
        return SWAMP_WORDS[ground]
    if local.character in MANGROVE_CHARACTERS and ground in MANGROVE_WORDS:
        return MANGROVE_WORDS[ground]
    return GROUND_WORDS[ground]


TREE_WORDS = {
    TreeKind.OAK: "An oak, broad and gnarled. Its crown hides what is below.",
    TreeKind.OLD_OAK: "An old oak, older than the ruins. Its crown hides what is below.",
    TreeKind.BEECH: "A beech, tall and grey, its crown wide and dark. It hides what is below.",
    TreeKind.BIRCH: "A birch, thin and white. You see through its crown.",
    TreeKind.PINE: "A pine, its crown flat and high. It hides what is below.",
    TreeKind.SPRUCE: "A spruce, dark and dense. It hides what is below.",
    TreeKind.TALL_SPRUCE: "A tall spruce, its top lost against the sky. It hides what is below.",
    TreeKind.IRONWOOD: "An ironwood, dark and closed. Its crown is part of the roof that keeps out the sun.",
    TreeKind.STRANGLER_FIG: "A strangler fig. It grew around another tree until nothing of that tree was left.",
    TreeKind.KAPOK: "A kapok, a giant above the roof. Its roots stand out from the trunk like walls.",
    TreeKind.TREE_FERN: "A tree fern, higher than a man. You see through its fronds.",
    TreeKind.PALM: "A palm, its fronds rattling. You see through them.",
    TreeKind.MORICHE_PALM: "A moriche palm, standing in the water. Where it grows, the ground is drowned.",
    TreeKind.TRUMPET_TREE: "A trumpet tree, thin and pale. It grows fast where an old tree fell.",
    TreeKind.BALD_CYPRESS: "A bald cypress, standing in the water. Grey moss hangs from it like a beard.",
    TreeKind.OLD_BALD_CYPRESS: "An old bald cypress, wide and hollow. Its knees stand around it in the water.",
    TreeKind.WATER_TUPELO: "A water tupelo, its foot swollen like a jar. Its crown hides what is below.",
    TreeKind.SCREW_PINE: "A screw pine on stilt roots, its leaves long and spiked. You see through them.",
    TreeKind.SAGO_PALM: "A sago palm, one of a clump. Where it grows, the ground is never dry.",
    TreeKind.RAFFIA_PALM: "A raffia palm. Its leaves are longer than three men lying end to end.",
    TreeKind.RAMIN: "A ramin, dark and straight. Its crown is part of the roof over the peat.",
    TreeKind.RED_MANGROVE: "A red mangrove on a cage of stilt roots, standing in the tide.",
    TreeKind.OLD_RED_MANGROVE: "An old red mangrove on a wide cage of roots, older than the ruins.",
    TreeKind.GREY_MANGROVE: "A grey mangrove, its leaves white with salt underneath.",
    TreeKind.BUTTONWOOD: "A buttonwood on the dry ridge, low and crooked from the wind off the sea.",
    TreeKind.NIPA_PALM: "A nipa palm: no stem, only long leaves straight up out of the mud.",
    TreeKind.COCONUT_PALM: "A coconut palm, leaning towards the sea.",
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
    "Shrike": "A shrike as high as a man, that cannot fly. Its flock hangs what it kills on thorns.",
    "Knell": "A knell, old and bald, its throat a bell. Break its song before it ends.",
    "Fevered": "One of the lost column, burning with fever. It still knows how to aim.",
    "Swollen": "A swollen giant, dragging an anchor. You see its blow coming, if you look.",
    "Kept": "One of the Kept: a body the peat kept, brown as old leather. They hunt as a pack.",
    "Wick": "A drowned one with a pale flame for a head. It hums. Break its chant before it ends.",
    "Robber": "A robber crab as big as a dog, blue-black and red. They hunt the mud as a pack.",
    "Drummer": "A crab with one giant claw, drumming on the roots. Break its drumming before it ends.",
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
    "Tapir": "A tapir, heavy and dark, its snout feeling the air. It goes to the water when it is scared.",
    "Peccary": "A peccary of a herd. You smell them before you see them.",
    "Agouti": "An agouti, small and quick, gnawing at a fallen fruit.",
    "Ocelot": "An ocelot, spotted like the light under the leaves.",
    "Jaguar": "A jaguar. It has seen you long before you saw it.",
    "Caiman": "A caiman on the bank, still as a log, its eyes half shut.",
    "Howler monkey": "A howler monkey in the crown. If it roars, the whole jungle knows where you are.",
    "Macaw": "A macaw, red as blood against the green.",
    "Sitatunga": "A sitatunga, a shy antelope with long splayed hooves made for the mud.",
    "Hippo": "A hippo, half under water, ears flicking. It grunts and sinks away when you come close.",
    "Shoebill": "A shoebill, grey and still as a post, its bill like a clog. It waits for a fish.",
    "Heron": "A heron, grey and patient, one foot raised. It lifts off slowly when you come.",
    "Otter": "An otter, sleek and quick. It slips into the water without a sound.",
    "Crocodile": "A crocodile on the bank, longer than two men. It watches you with one eye.",
    "Turtle": "A turtle sunning on a log. It drops into the water at the first sound.",
    "Water snake": "A water snake, olive and thick, swimming with its head just above the weed.",
    "Scarlet ibis": "Scarlet ibises, red as blood, probing the mud with their curved bills.",
    "Proboscis monkey": "A proboscis monkey in the crown, with a long drooping nose and a pot belly.",
    "Flying fox": "A flying fox hanging upside down in the crown, wrapped in its wings.",
    "Sea cow": "A sea cow, grey and slow, grazing the weed at the edge of the water.",
}
CARCASS_WORDS = "What a {hunter} left of a {prey}. Flies already, and the crows will come."

NOT_SEEN = "You have not seen what lies there."
REMEMBERED = "(remembered)"
CORPSE = "It will not get up again."
UNDER_A_CROWN = "Below it:"


# Duckweed lies over still water in a swamp: from afar it hides how deep the water is.
DUCKWEED = "Duckweed"
DUCKWEED_NAMES = {Ground.SHALLOWS: "Duckweed, shallow", Ground.DEEP_WATER: "Duckweed, deep"}
DUCKWEED_WORDS = "A green carpet on still water. From here you cannot tell how deep it is under it."
DUCKWEED_KNOWN_WORDS = {
    Ground.SHALLOWS: "Duckweed on knee-deep water. You can wade here.",
    Ground.DEEP_WATER: "Duckweed on deep water: a darker hole in the carpet. Nobody wades here.",
}
DUCKWEED_DOES = "Shallow or deep: come closer."


def duckweed_name(ground: Ground, known: bool) -> str:
    """The name of water under duckweed: whether it is shallow or deep shows only when the player knows it."""
    return DUCKWEED_NAMES.get(ground, DUCKWEED) if known else DUCKWEED


def duckweed_words(ground: Ground, known: bool) -> str:
    return DUCKWEED_KNOWN_WORDS.get(ground, DUCKWEED_WORDS) if known else DUCKWEED_WORDS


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
