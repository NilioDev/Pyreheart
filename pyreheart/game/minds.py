"""What goes on in the head of a monster: what it does when its turn comes.

For now a monster knows three moods:

- **Wandering.** It has not seen the player. It strolls to a spot nearby,
  rests there for a few beats and picks another spot.
- **Hunting.** It sees the player and comes for them, by the shortest way,
  as fast as it can. Next to the player it strikes, blow after blow. A
  monster with a heavy blow raises its weapon there: the blow lands later.
- **Searching.** It lost sight of the player and walks to where it last saw
  them. If the player is not there either, it gives up and wanders again.

A wandering monster that sees the player is startled for half a beat
before it comes: whoever sees the other first has a head start. A searching
monster that finds the player again is not: it was after them already.

A pack keeps together. Its leader wanders where it likes and the others
pick their spots near the leader. What one of them finds, it calls the
others to (see ``Game.monster_noticed``).

Those of a camp keep to their camp: they stroll around its fire, and walk
back there when they have lost the player.

A monster with a weapon to shoot with hunts from afar. With a line of fire
to the player it shoots; without one it goes where it has one. Another
monster in the way is no free line either: it does not shoot its friends
in the back. After every shot it has to make its weapon ready again, and
before it does, it steps back once when the player has come close.

A monster that knows spells stays out of the fight and chants. It chants a
spell whenever one is of use: for its pack when a pack mate that is after
the player is not under it, at the player when they are within reach and
not under it. While it chants it does nothing else. With nothing to chant
it keeps out of the player's way: it steps back once when they come close,
and strikes only when they stand next to it.

No monster walks into a fire. A hunter goes around it, or waits at its
edge when there is no way around. Whoever stands in a fire gets out: a
hunter by the shortest way to the player, an archer away from them.

``take_turn`` does one action and returns how many ticks it took. The
timeline (see timeline.py) then knows when the monster is next.
"""

from typing import TYPE_CHECKING

import numpy as np

from pyreheart.game.creatures import Creature, Mood, Speed, Spell
from pyreheart.game.timeline import TICKS_PER_BEAT
from pyreheart.local.sight import line_of_sight

if TYPE_CHECKING:
    from pyreheart.game.game import Game

NO_WAY = np.iinfo(np.int32).max  # in ``Game.steps_to_hero``: no way to the player from here

NOTICE_TICKS = 50  # how long a monster is startled when it first sees the player
STROLL = 2  # a wandering monster takes this many times longer over a step
REST_BEATS = (2, 5)  # how long it rests between two strolls: at least, at most
WANDER_REACH = 8  # how many cells away it picks its next spot, at most
PACK_WANDERS_WITHIN = 3  # ... and how many cells from where its leader is going, in a pack
HOME_WANDERS_WITHIN = 3  # ... and how many cells from its home, for one that has a home
KEEPS_AWAY = 3  # an archer that has shot steps back once when the player is closer than this
GIVE_UP_TICKS = 150  # how long it looks around where it lost the player

# The eight cells around a cell, straight ones first: of two equally good
# steps a monster takes the first, so it does not zigzag without need.
AROUND = ((0, -1), (1, 0), (0, 1), (-1, 0), (-1, -1), (1, -1), (1, 1), (-1, 1))


def take_turn(game: "Game", monster: Creature) -> int:
    """Let a monster do one thing. Returns how many ticks that takes it."""
    hero = game.hero
    if sees(game, monster, hero):
        monster.last_seen = hero.place
        was = monster.mood
        monster.mood = Mood.HUNTING
        monster.path = []
        if was is Mood.WANDERING:
            game.monster_noticed(monster)
            return NOTICE_TICKS
        return _hunt(game, monster)  # also when it was searching: it has found them again

    if monster.mood is Mood.HUNTING:
        # The player slipped out of sight: go and look where they were.
        monster.mood = Mood.SEARCHING
        monster.path = game.way_between(monster.place, monster.last_seen)
    if monster.mood is Mood.SEARCHING:
        if _walk_on(game, monster):
            return monster.step_ticks
        monster.mood = Mood.WANDERING
        monster.path = []
        game.monster_gave_up(monster)
        return GIVE_UP_TICKS
    return _wander(game, monster)


def sees(game: "Game", monster: Creature, other: Creature) -> bool:
    """True when the monster sees the other creature: close enough for the light, and nothing in between."""
    distance = np.hypot(other.x - monster.x, other.y - monster.y)
    if distance > monster.sight_in(game.daylight_here):
        return False
    return line_of_sight(game.local, monster.place, other.place)


