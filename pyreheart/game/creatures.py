"""The creatures on a local map: the player and the monsters.

A *kind* of creature is what all wolves share: their name, their letter,
how long a step takes them and how far they see. A *creature* is one wolf:
where it stands, how fast it is right now and what it is up to.

How long an action takes depends on two things: the action itself (its
cost in ticks at normal speed, see timeline.py) and the speed of the
creature. There are three speeds, each a percentage: moving, attacking and
casting. At 100 an action takes its normal time, at 200 half of it, at 50
twice as long. Spells that hasten or slow, and later items, change these
percentages; nothing else has to know about them.

Every creature has *life*. A blow takes some of it away; a creature without
life is dead. What is left of a dead monster is a *corpse*: it stays where
the monster fell.

Some monsters have a *heavy blow*: a blow that is seen coming. The monster
raises its weapon first, and the blow lands a while later on the cells it
was aimed at, whoever stands there by then. Until it lands it is a *raised
blow*: the ground it will land on warns the player. Wolves live in a
*pack*: they keep together, and what one of them finds, they all come for.

A creature with a *shot* hits from afar: the player with a crossbow, an
archer with a bow. After every shot the weapon has to be made ready again,
and that takes longer than the shot itself.

The player can throw a *ball of fire*. It bursts where it lands, on
everyone around that place, and leaves the ground there burning for a
while: a *fire*. Whoever is in the blast, or stands on burning ground, is
*alight*: the fire takes a little life from them every beat, and goes on
doing so for a few beats after they are out of it.

With a *sweep* the player swings the sword all the way round: it hits
everyone who stands next to them. Whoever it hits *bleeds* for a while: a
little life is lost every beat, wherever they go.

A shaman knows *spells*. A spell makes creatures faster or slower for a
while. It does not work at once: the shaman has to *chant* it first, and
that takes a few beats. Everyone can see a chant, and it can be broken:
when the shaman loses life while it chants, the chant is lost.
"""

from dataclasses import dataclass, field, replace
from enum import Enum

from pyreheart.game.timeline import TICKS_PER_BEAT


class Speed(Enum):
    """The three things a creature can be fast or slow at."""

    MOVE = "move"
    ATTACK = "attack"
    CAST = "cast"


class Mood(Enum):
    """What a monster is up to."""

    WANDERING = "wanders"  # it has not seen the player, or lost them
    HUNTING = "hunts you"  # it sees the player and comes for them
    SEARCHING = "searches"  # it lost sight of the player and goes where it last saw them


@dataclass(frozen=True)
class HeavyBlow:
    """A blow that is seen coming: first the weapon goes up, a while later the blow lands."""

    weapon: str  # what is raised: "The troll raises its club."
    blow: str  # what it is called when it lands: "The troll smashes you."
    wind_up_ticks: int  # how long the weapon is up before the blow lands
    recover_ticks: int  # how long the monster needs after the blow before it acts again
    damage: tuple[int, int]  # how much life it takes: at least, at most


@dataclass(frozen=True)
class Shot:
    """A weapon that hits from afar. After every shot it has to be made ready again."""

    weapon: str  # "crossbow", "bow"
    shoot_ticks: int  # how long a shot takes
    reload_ticks: int  # how long it takes to make the weapon ready again
    damage: tuple[int, int]  # how much life a shot takes: at least, at most
    reach: int  # how many cells far it carries
    reloads: str  # what making it ready is called: "The archer nocks an arrow."


@dataclass(frozen=True)
class Fireball:
    """A ball of fire to throw. It bursts where it lands and leaves the ground there burning."""

    cast_ticks: int  # how long throwing it takes
    recover_ticks: int  # how long after a throw the next one can be thrown
    damage: tuple[int, int]  # how much life the blast takes from everyone in it: at least, at most
    reach: int  # how many cells far it can be thrown
    burns_ticks: int  # how long the ground goes on burning