def _hunt(game: "Game", monster: Creature) -> int:
    """Strike the player from close by, or take one step towards them, around the other monsters if need be."""
    hero = game.hero
    if monster.kind.spells:
        return _hunt_with_spells(game, monster)
    if monster.kind.shot is not None:
        return _hunt_from_afar(game, monster)
    if monster.next_to(hero.x, hero.y):
        if monster.kind.heavy_blow is not None:
            return game.raise_blow(monster, hero.place)
        game.blow(monster, hero)
        return monster.blow_ticks
    step = _towards_the_player(game, monster)
    if step is not None:
        monster.x, monster.y = step
    return monster.step_ticks


def _towards_the_player(game: "Game", monster: Creature) -> tuple[int, int] | None:
    """The next step of the shortest way to the player, if there is one.

    Around the monsters that stand next to the player already: so a pack
    ends up all around the player, not in a row behind the first. Where
    there is no way around them, it walks up behind them. And around
    ground that burns, unless the monster stands in the fire itself.
    """
    in_a_fire = game.burns_at(monster.place)
    steps = game.steps_to_hero(through_fire=in_a_fire)
    if steps[monster.place] == NO_WAY:
        steps = game.steps_to_hero(through_the_ring=True, through_fire=in_a_fire)
    return _downhill(game, monster, steps)


def _hunt_from_afar(game: "Game", monster: Creature) -> int:
    """Shoot the player, make the weapon ready again, or go where there is a line of fire."""
    hero, shot = game.hero, monster.kind.shot
    if game.burns_at(monster.place):
        # Out of the fire first, away from the player. In the middle of it every cell around burns: then through it.
        step = _away_from(game, monster, hero.place) or _away_from(game, monster, hero.place, through_fire=True)
        if step is not None:
            monster.x, monster.y = step
            return monster.step_ticks
    if not monster.loaded:
        close = max(abs(hero.x - monster.x), abs(hero.y - monster.y)) < KEEPS_AWAY
        step = _away_from(game, monster, hero.place) if close and not monster.stepped_back else None
        if step is not None:
            monster.x, monster.y = step
            monster.stepped_back = True
            return monster.step_ticks
        monster.loaded, monster.stepped_back = True, False
        game.reloaded(monster)
        return monster.ticks_for(shot.reload_ticks, Speed.ATTACK)
    if _clear_shot(game, monster, monster.place):
        game.shoot(monster, hero.place)
        return monster.ticks_for(shot.shoot_ticks, Speed.ATTACK)
    step = _to_a_line_of_fire(game, monster) or _towards_the_player(game, monster)
    if step is not None:
        monster.x, monster.y = step
    return monster.step_ticks


def _hunt_with_spells(game: "Game", monster: Creature) -> int:
    """Chant a spell when one is of use. Else keep out of the player's way, or strike them when they are close."""
    hero = game.hero
    if game.burns_at(monster.place):
        # Out of the fire first, as an archer does.
        step = _away_from(game, monster, hero.place) or _away_from(game, monster, hero.place, through_fire=True)
        if step is not None:
            monster.x, monster.y = step
            return monster.step_ticks
    spell = _spell_of_use(game, monster)
    if spell is not None:
        monster.stepped_back = False
        return game.chant(monster, spell)
    close = max(abs(hero.x - monster.x), abs(hero.y - monster.y)) < KEEPS_AWAY
    step = _away_from(game, monster, hero.place) if close and not monster.stepped_back else None
    if step is not None:
        monster.x, monster.y = step
        monster.stepped_back = True
        return monster.step_ticks
    if monster.next_to(hero.x, hero.y):
        game.blow(monster, hero)
        return monster.blow_ticks
    if np.hypot(hero.x - monster.x, hero.y - monster.y) > min(spell.reach for spell in monster.kind.spells):
        # Too far off for its spells: closer.
        step = _towards_the_player(game, monster)
        if step is not None:
            monster.x, monster.y = step
    return monster.step_ticks  # it stands and watches


def _spell_of_use(game: "Game", monster: Creature) -> Spell | None:
    """The spell this monster does well to chant now: the first of its spells that would change something."""
    hero = game.hero

    def within(other: Creature, spell: Spell) -> bool:
        return bool(np.hypot(other.x - monster.x, other.y - monster.y) <= spell.reach)

    for spell in monster.kind.spells:
        if spell.on_its_pack:
            mates = [mate for mate in monster.pack_mates if mate.mood is not Mood.WANDERING and within(mate, spell)]
            if any(spell not in mate.under for mate in mates):
                return spell
        elif spell not in hero.under and within(hero, spell):
            return spell
    return None