@dataclass(frozen=True)
class Sweep:
    """A blow that goes all the way round: it hits everyone next to whoever makes it, and they bleed."""

    ticks: int  # how long it takes
    damage: tuple[int, int]  # how much life it takes from each one it hits: at least, at most
    bleeds_for: int  # how many beats whoever is hit goes on bleeding


@dataclass(frozen=True)
class Potions:
    """The healing potions someone carries when they set out."""

    carried: int  # how many
    heals: int  # how much life one gives back
    ticks: int  # how long drinking one takes


@dataclass(frozen=True)
class Spell:
    """A spell that makes creatures faster or slower for a while. It has to be chanted first."""

    name: str  # what it is called: "haste", "slow"
    state: str  # what whoever is under it is called: "Hasted", "Slowed"
    chant_ticks: int  # how long the chant takes before the spell works
    lasts_ticks: int  # how long it works
    speed: int  # how fast whoever is under it does everything, in percent of normal
    reach: int  # how many cells from the caster it carries
    on_its_pack: bool  # True: it works on the pack of the caster. False: on the player.


# Whoever bleeds loses this much life every beat.
BLEED_TAKES = 1
# The eight cells around a creature in the order a sweep passes them: from the north, with the clock.
AROUND = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))


# Whoever is alight loses this much life every beat: for as long as they
# stand on burning ground ...
BURN_TAKES = 2
# ... and for this many beats after the fire last touched them.
BURNS_FOR = 2


@dataclass(frozen=True)
class Kind:
    """What all creatures of one kind have in common."""

    name: str
    letter: str
    colour: tuple[int, int, int]
    step_ticks: int  # how long one step takes at normal speed; 100 is the player's step
    sight: int = 0  # how many cells far it sees in full daylight
    night_sight: int = 0  # ... and in the darkest night
    life: int = 1  # how much life it has when it is unhurt
    # Its blow from close by: what it is called ("The wolf bites you."), how
    # long it takes at normal speed, and how much life it takes: at least, at most.
    blow: str = "hits"
    blow_ticks: int = TICKS_PER_BEAT
    damage: tuple[int, int] = (1, 1)
    # The blow that is seen coming, for a kind that has one: it then strikes with nothing else.
    heavy_blow: HeavyBlow | None = None
    # The weapon it shoots with, for a kind that has one. A monster with one keeps its distance.
    shot: Shot | None = None
    # What is told when it calls its pack: "The wolf howls. Its pack comes."
    call: str = "calls for help."
    # The ball of fire it can throw, for a kind that can.
    fireball: Fireball | None = None
    # The blow all the way round it can make, for a kind that can.
    sweep: Sweep | None = None
    # The spells it can chant, for a kind that can: the one it likes best first.
    spells: tuple[Spell, ...] = ()
    # The healing potions it sets out with, for a kind that carries them.
    potions: Potions | None = None


# These numbers are a first guess. They are tuned later, with test bots,
# when all monsters are there and the game can be played.
# The player strikes with a sword: two blows fell a wolf, five or six a troll.
# The crossbow hits harder than the sword and from afar, but a shot and a
# reload together take two beats: from close by the sword does more.
# The ball of fire takes less from each, but from everyone around the place
# where it bursts, and they burn on: it is for a pack that stands together.
# Its blast and its fire do not tell friend from foe.
# The sweep takes half as long again as a blow and hits less hard, but it
# hits everyone around the player and leaves them bleeding: against one
# monster a plain blow does more, against two or more the sweep does.
# Three potions are all the healing there is: each gives half of a whole
# life back, and drinking one takes a beat in which the monsters go on.
PLAYER = Kind(
    "You", "@", (255, 255, 255), step_ticks=TICKS_PER_BEAT, life=40, blow="hit", damage=(6, 9),
    shot=Shot("crossbow", shoot_ticks=50, reload_ticks=150, damage=(8, 12), reach=12, reloads="reload your crossbow"),
    fireball=Fireball(cast_ticks=150, recover_ticks=800, damage=(3, 5), reach=8, burns_ticks=400),
    sweep=Sweep(ticks=150, damage=(4, 6), bleeds_for=4),
    potions=Potions(carried=3, heals=20, ticks=TICKS_PER_BEAT),
)  # fmt: skip
# A wolf is fast and sees well in the dark; its bite is quick and light.
# One wolf is no danger. A pack of three around the player is.
WOLF = Kind(
    "Wolf", "w", (214, 222, 238), step_ticks=60, sight=18, night_sight=14,
    life=12, blow="bites", blow_ticks=80, damage=(1, 3), call="howls. Its pack comes.",
)  # fmt: skip
# A troll is slow and half blind at night; it takes a lot. Its club comes
# down two beats after it went up, and takes a third of the player's life.
TROLL = Kind(
    "Troll", "T", (226, 186, 120), step_ticks=150, sight=14, night_sight=7,
    life=40, blow="hits", blow_ticks=150, damage=(4, 7),
    heavy_blow=HeavyBlow("club", "smashes", wind_up_ticks=200, recover_ticks=100, damage=(12, 16)),
    call="roars. Its camp stirs.",
)  # fmt: skip


# An archer is no match for a sword, so it keeps its distance. An arrow
# takes less life than the troll's club, but it comes from afar.
ARCHER = Kind(
    "Archer", "a", (188, 216, 128), step_ticks=TICKS_PER_BEAT, sight=16, night_sight=8,
    life=14, call="shouts for help.",
    shot=Shot("bow", shoot_ticks=100, reload_ticks=150, damage=(3, 6), reach=12, reloads="nocks an arrow"),
)  # fmt: skip


# A shaman does not fight: it stands behind its wolves and chants. Its
# first spell makes its pack half as fast again; its second makes the
# player take half as long again over everything. A chant takes three
# beats, and any life the shaman loses in that time breaks it.
HASTE = Spell("haste", "Hasted", chant_ticks=300, lasts_ticks=600, speed=150, reach=10, on_its_pack=True)
SLOW = Spell("slow", "Slowed", chant_ticks=300, lasts_ticks=500, speed=67, reach=10, on_its_pack=False)
SHAMAN = Kind(
    "Shaman", "s", (226, 150, 240), step_ticks=110, sight=16, night_sight=10,
    life=16, blow="strikes", damage=(1, 2), call="calls its wolves.", spells=(HASTE, SLOW),
)  # fmt: skip
# When its chant is broken, a shaman needs this long to collect itself.
CHANT_BROKEN_TICKS = TICKS_PER_BEAT

# In the jungle the four do the same, in another skin and under another name.
# A shrike (a butcherbird) as high as a man, that cannot fly: it hunts in a
# flock and hangs what it kills on the thorns.
SHRIKE = replace(WOLF, name="Shrike", letter="s", colour=(206, 190, 168), blow="tears at", call="calls its flock.")
# An old, bald bird with a throat like a bell: its song is the chant.
KNELL = replace(SHAMAN, name="Knell", letter="k", colour=(170, 220, 200), blow="pecks", call="tolls for its flock.")
# A marksman of the lost inland column of the expedition, mad with fever.
FEVERED = replace(
    ARCHER, name="Fevered", letter="f", colour=(220, 206, 120), call="shrieks for help.",
    shot=replace(ARCHER.shot, weapon="musket", reloads="rams a ball home"),
)  # fmt: skip
# A giant, swollen with water, that drags a ship's anchor on a chain.
SWOLLEN = replace(
    TROLL, name="Swollen", letter="S", colour=(186, 176, 160), call="bellows for its camp.",
    heavy_blow=replace(TROLL.heavy_blow, weapon="anchor"),
)  # fmt: skip
JUNGLE_SKINS = {WOLF: SHRIKE, SHAMAN: KNELL, ARCHER: FEVERED, TROLL: SWOLLEN}
# In the swamp the wolves and the shaman wear a skin of their own (Niels chose 9B); the
# Fevered and the Swollen are the same as in the jungle. Who the Kept were, the lore leaves open.
# The Kept: dead the peat preserved, brown as leather, that hunt together as a pack.
KEPT = replace(WOLF, name="Kept", letter="k", colour=(150, 110, 74), blow="claws", call="rasps. Its pack comes.")
# A drowned one with a pale flame for a head: its chant hums like gas in the reeds. Wisps give it away at night.
WICK = replace(SHAMAN, name="Wick", letter="w", colour=(190, 255, 226), blow="burns", call="flares for its pack.")
SWAMP_SKINS = {WOLF: KEPT, SHAMAN: WICK, ARCHER: FEVERED, TROLL: SWOLLEN}
# In the mangrove crabs take the place of the birds of the jungle (Niels chose 8B).
# A robber crab as big as a dog, that hunts the mud in packs. Called Robber: "robber crab" is too long a message.
ROBBER_CRAB = replace(WOLF, name="Robber", letter="r", colour=(196, 84, 56), blow="pinches", call="clacks for its pack.")
# A crab with one giant claw that it drums on the roots: the drumming is the chant.
DRUMMER = replace(SHAMAN, name="Drummer", letter="D", colour=(214, 150, 92), blow="claws", call="drums for its pack.")
MANGROVE_SKINS = {WOLF: ROBBER_CRAB, SHAMAN: DRUMMER, ARCHER: FEVERED, TROLL: SWOLLEN}