def _free_cells_around(game: "Game", monster: Creature, through_fire: bool = False) -> list[tuple[int, int]]:
    """The cells around the monster it can step to: nobody stands there, and the ground does not burn."""
    cells = [(monster.x + step_x, monster.y + step_y) for step_x, step_y in AROUND]
    cells = [
        cell for cell in cells
        if game.local.can_stand(*cell) and game.creature_at(*cell) is None
        and not game.local.squeezes(monster.x, monster.y, *cell)
    ]  # fmt: skip
    return cells if through_fire else [cell for cell in cells if not game.burns_at(cell)]


def _away_from(
    game: "Game", monster: Creature, place: tuple[int, int], through_fire: bool = False
) -> tuple[int, int] | None:
    """The free cell around the monster that is furthest from a place.

    None when no free cell is further from it than the monster is now.
    A monster that stands in a fire takes any cell that does not burn.
    """
    def far(cell: tuple[int, int]) -> float:
        return float(np.hypot(cell[0] - place[0], cell[1] - place[1]))

    cells = _free_cells_around(game, monster, through_fire)
    best = max(cells, key=far, default=None)
    if best is None:
        return None
    gets_out = game.burns_at(monster.place) and not game.burns_at(best)
    return best if gets_out or far(best) > far(monster.place) else None


def _to_a_line_of_fire(game: "Game", monster: Creature) -> tuple[int, int] | None:
    """A free cell around the monster from which it can shoot the player: the one furthest from the player."""
    hero = game.hero
    cells = [cell for cell in _free_cells_around(game, monster) if _clear_shot(game, monster, cell)]
    return max(cells, key=lambda cell: float(np.hypot(cell[0] - hero.x, cell[1] - hero.y)), default=None)


def _clear_shot(game: "Game", monster: Creature, from_place: tuple[int, int]) -> bool:
    """True when the monster can shoot the player from this place: a line of fire, with no other monster on it.

    A shot hits the first creature on its way. A monster does not shoot
    its friends in the back: it goes where its line is free.
    """
    line = game.line_of_fire(monster.kind.shot, from_place, game.hero.place)
    if line is None:
        return False
    return all(game.creature_at(*cell) in (None, monster) for cell in line[:-1])


def _downhill(game: "Game", monster: Creature, steps: np.ndarray) -> tuple[int, int] | None:
    """The free cell around the monster from which the way to the player is shortest.

    ``steps`` tells for every cell how far it is to the player (see
    ``Game.steps_to_hero``). None when no free cell is closer than the
    monster is now.
    """
    best, closest = None, int(steps[monster.x, monster.y])
    for x, y in _free_cells_around(game, monster, through_fire=True):
        # ``steps`` knows about the fire already: on a map that leads around it, burning ground has no way.
        if int(steps[x, y]) < closest:
            best, closest = (x, y), int(steps[x, y])
    return best


def _wander(game: "Game", monster: Creature) -> int:
    """Stroll along the way to a spot nearby; having arrived, rest and pick the next spot."""
    if monster.path and _walk_on(game, monster):
        return monster.step_ticks * STROLL
    monster.path = game.way_between(monster.place, _somewhere_near(game, monster))
    rest = int(game.dice.integers(REST_BEATS[0], REST_BEATS[1] + 1))
    return rest * TICKS_PER_BEAT


def _walk_on(game: "Game", monster: Creature) -> bool:
    """Take the next step of the monster's path. False when there is none, or someone is in the way."""
    if not monster.path:
        return False
    if game.burns_at(monster.path[0]) and not game.burns_at(monster.place):
        # A fire came to lie on its way: around it, or wait where it is until the fire is out.
        around = game.way_between(monster.place, monster.path[-1])
        if not around:
            return True
        monster.path = around
    x, y = monster.path[0]
    if game.creature_at(x, y) is not None:
        return False
    monster.path.pop(0)
    monster.x, monster.y = x, y
    return True


def _somewhere_near(game: "Game", monster: Creature) -> tuple[int, int]:
    """Pick a cell near the monster that it can stand on (or else the cell it is on).

    A monster with a home picks a cell near its home: it strolls around
    its camp, and walks back there when it has lost the player. A monster
    that follows a leader picks a cell near where its leader is going.
    """
    leader = monster.leader
    around, reach = monster.place, WANDER_REACH
    if monster.home is not None:
        around, reach = monster.home, HOME_WANDERS_WITHIN
    elif leader is not monster:
        around, reach = (leader.path[-1] if leader.path else leader.place), PACK_WANDERS_WITHIN
    for _ in range(8):
        step_x, step_y = (int(step) for step in game.dice.integers(-reach, reach + 1, 2))
        x, y = around[0] + step_x, around[1] + step_y
        if game.local.can_stand(x, y):
            return x, y
    return monster.place