def _normal_speeds() -> dict[Speed, int]:
    return {speed: 100 for speed in Speed}


@dataclass(eq=False)
class Creature:
    """One creature on the local map. Two creatures are never "equal": each is itself."""

    kind: Kind
    x: int
    y: int
    # How fast it moves, attacks and casts, in percent of normal.
    speed: dict[Speed, int] = field(default_factory=_normal_speeds)
    # How much life it has left. Left out, it is unhurt: as much as its kind has.
    life: int | None = None

    # --- what goes on in the head of a monster (see minds.py) ---
    mood: Mood = Mood.WANDERING
    last_seen: tuple[int, int] | None = None  # where it last saw the player
    path: list[tuple[int, int]] = field(default_factory=list)  # the cells it means to walk
    # The pack it lives in: every member, itself too, the leader first. None for a loner.
    pack: list["Creature"] | None = field(default=None, repr=False)
    # The place it keeps to while it has not seen the player, for one that has such a place: its camp.
    home: tuple[int, int] | None = None
    # Its weapon for shooting is ready. After a shot it is not, until it is made ready again.
    loaded: bool = True
    # An archer that has just shot stepped back from the player already (see minds.py).
    stepped_back: bool = False
    # How many more beats the fire takes life from it. 0 when it is not alight.
    burning: int = 0
    # The tick of the timeline from which it can throw its next ball of fire.
    fireball_ready_at: int = 0
    # How many more beats it bleeds. 0 when it does not bleed.
    bleeding: int = 0
    # The spells it is under, each with the tick of the timeline at which it wears off.
    under: dict[Spell, int] = field(default_factory=dict, repr=False)
    # How many healing potions it has left. Left out: as many as its kind sets out with.
    potions: int | None = None

    def __post_init__(self) -> None:
        if self.life is None:
            self.life = self.kind.life
        if self.potions is None:
            self.potions = self.kind.potions.carried if self.kind.potions else 0

    @property
    def is_player(self) -> bool:
        return self.kind is PLAYER

    @property
    def is_alive(self) -> bool:
        return self.life > 0

    @property
    def place(self) -> tuple[int, int]:
        return self.x, self.y

    def ticks_for(self, ticks_at_normal_speed: int, speed: Speed) -> int:
        """How long an action takes this creature: its normal cost, at the creature's speed."""
        return max(1, round(ticks_at_normal_speed * 100 / self.speed[speed]))

    @property
    def step_ticks(self) -> int:
        """How long one step takes this creature right now."""
        return self.ticks_for(self.kind.step_ticks, Speed.MOVE)

    @property
    def blow_ticks(self) -> int:
        """How long one blow from close by takes this creature right now."""
        return self.ticks_for(self.kind.blow_ticks, Speed.ATTACK)

    def sight_in(self, daylight: float) -> float:
        """How many cells far this creature sees in this much daylight (0.0 night to 1.0 day)."""
        daylight = min(max(daylight, 0.0), 1.0)
        return self.kind.night_sight + (self.kind.sight - self.kind.night_sight) * daylight**2

    def next_to(self, x: int, y: int) -> bool:
        """True when (x, y) is one of the eight cells around this creature."""
        return max(abs(self.x - x), abs(self.y - y)) == 1

    @property
    def pack_mates(self) -> list["Creature"]:
        """The others of its pack that are alive."""
        return [mate for mate in self.pack or [] if mate is not self and mate.is_alive]

    @property
    def leader(self) -> "Creature":
        """The one its pack follows: the first of the pack that is alive. A loner leads itself."""
        return next((mate for mate in self.pack or [] if mate.is_alive), self)


def form_pack(members: list[Creature]) -> None:
    """Make these creatures one pack. The first of them leads."""
    for member in members:
        member.pack = members


@dataclass(frozen=True)
class Corpse:
    """What is left of a dead monster: it lies where the monster fell."""

    kind: Kind
    x: int
    y: int
    burnt: bool = False  # it died by fire: what is left of it is ash

    @property
    def place(self) -> tuple[int, int]:
        return self.x, self.y


# The eight cells around a cell, in the order of a walk around it.
_RING = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))


def cells_of_blow(from_place: tuple[int, int], at_place: tuple[int, int]) -> tuple[tuple[int, int], ...]:
    """The cells a heavy blow comes down on: the cell it is aimed at and the two beside it.

    All three lie next to whoever strikes, as an arc in front of them. The
    cell aimed at is the first.
    """
    from_x, from_y = from_place
    aim = _RING.index((at_place[0] - from_x, at_place[1] - from_y))
    return tuple((from_x + _RING[(aim + turn) % 8][0], from_y + _RING[(aim + turn) % 8][1]) for turn in (0, -1, 1))


@dataclass(eq=False)
class RaisedBlow:
    """A heavy blow on its way: the weapon is up, and at a fixed moment it comes down.

    It is a *happening* on the timeline (see timeline.py): when its moment
    comes, the game lets it land on its cells.
    """

    attacker: Creature
    heavy: HeavyBlow
    cells: tuple[tuple[int, int], ...]  # where it comes down; the cell it was aimed at first

    def __call__(self, game: object) -> None:
        game.heavy_blow_lands(self)


@dataclass(eq=False)
class Chant:
    """A spell that is being chanted: at a fixed moment the chant is done, and the spell works.

    Like a raised blow it is a happening on the timeline. Unlike a raised
    blow it can be broken before its moment comes.
    """

    caster: Creature
    spell: Spell
    began_at: int  # the tick of the timeline at which the chant began
    done_at: int  # ... and the tick at which it is done

    def __call__(self, game: object) -> None:
        game.chant_is_done(self)

    def part_done(self, now: int) -> float:
        """How far the chant is at this tick: from 0.0 when it began to 1.0 when it is done."""
        return min(max((now - self.began_at) / max(1, self.done_at - self.began_at), 0.0), 1.0)


@dataclass(eq=False)
class WearsOff:
    """The moment a spell on a creature wears off: a happening on the timeline."""

    creature: Creature
    spell: Spell

    def __call__(self, game: object) -> None:
        game.spell_wears_off(self)


def cells_of_blast(centre: tuple[int, int]) -> tuple[tuple[int, int], ...]:
    """The cells a ball of fire bursts on: the cell where it lands, then the eight around it."""
    x, y = centre
    return (centre, *((x + step_x, y + step_y) for step_x, step_y in _RING))


@dataclass(eq=False)
class Fire:
    """Ground that burns where a ball of fire burst. Whoever stands on it is alight."""

    centre: tuple[int, int]  # where the ball burst
    cells: tuple[tuple[int, int], ...]  # the cells that burn
    out_at: int  # the tick of the timeline at which it has burnt out
