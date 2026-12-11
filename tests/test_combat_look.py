"""The look of a fight: what a blow and a death show on the screen, moment by moment."""

import numpy as np
import tcod.console
import tcod.event

from pyreheart.game.creatures import AROUND, HASTE, PLAYER, SHAMAN, SLOW, TROLL, WOLF, Creature, Mood
from pyreheart.game.creatures import cells_of_blast
from pyreheart.game.events import (
    ArrivedOnLocalMap,
    Bled,
    BlowLanded,
    Burned,
    ChantBroken,
    EventBus,
    FireballBurst,
    HeavyBlowLanded,
    PotionDrunk,
    SpellWoreOff,
    SpellWorked,
    SweepMade,
)
from pyreheart.local import Ground, LocalMap
from pyreheart.render.combat_look import (
    ARROW_SPEED,
    ASH_FALLS,
    BURNS_UP,
    CAMPFIRE_LIGHT,
    DROPS_AFTER,
    NUMBER_HEALED,
    POTION_SECONDS,
    POTION_SPREADS,
    ECHO_SECONDS,
    FOOTPRINT_SECONDS,
    HASTE_BREATHES,
    SLOW_PULSES,
    STUTTER,
    FIRE_DIES,
    FIREBALL_SPEED,
    GLOW_SECONDS,
    HEARTBEAT,
    SINKS_AFTER,
    SOOT,
    STEEL,
    SWEEP_STEP,
    WOOD,
    Canvas,
    CombatLook,
    blood,
    stroke,
)
from pyreheart.ui.map_screen import GLOW_OFF, MAP_AREA, NUMBERS_ON, MapScreen
from pyreheart.ui.panels import new_console

GROUND = (40, 60, 30)
GRASS = (90, 130, 70)


def field(width=40, height=20) -> LocalMap:
    ground = np.zeros((width, height), dtype=np.int8)
    return LocalMap(
        region_x=33, region_y=73, seed=1, biome=0, ground=ground,
        variety=np.zeros(ground.shape, dtype=np.float32), arrival=(10, 10), ruin=(0, 0, 0, 0),
        trees=[], canopy=np.full(ground.shape, -1, dtype=np.int16),
    )  # fmt: skip


class Stage:
    """A look with a clock of its own, and a plain piece of ground to paint on."""

    def __init__(self) -> None:
        self.now = 0.0
        self.look = CombatLook(lambda: self.now)
        self.events = EventBus()
        self.look.listen_to(self.events)
        self.local = field()
        self.figures: set[tuple[int, int]] = set()
        # The heavy blows on their way: the cells, the actions left, where whoever raised it stands.
        self.warnings: list[tuple] = []
        # The fires that burn (the cell in the middle, the cells), and where whoever is alight stands.
        self.fires: list[tuple] = []
        self.alight: list[tuple[int, int]] = []
        self.bleeding: list[tuple[int, int]] = []  # where whoever bleeds stands
        self.campfires: list[tuple[int, int]] = []  # where the campfires of the map burn
        # The chants that go on: where the caster stands, the spell, how far the chant is, the actions left.
        self.chants: list[tuple] = []
        # Whoever is under a spell: the creature, the spell, the beats it still works.
        self.spelled: list[tuple] = []

    def blow(self, attacker: Creature, target: Creature, damage=5, killed=False, shot=False, sweep=False) -> None:
        self.figures = {attacker.place} | (set() if killed else {target.place})
        self.events.publish(BlowLanded(attacker, target, attacker.place, target.place, damage, killed, shot, sweep))

    def at(self, seconds: float) -> tcod.console.Console:
        """The piece of map as it looks this many seconds after the clock started."""
        self.now = seconds
        console = tcod.console.Console(40, 20, order="F")
        console.rgb["ch"] = ord(".")
        console.rgb["fg"][..., :3] = GRASS
        console.rgb["bg"][..., :3] = GROUND
        self.look.paint_stains(console, self.local, (10, 10), 0, 0, 0, 0, 40, 20)
        visible = np.ones((40, 20), dtype=bool)
        canvas = Canvas(console, visible, self.figures, 0, 0, 0, 0, 40, 20)
        self.look.paint_fires(canvas, self.fires, self.alight, self.campfires)
        self.look.paint_bleeding(canvas, self.bleeding)
        self.look.paint_warnings(canvas, self.warnings)
        self.look.paint_chants(canvas, self.chants)
        self.look.paint_spelled(canvas, self.spelled)
        self.look.paint(canvas)
        self.look.paint_glow(console, 0, 0, 40, 20)
        return console


def character(console, x, y) -> str:
    return chr(console.rgb["ch"][x, y])


def text(console, x, y) -> tuple:
    return tuple(int(part) for part in console.rgb["fg"][x, y, :3])


def ground(console, x, y) -> tuple:
    return tuple(int(part) for part in console.rgb["bg"][x, y, :3])


def redder(colour, than=GROUND) -> bool:
    return colour[0] - colour[1] > than[0] - than[1] + 20


def test_the_sword_draws_an_arc_and_whoever_is_hit_flashes():
    stage = Stage()
    hero, troll = Creature(PLAYER, 10, 10), Creature(TROLL, 11, 10)
    stage.blow(hero, troll)
    # The arc: first the cell north-east of the player, then the one south-east.
    first = stage.at(0.02)
    assert character(first, 11, 9) == stroke(1, 1) and text(first, 11, 9) == tuple(int(part) for part in STEEL)
    assert character(stage.at(0.12), 11, 11) == stroke(1, -1)
    # The troll flashes white on red, and then red that fades.
    flash = stage.at(0.06)
    assert text(flash, 11, 10) == (255, 255, 255) and redder(ground(flash, 11, 10))
    assert redder(text(stage.at(0.2), 11, 10), than=GRASS)
    # After a second nothing is left of it but two drops of blood behind the troll.
    after = stage.at(1.0)
    assert (character(after, 12, 10), character(after, 13, 11)) == ("'", ",")
    assert (text(after, 11, 10), ground(after, 11, 10)) == (GRASS, GROUND)
    changed = {(x, y) for x in range(40) for y in range(20) if character(after, x, y) != "."}
    assert changed == {(12, 10), (13, 11)}


def test_the_flash_follows_whoever_was_hit():
    stage = Stage()
    wolf, hero = Creature(WOLF, 9, 10), Creature(PLAYER, 10, 10)
    stage.blow(wolf, hero)
    hero.x = 11  # the player walks on at once
    walked = stage.at(0.06)
    assert text(walked, 11, 10) == (255, 255, 255) and text(walked, 10, 10) == GRASS
    # A monster has no sword: its blow draws no arc.
    assert {character(stage.at(0.02), x, y) for x in (9, 10, 11) for y in (9, 11)} == {"."}


def test_a_monster_dies_in_pieces_a_pool_and_a_last_breath():
    stage = Stage()
    hero, wolf = Creature(PLAYER, 10, 10), Creature(WOLF, 11, 10)
    stage.blow(hero, wolf, killed=True)
    # It flashes white, turns red, and only then does its corpse lie there.
    assert (character(stage.at(0.05), 11, 10), text(stage.at(0.05), 11, 10)) == ("w", (255, 255, 255))
    assert character(stage.at(0.2), 11, 10) == "w" and redder(text(stage.at(0.2), 11, 10), than=GRASS)
    assert stage.look.still_falling() == {(11, 10)}
    stage.at(0.35)
    assert stage.look.still_falling() == set()
    # Three pieces fly off, away from the blow, and stay where they land.
    assert character(stage.at(0.12), 12, 9) == ","  # in flight: one cell on, to the left of the blow
    landed = stage.at(1.0)
    assert (character(landed, 13, 9), character(landed, 14, 10), character(landed, 13, 11)) == (",", "'", ".")
    # The pool spreads from under the corpse: there first, further on later.
    early = stage.at(0.4)
    assert redder(ground(early, 11, 10)) and ground(early, 13, 10) == GROUND
    assert redder(ground(stage.at(1.5), 13, 10))
    # The last breath rises above the body, three cells high.
    assert [character(stage.at(moment), 11, 9 - step) for step, moment in enumerate((0.6, 1.0, 1.4))] == ["°", "˚", "˙"]
    assert character(stage.at(2.0), 11, 7) == "."


def test_a_red_glow_creeps_in_from_the_edge_when_the_player_is_hurt():
    stage = Stage()
    wolf, hero = Creature(WOLF, 9, 10), Creature(PLAYER, 10, 10)
    stage.blow(wolf, hero)
    hurt = stage.at(0.15)
    assert redder(ground(hurt, 0, 0)) and redder(ground(hurt, 39, 10))
    assert ground(hurt, 20, 8) == GROUND  # only along the edge
    assert ground(stage.at(GLOW_SECONDS + 0.1), 0, 0) == GROUND  # and only for a moment
    # A blow of the player on a monster gives no glow; neither does a blow with the glow switched off.
    other = Stage()
    other.blow(hero, wolf)
    assert ground(other.at(0.15), 0, 0) == GROUND
    off = Stage()
    off.look.glow = False
    off.blow(wolf, hero)
    assert ground(off.at(0.15), 0, 0) == GROUND


def numbered(damage: int, *others: tuple[int, int]) -> Stage:
    """The player hits a troll for this much, with the numbers switched on."""
    stage = Stage()
    stage.look.numbers = True
    stage.blow(Creature(PLAYER, 10, 10), Creature(TROLL, 11, 10), damage=damage)
    stage.figures.update(others)
    return stage


def test_a_number_shows_only_when_numbers_are_switched_on():
    stage = Stage()
    stage.blow(Creature(PLAYER, 10, 10), Creature(TROLL, 11, 10), damage=7)
    assert all(character(stage.at(0.2), 11, row) == "." for row in range(5, 10))
    assert character(numbered(7).at(0.2), 11, 9) == "7"


def test_a_number_rises_a_cell_at_a_time_fades_and_is_gone():
    stage = numbered(7)
    rows = {round(seconds, 2): [row for row in range(4, 10) if character(stage.at(seconds), 11, row) == "7"]
            for seconds in (0.04, 0.1, 0.2, 0.32, 0.4, 0.54, 0.6, 0.76, 0.9, 1.0)}  # fmt: skip
    assert rows == {0.04: [], 0.1: [9], 0.2: [9], 0.32: [8], 0.4: [8], 0.54: [7], 0.6: [7], 0.76: [6], 0.9: [6], 1.0: []}
    stage = numbered(7)  # what is over is forgotten: look again from the start
    bright, faded = text(stage.at(0.6), 11, 7), text(stage.at(0.9), 11, 6)
    assert bright == (255, 255, 255) and faded[0] < 150


def test_a_number_of_two_digits_rises_whole():
    stage = numbered(12)
    assert character(stage.at(0.1), 11, 9) + character(stage.at(0.1), 12, 9) == "12"
    assert character(stage.at(0.6), 11, 7) + character(stage.at(0.6), 12, 7) == "12"


def test_a_number_rises_beside_whoever_stands_above_and_hides_nobody():
    # A wolf stands right above the troll: the number climbs one column to the east.
    stage = numbered(7, (11, 9))
    assert character(stage.at(0.1), 12, 9) == "7" and character(stage.at(0.1), 11, 9) == "."
    # It keeps to that column, and passes behind whoever steps into its way.
    stage.figures.add((12, 8))
    assert character(stage.at(0.32), 12, 8) == "." and character(stage.at(0.32), 11, 8) == "."
    assert character(stage.at(0.54), 12, 7) == "7"
    # With both ways taken it rises on the other side.
    assert character(numbered(7, (11, 9), (12, 7)).at(0.1), 10, 9) == "7"


def test_a_second_number_on_the_same_place_follows_the_first():
    stage = numbered(7)
    stage.blow(Creature(PLAYER, 10, 10), Creature(TROLL, 11, 10), damage=9)
    assert character(stage.at(0.1), 11, 9) == "7"
    shown = stage.at(0.32)
    assert character(shown, 11, 8) == "7" and character(shown, 11, 9) == "9"
    shown = stage.at(0.54)
    assert character(shown, 11, 7) == "7" and character(shown, 11, 8) == "9"


def test_numbers_of_two_who_hit_each_other_do_not_read_as_one_number():
    # The player hits the troll for 8 and is hit for 6 in the same moment: never "68" on one row.
    stage = numbered(8)
    hero, troll = Creature(PLAYER, 10, 10), Creature(TROLL, 11, 10)
    stage.blow(troll, hero, damage=6)
    shown = stage.at(0.1)
    assert character(shown, 11, 9) == "8" and character(shown, 10, 9) == "."
    for seconds, row in ((0.32, 8), (0.54, 7), (0.76, 6)):
        shown = stage.at(seconds)
        assert character(shown, 11, row) == "8" and character(shown, 10, row) == "."
        assert character(shown, 10, row + 1) == "6"
    # Far apart, or on another row, nobody waits.
    stage = numbered(8)
    stage.blow(Creature(WOLF, 20, 10), Creature(TROLL, 21, 10), damage=3)
    stage.blow(Creature(WOLF, 11, 12), Creature(TROLL, 11, 13), damage=4)
    shown = stage.at(0.1)
    assert character(shown, 11, 9) == "8" and character(shown, 21, 9) == "3"
    assert character(shown, 12, 12) == "4"  # beside the wolf that stands above the place


def test_an_arrow_flies_and_whoever_is_hit_flashes_when_it_arrives():
    stage = Stage()
    hero, troll = Creature(PLAYER, 10, 10), Creature(TROLL, 20, 10)
    stage.blow(hero, troll, shot=True)
    flight = 10 / ARROW_SPEED
    # In flight: a white point, a shaft of wood behind it, and nothing on the troll yet.
    flying = stage.at(0.1)
    head = 10 + 1 + int(0.1 * ARROW_SPEED)
    assert character(flying, head, 10) == "►" and text(flying, head, 10) == (255, 255, 255)
    assert character(flying, head - 1, 10) == "─" and text(flying, head - 1, 10) == tuple(int(part) for part in WOOD)
    assert text(flying, 20, 10) == GRASS and ground(flying, 20, 10) == GROUND
    # A shot is no blow of the sword: no arc around the player.
    assert {character(stage.at(0.02), 11, y) for y in (9, 11)} == {"."}
    # It arrives: the troll flashes, and the arrow is gone.
    flash = stage.at(flight + 0.06)
    assert text(flash, 20, 10) == (255, 255, 255) and redder(ground(flash, 20, 10))
    assert {character(flash, x, 10) for x in range(11, 20)} == {"."}
    # The drops of blood land behind the troll, away from where the arrow came from.
    assert character(stage.at(flight + 1.0), 21, 10) == "'"


def test_an_arrow_points_the_way_it_flies():
    for target, head in (((2, 10), "◄"), ((10, 2), "▲"), ((10, 18), "▼"), ((18, 12), "►")):
        stage = Stage()
        stage.blow(Creature(WOLF, 10, 10), Creature(PLAYER, *target), shot=True)
        shown = stage.at(0.05)
        assert head in {character(shown, x, y) for x in range(40) for y in range(20)}


def test_a_monster_killed_by_a_shot_stands_until_the_arrow_arrives():
    stage = Stage()
    hero, wolf = Creature(PLAYER, 10, 10), Creature(WOLF, 20, 10)
    stage.blow(hero, wolf, killed=True, shot=True)
    flight = 10 / ARROW_SPEED
    # By the rules it is dead already, but on the screen it stands there as it did while the arrow flies.
    flying = stage.at(0.1)
    assert character(flying, 20, 10) == "w" and text(flying, 20, 10) == WOLF.colour
    assert stage.look.still_falling() == {(20, 10)}
    # Then it dies as any monster does.
    assert text(stage.at(flight + 0.05), 20, 10) == (255, 255, 255)
    stage.at(flight + 0.35)
    assert stage.look.still_falling() == set()


def fiery(colour) -> bool:
    """True for a colour of fire: a lot of red, less green, little blue."""
    return colour[0] > 150 and colour[0] > colour[1] > colour[2]


def thrown(stage: Stage, *struck: Creature, killed: bool = False) -> tuple:
    """The player at (10, 10) throws a ball of fire that bursts at (16, 10), on whoever is given."""
    hero = Creature(PLAYER, 10, 10)
    cells = cells_of_blast((16, 10))
    stage.figures = {hero.place} | {creature.place for creature in struck if not killed}
    stage.events.publish(FireballBurst(hero, hero.place, (16, 10), cells, cells))
    for creature in struck:
        stage.events.publish(Burned(creature, creature.place, 6, killed, blast=True))
    stage.fires = [((16, 10), cells)]
    return cells


def test_a_ball_of_fire_flies_bursts_and_leaves_the_ground_burning():
    stage = Stage()
    cells = thrown(stage)
    flight = 6 / FIREBALL_SPEED
    # In flight: a bright point, hot air behind it, and nothing where it will land yet.
    flying = stage.at(0.1)
    head = 10 + 1 + int(0.1 * FIREBALL_SPEED)
    assert character(flying, head, 10) == "●" and fiery(ground(flying, head - 1, 10))
    assert ground(flying, 16, 10) == GROUND and ground(flying, 17, 11) == GROUND
    # It lands: the blast is a front of strokes around the middle, on ground as bright as fire gets.
    burst = stage.at(flight + 0.09)
    assert character(burst, 17, 10) == "─" and character(burst, 16, 9) == "│" and character(burst, 17, 11) == "\\"
    assert all(fiery(ground(burst, x, y)) for x, y in cells)
    assert ground(burst, 18, 10) == GROUND  # and not a cell further
    # Then the ground burns: every cell in the colours of fire, flames on some of them, moving.
    looks = [stage.at(flight + 2.0 + part / 10) for part in range(20)]
    assert all(redder(ground(look, x, y)) for look in looks for x, y in cells)
    flames = {character(look, x, y) for look in looks for x, y in cells}
    assert {"▲", "^"} <= flames and len({look.rgb["bg"].tobytes() for look in looks}) > 10
    # The fire goes out: the flames die down, and the ground stays black where it burnt.
    stage.fires = []
    stage.at(flight + 5.0)
    out = stage.at(flight + 5.0 + FIRE_DIES + 0.1)
    for x, y in cells:
        assert character(out, x, y) == "." and sum(ground(out, x, y)) < sum(GROUND)
    assert [stain.colour for stain in stage.look.stains] == [SOOT] * 9


def test_a_fire_and_a_ball_in_flight_give_light():
    stage = Stage()
    thrown(stage)
    flight = 6 / FIREBALL_SPEED
    stage.now = 0.1
    (x, y, reach, strength), = stage.look.lights(stage.fires, [])
    assert (x, y) == (10 + 1 + int(0.1 * FIREBALL_SPEED), 10) and reach > 3 and 0 < strength <= 1
    # The blast is a flash of light; then the fire burns steadily, flickering a little.
    stage.now = flight + 0.05
    assert max(strength for *_, strength in stage.look.lights(stage.fires, [])) == 1.0
    strengths = set()
    for part in range(20):
        stage.now = flight + 2.0 + part / 10
        (x, y, reach, strength), = stage.look.lights(stage.fires, [])
        assert (x, y) == (16, 10) and reach > 5 and 0.6 < strength <= 1
        strengths.add(round(strength, 3))
    assert len(strengths) > 5
    # Whoever is alight carries a small light. A fire that is out gives none.
    assert len(stage.look.lights(stage.fires, [(20, 12)])) == 2
    stage.fires = []
    stage.now += 0.01
    stage.look.lights(stage.fires, [])
    stage.now += FIRE_DIES + 0.1
    assert stage.look.lights(stage.fires, []) == []


def test_whoever_the_blast_strikes_stands_there_until_the_ball_lands_and_flashes_in_fire():
    stage = Stage()
    troll = Creature(TROLL, 16, 10)
    thrown(stage, troll)
    flight = 6 / FIREBALL_SPEED
    # By the rules it was struck already and walked on. On the screen it stands where the ball will find it.
    troll.x = 14
    stage.figures = {(10, 10)}
    assert stage.look.held() == {troll: (16, 10)}
    flying = stage.at(0.1)
    assert character(flying, 16, 10) == "T" and text(flying, 16, 10) == TROLL.colour
    # The ball lands: nobody is held any longer, and the troll flashes where it is now, in the colours of fire.
    stage.now = flight + 0.06
    assert stage.look.held() == {}
    stage.figures = {(10, 10), troll.place}
    flash = stage.at(flight + 0.06)
    assert text(flash, 14, 10) == (255, 255, 255) and fiery(ground(flash, 14, 10))


def test_whoever_is_alight_flickers_with_a_flame_over_their_head():
    stage = Stage()
    stage.figures, stage.alight = {(20, 12)}, [(20, 12)]
    looks = [stage.at(part / 10) for part in range(10)]
    assert all(fiery(text(look, 20, 12)) and redder(ground(look, 20, 12)) for look in looks)
    assert {character(look, 20, 11) for look in looks} == {"^", "'"}
    assert len({text(look, 20, 12) for look in looks}) > 3


def test_a_monster_that_dies_by_fire_burns_bright_and_falls_to_ash():
    stage = Stage()
    wolf = Creature(WOLF, 20, 12)
    stage.events.publish(Burned(wolf, wolf.place, 2, killed=True))
    # It burns bright where it stood, a flame over it; its corpse does not lie there yet.
    burning = stage.at(0.3)
    assert character(burning, 20, 12) == "w" and fiery(text(burning, 20, 12)) and redder(ground(burning, 20, 12))
    assert character(burning, 20, 11) in "^'" and stage.look.still_falling() == {(20, 12)}
    # Then a cloud of ash, and after that the heap lies there: no blood, no pieces, only blackened ground.
    assert character(stage.at(BURNS_UP + 0.1), 20, 12) == "░"
    after = stage.at(ASH_FALLS + 0.1)
    assert stage.look.still_falling() == set() and character(after, 20, 12) == "."
    assert {stain.colour for stain in stage.look.stains} == {SOOT}
    assert sum(ground(after, 20, 12)) < sum(GROUND)


def test_soot_covers_blood_and_blood_covers_soot():
    stage = Stage()
    hero, wolf = Creature(PLAYER, 15, 10), Creature(WOLF, 16, 10)
    stage.blow(hero, wolf, killed=True)
    assert redder(ground(stage.at(3.0), 16, 10))
    thrown(stage)
    stage.fires = []
    stage.at(8.0)  # the fire is seen to be out, and dies down
    assert not redder(ground(stage.at(9.0), 16, 10))
    stage.blow(hero, Creature(WOLF, 16, 10), killed=True)
    assert redder(ground(stage.at(12.0), 16, 10))


BLOW_CELLS = ((10, 10), (10, 11), (10, 9))  # a troll at (11, 10) aims at the player at (10, 10)


def test_a_sweep_goes_once_round_the_player_and_leaves_a_streak_that_fades():
    stage = Stage()
    hero = Creature(PLAYER, 10, 10)
    stage.figures = {hero.place}
    stage.events.publish(SweepMade(hero, hero.place))
    # The blade starts in the north and goes round with the clock; it lies across the way it looks.
    start = stage.at(0.01)
    assert character(start, 10, 9) == stroke(1, 0) and text(start, 10, 9) == (255, 255, 255)
    assert character(start, 11, 10) == "."  # it has not come by the east yet
    east = stage.at(2 * SWEEP_STEP + 0.01)
    assert character(east, 11, 10) == stroke(0, 1)
    # Where it has been, a streak of steel lights the ground for a moment.
    assert character(east, 10, 9) == "." and ground(east, 10, 9)[2] > GROUND[2] + 60
    west = stage.at(6 * SWEEP_STEP + 0.01)
    assert character(west, 9, 10) == stroke(0, 1) and ground(west, 10, 9)[2] > GROUND[2]
    # A second later nothing is left of it.
    after = stage.at(1.0)
    assert all(
        (character(after, 10 + x, 10 + y), ground(after, 10 + x, 10 + y)) == (".", GROUND)
        for x in (-1, 0, 1) for y in (-1, 0, 1)
    )  # fmt: skip


def test_whoever_a_sweep_hits_flashes_when_the_blade_passes_them_and_no_arc_is_drawn():
    stage = Stage()
    hero, north, south = Creature(PLAYER, 10, 10), Creature(TROLL, 10, 9), Creature(TROLL, 10, 11)
    stage.events.publish(SweepMade(hero, hero.place))
    stage.blow(hero, north, sweep=True)
    stage.blow(hero, south, sweep=True)
    stage.figures = {hero.place, north.place, south.place}
    # The one in the north is hit at once; the one in the south when the blade is half way round.
    early = stage.at(0.06)
    assert text(early, 10, 9) == (255, 255, 255) and text(early, 10, 11) == GRASS
    late = stage.at(4 * SWEEP_STEP + 0.06)
    assert text(late, 10, 11) == (255, 255, 255)
    # The blade never hides a figure, and the three cells of a plain blow's arc are not drawn apart from it.
    assert character(stage.at(0.01), 10, 9) == "."
    assert character(stage.at(4 * SWEEP_STEP + 0.02), 9, 12) == "."


def test_a_monster_a_sweep_kills_stands_until_the_blade_reaches_it():
    stage = Stage()
    hero, wolf = Creature(PLAYER, 10, 10), Creature(WOLF, 10, 11)
    stage.events.publish(SweepMade(hero, hero.place))
    stage.blow(hero, wolf, killed=True, sweep=True)
    before = stage.at(2 * SWEEP_STEP)
    assert character(before, 10, 11) == "w" and text(before, 10, 11) == WOLF.colour
    assert text(stage.at(4 * SWEEP_STEP + 0.02), 10, 11) == (255, 255, 255)  # the flash of its death


def test_whoever_bleeds_pulses_red_like_a_heartbeat_and_leaves_drops():
    stage = Stage()
    troll = Creature(TROLL, 12, 10)
    stage.figures, stage.bleeding = {troll.place}, [troll.place]
    # Two pulses close together, then a rest.
    pulse, second, rest = stage.at(0.04), stage.at(0.33), stage.at(0.8)
    for beat in (pulse, second):
        assert redder(ground(beat, 12, 10)) and redder(text(beat, 12, 10), than=text(rest, 12, 10))
    # Between the beats the figure stays a little red, and its ground is as it was.
    assert redder(text(rest, 12, 10), than=GRASS) and ground(rest, 12, 10) == GROUND
    assert ground(stage.at(HEARTBEAT + 0.04), 12, 10) == ground(pulse, 12, 10)
    # Every beat that the bleeding takes life, a drop falls where the troll stands.
    stage.events.publish(Bled(troll, troll.place, 1))
    stage.figures, stage.bleeding = set(), []  # it walked on, and the bleeding stopped
    left = stage.at(3.0)
    assert character(left, 12, 10) in ",'" and redder(text(left, 12, 10), than=GRASS)
    assert ground(left, 12, 10) == GROUND


def test_a_monster_that_bleeds_to_death_sinks_down_in_a_pool():
    stage = Stage()
    wolf = Creature(WOLF, 12, 10)
    stage.events.publish(Bled(wolf, wolf.place, 1, killed=True))
    # It turns red where it stood, and does not lie there yet.
    sinking = stage.at(SINKS_AFTER * 0.8)
    assert character(sinking, 12, 10) == "w" and redder(text(sinking, 12, 10), than=WOLF.colour)
    assert stage.look.still_falling() == {(12, 10)}
    # Then it lies there, in a pool that has spread to the cells beside it. Nothing flew off it.
    after = stage.at(3.0)
    assert stage.look.still_falling() == set()
    assert all(redder(ground(after, x, y)) for x, y in ((12, 10), (13, 10), (12, 11), (11, 10)))
    assert not any(stain.character in (".", ",") and (stain.x, stain.y) != (12, 10) for stain in stage.look.stains)


def test_the_ground_warns_of_a_heavy_blow_and_shows_the_actions_left():
    stage = Stage()
    stage.figures = {(10, 10), (11, 10)}
    stage.warnings = [(BLOW_CELLS, 2, (11, 10))]
    shown = stage.at(0.2)
    # Every cell of the blow glows red, also the one the player stands on. Further off nothing changes.
    assert all(redder(ground(shown, *cell)) for cell in BLOW_CELLS)
    assert ground(shown, 20, 10) == GROUND and character(shown, 10, 10) == "."
    # The number stands on the first cell of the blow where nobody stands.
    assert character(shown, 10, 11) == "2" and character(shown, 10, 9) == "."
    # With one action left it is white on a bright ground, and the ground breathes faster.
    stage.warnings = [(BLOW_CELLS, 1, (11, 10))]
    last = stage.at(0.2)
    assert character(last, 10, 11) == "1" and text(last, 10, 11) == (255, 255, 255)
    assert sum(ground(last, 10, 11)) > sum(ground(shown, 10, 11))
    assert {ground(stage.at(seconds), 10, 9) for seconds in (0.0, 0.15, 0.3)} != {ground(last, 10, 9)}
    # With someone on every cell the number stands above the blow.
    stage.figures = {(11, 10), *BLOW_CELLS}
    assert character(stage.at(0.2), 10, 8) == "1"


def test_whoever_raised_the_blow_glows_with_it():
    stage = Stage()
    stage.figures = {(10, 10), (11, 10)}
    calm = text(stage.at(0.2), 11, 10)
    stage.warnings = [(BLOW_CELLS, 2, (11, 10))]
    assert redder(text(stage.at(0.2), 11, 10), than=calm)


def test_a_hit_number_keeps_off_the_cells_that_warn():
    # The player at (11, 11) hits a troll at (11, 10); the cell above the troll warns of its blow.
    stage = Stage()
    stage.look.numbers = True
    stage.blow(Creature(PLAYER, 11, 11), Creature(TROLL, 11, 10), damage=7)
    stage.warnings = [(((11, 9), (10, 9), (12, 9)), 2, (11, 10))]
    shown = stage.at(0.1)
    assert character(shown, 11, 9) == "2"  # the count of the blow, and no other number on its cells
    assert [character(shown, x, 9) for x in (10, 12)] == [".", "."]
    assert character(stage.at(0.32), 11, 8) == "7"  # the hit number shows once it is above them


def test_a_heavy_blow_lands_in_dust_that_thins_out():
    stage = Stage()
    stage.figures = {(10, 10), (11, 10)}
    stage.events.publish(HeavyBlowLanded(Creature(TROLL, 11, 10), BLOW_CELLS))
    first = stage.at(0.03)
    assert all(sum(ground(first, *cell)) > 500 for cell in BLOW_CELLS)  # a pale flash
    assert character(first, 10, 11) == "▓" and character(first, 10, 10) == "."  # dust, but never over a figure
    assert character(stage.at(0.3), 10, 11) == "░"
    gone = stage.at(1.2)
    assert all(ground(gone, *cell) == GROUND and character(gone, *cell) == "." for cell in BLOW_CELLS)


def test_stains_lie_on_open_ground_and_are_gone_on_a_fresh_map():
    stage = Stage()
    stage.local.ground[12, 10] = Ground.TRUNK  # a tree right behind the troll
    hero, troll = Creature(PLAYER, 10, 10), Creature(TROLL, 11, 10)
    stage.blow(hero, troll)
    after = stage.at(1.0)
    assert character(after, 12, 10) == "." and character(after, 13, 11) == ","
    # Under the crown of a tree far from the player a stain does not show.
    stage.local.canopy[13, 11] = 0
    assert character(stage.at(1.0), 13, 11) == ","  # close by the crown is see-through
    stage.look.paint_stains(console := tcod.console.Console(40, 20, order="F"), stage.local, (30, 11), 0, 0, 0, 0, 40, 20)
    assert console.rgb["ch"][13, 11] != ord(",")
    # A second blow on the same spot does not lay the same drops twice.
    stage.blow(hero, troll)
    assert len(stage.look.stains) == 2
    stage.events.publish(ArrivedOnLocalMap())
    assert stage.look.stains == []


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def test_the_screen_plays_the_look_of_a_fight_and_has_its_two_switches():
    now = [100.0]
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: now[0])
    game = screen.game
    game.player_x, game.player_y = 33, 73  # the forest nearest to the start
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.monsters.clear()
    east = (game.hero.x + 1, game.hero.y)
    wolf = Creature(WOLF, *east, mood=Mood.HUNTING, life=1)
    game.add_monster(wolf, ticks_from_now=1_000)

    def shown(x, y):
        console = new_console()
        screen.draw(console)
        cell = (x - screen.local_camera_x, y - screen.local_camera_y)
        assert MAP_AREA.contains(*cell)
        return chr(console.rgb["ch"][cell]), tuple(int(part) for part in console.rgb["fg"][cell][:3])

    screen.walk(1, 0)  # the blow that kills the wolf
    assert wolf not in game.monsters
    now[0] += 0.05
    assert shown(*east) == ("w", (255, 255, 255))  # it flashes ...
    now[0] += 1.0
    assert shown(*east)[0] == "%"  # ... and then its corpse lies there
    assert len(screen.combat_look.stains) > 0

    # The two switches tell what they did.
    assert screen.combat_look.glow and not screen.combat_look.numbers
    screen.handle_event(key(tcod.event.KeySym.G))
    assert not screen.combat_look.glow and game.messages[-1] == GLOW_OFF
    screen.handle_event(key(tcod.event.KeySym.H))
    assert screen.combat_look.numbers and game.messages[-1] == NUMBERS_ON

    # Falling and trying again gives a map without blood.
    game.fallen = True
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    assert screen.combat_look.stains == []
    assert blood(0.0)[0] > blood(1.0)[0]  # from the bright core to nearly black


# ----- A chant, and the spells that hasten and slow -----

RING = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))  # from the north, with the clock


def bluer(colour, than=GROUND) -> bool:
    return colour[2] - colour[1] > than[2] - than[1] + 20


def test_the_ring_around_a_chant_fills_with_the_clock_and_counts_the_actions():
    stage = Stage()
    shaman = Creature(SHAMAN, 12, 10)
    stage.figures = {shaman.place}

    def ring(console) -> list:
        return [(character(console, 12 + x, 10 + y), ground(console, 12 + x, 10 + y)) for x, y in RING]

    stage.chants = [(shaman.place, "haste", 0.0, 3)]
    begun = ring(stage.at(0.0))
    # Nothing of the ring is lit yet, but its cells glow faintly already. The cell under the caster shows the count.
    assert [character for character, _ in begun] == [".", ".", ".", ".", "3", ".", ".", "."]
    assert all(colour != GROUND for _, colour in begun)
    stage.chants = [(shaman.place, "haste", 0.5, 2)]
    half = ring(stage.at(0.0))
    # The ring fills from the north, with the clock: half way, its first four cells are lit.
    assert [character for character, _ in half] == ["∙", "∙", "∙", "∙", "2", ".", ".", "."]
    assert all(sum(lit) > sum(dark) + 120 for (_, lit), (_, dark) in zip(half[:4], half[5:]))
    stage.chants = [(shaman.place, "haste", 0.99, 1)]
    full = ring(stage.at(0.0))
    assert [character for character, _ in full] == ["∙", "∙", "∙", "∙", "1", "∙", "∙", "."]
    # Points of light are drawn in from all eight sides.
    console = stage.at(0.3)
    drawn_in = [character(console, 12 + x * far, 10 + y * far) for x, y in RING for far in (2, 3, 4)]
    assert sum(point in "·∙" for point in drawn_in) == 8
    # Whoever stands on the ring is not hidden: the count takes the next cell.
    stage.figures = {shaman.place, (12, 11)}
    crowded = stage.at(0.0)
    assert character(crowded, 12, 11) == "." and character(crowded, 11, 11) == "1"


def test_the_number_of_a_blow_never_rises_beside_the_count_of_a_chant():
    stage = Stage()
    stage.look.numbers = True
    hero, shaman = Creature(PLAYER, 11, 12), Creature(SHAMAN, 12, 10)
    stage.chants = [(shaman.place, "haste", 0.3, 2)]
    stage.blow(shaman, hero, damage=6)
    stage.figures = {hero.place, shaman.place}
    console = stage.at(0.2)
    assert character(console, 12, 11) == "2"  # the count, under the shaman
    # Straight above the player the 6 would stand right beside it and read as 62.
    # So it rises a column further west.
    assert character(console, 11, 11) != "6" and character(console, 10, 11) == "6"


def test_a_chant_for_haste_and_a_chant_to_slow_have_colours_of_their_own():
    stage = Stage()
    stage.chants = [((12, 10), "haste", 0.99, 1), ((25, 10), "slow", 0.99, 1)]
    console = stage.at(0.0)
    storm, frost = ground(console, 13, 10), ground(console, 26, 10)
    assert bluer(storm) and bluer(frost)
    assert storm[0] >= storm[1] - 12 and frost[1] > frost[0] + 30  # violet beside ice blue


def test_a_broken_chant_flies_apart_and_its_caster_turns_grey():
    stage = Stage()
    shaman = Creature(SHAMAN, 12, 10)
    stage.figures = {shaman.place}
    stage.events.publish(ChantBroken(shaman, HASTE, shaman.place, 0.5))
    # Half the ring was lit: those four pieces fly off, straight away from the caster.
    start = stage.at(0.01)
    assert [character(start, 12 + x, 10 + y) for x, y in RING] == ["∙"] * 4 + ["."] * 4
    later = stage.at(0.15)
    assert [character(later, 12 + 3 * x, 10 + 3 * y) for x, y in RING] == ["·"] * 4 + ["."] * 4
    assert character(later, 12, 9) == "."
    # The caster is grey for a moment: it can do nothing.
    red, green, blue = text(start, 12, 10)
    assert max(red, green, blue) - min(red, green, blue) < 25 and text(start, 12, 10) != GRASS
    after = stage.at(1.0)
    assert text(after, 12, 10) == GRASS and character(after, 12, 6) == "."


def test_a_chant_broken_by_a_bolt_stands_until_the_bolt_arrives():
    stage = Stage()
    hero, shaman = Creature(PLAYER, 2, 10), Creature(SHAMAN, 12, 10)
    stage.figures = {hero.place, shaman.place}
    stage.chants = [(shaman.place, "slow", 0.5, 2)]
    stage.at(0.0)
    # By the rules the bolt has hit already, and the chant is broken.
    stage.blow(hero, shaman, shot=True)
    stage.events.publish(ChantBroken(shaman, SLOW, shaman.place, 0.5))
    stage.figures, stage.chants = {hero.place, shaman.place}, []
    flight = 10 / ARROW_SPEED
    # While the bolt flies the ring stands as it stood, count and all.
    flying = stage.at(flight / 2)
    assert character(flying, 12, 11) == "2" and character(flying, 12, 9) == "∙" and character(flying, 12, 7) != "·"
    # When it arrives, the ring flies apart.
    broken = stage.at(flight + 0.15)
    assert character(broken, 12, 11) == "." and character(broken, 12, 7) == "·"


def test_a_chant_that_is_done_flashes_and_closes_in_on_whoever_its_spell_works_on():
    stage = Stage()
    shaman, wolf = Creature(SHAMAN, 12, 10), Creature(WOLF, 25, 10)
    stage.figures = {shaman.place, wolf.place}
    stage.events.publish(SpellWorked(shaman, HASTE, shaman.place, (wolf,)))
    flash = stage.at(0.01)
    assert all(bluer(ground(flash, 12 + x, 10 + y)) and character(flash, 12 + x, 10 + y) == "∙" for x, y in RING)
    # Eight points close in on the wolf: three cells off, then two, then one.
    for seconds, far in ((0.01, 3), (0.13, 2), (0.25, 1)):
        console = stage.at(seconds)
        assert all(character(console, 25 + x * far, 10 + y * far) in "·∙" for x, y in RING), far
    # Then its ground takes their colour for a moment.
    assert bluer(ground(stage.at(0.4), 25, 10))
    after = stage.at(1.0)
    assert ground(after, 25, 10) == GROUND and ground(after, 12, 9) == GROUND
    # A spell that finds nobody goes off grey.
    stage.events.publish(SpellWorked(shaman, SLOW, shaman.place, ()))
    red, green, blue = ground(stage.at(1.01), 12, 9)
    assert max(red, green, blue) - min(red, green, blue) < 12 and (red, green, blue) != GROUND


def test_whoever_is_hasted_stands_on_ground_that_breathes_and_leaves_their_shape_behind():
    stage = Stage()
    wolf = Creature(WOLF, 12, 10)
    stage.figures, stage.spelled = {wolf.place}, [(wolf, "haste", 5.0)]
    seconds, _ = HASTE_BREATHES
    out, full = stage.at(0.0), stage.at(seconds / 2)
    assert bluer(ground(full, 12, 10), than=ground(out, 12, 10)) and ground(out, 12, 10) != GROUND
    assert text(full, 12, 10) == GRASS  # the letter is left alone
    # It runs on: where it stood, its shape hangs for a moment.
    wolf.x = 14
    stage.figures = {wolf.place}
    echo = stage.at(seconds / 2 + 0.05)
    assert character(echo, 12, 10) == "w" and bluer(text(echo, 12, 10), than=GRASS)
    assert ground(echo, 14, 10) != GROUND  # the ground breathes where it stands now
    gone = stage.at(seconds / 2 + 0.1 + ECHO_SECONDS)
    assert character(gone, 12, 10) == "." and ground(gone, 12, 10) == GROUND


def test_in_its_last_beats_a_spell_stutters():
    stage = Stage()
    wolf = Creature(WOLF, 12, 10)
    stage.figures = {wolf.place}
    seconds, _ = HASTE_BREATHES
    # The same moment of a breath, a few breaths apart: once in the "on" part of the stutter, once in the "off" part.
    on = next(n * seconds + seconds / 2 for n in range(40) if int((n * seconds + seconds / 2) / STUTTER) % 2 == 1)
    off = next(n * seconds + seconds / 2 for n in range(40) if int((n * seconds + seconds / 2) / STUTTER) % 2 == 0)
    stage.spelled = [(wolf, "haste", 5.0)]
    steady = [ground(stage.at(on), 12, 10), ground(stage.at(off), 12, 10)]
    assert steady[0] == steady[1]
    stage.spelled = [(wolf, "haste", 1.5)]
    assert ground(stage.at(on), 12, 10) == steady[0]
    faint = ground(stage.at(off), 12, 10)
    assert faint != steady[0] and abs(faint[2] - GROUND[2]) < abs(steady[0][2] - GROUND[2])


def test_whoever_is_slowed_loses_the_colour_of_their_letter_and_leaves_cold_footprints():
    stage = Stage()
    hero = Creature(PLAYER, 12, 10)
    stage.figures, stage.spelled = {hero.place}, [(hero, "slow", 4.0)]
    seconds, _ = SLOW_PULSES
    low, high = stage.at(0.0), stage.at(seconds / 2)
    # The letter fades to a dull blue, in a slow pulse. The ground under it is left alone.
    assert bluer(text(high, 12, 10), than=text(low, 12, 10)) and bluer(text(low, 12, 10), than=GRASS)
    assert ground(high, 12, 10) == GROUND
    hero.x = 13
    stage.figures = {hero.place}
    cold = stage.at(seconds / 2 + 0.2)
    assert ground(cold, 12, 10)[2] > GROUND[2] + 50 and character(cold, 12, 10) == "."  # an icy blue
    assert ground(stage.at(seconds / 2 + 0.3 + FOOTPRINT_SECONDS), 12, 10) == GROUND


def test_a_spell_that_wears_off_leaves_with_a_puff():
    stage = Stage()
    wolf = Creature(WOLF, 12, 10)
    stage.figures = {wolf.place}
    stage.events.publish(SpellWoreOff(wolf, HASTE, wolf.place))
    start, late, after = stage.at(0.01), stage.at(0.25), stage.at(0.4)
    diagonals = [(1, -1), (1, 1), (-1, 1), (-1, -1)]
    assert all(character(start, 12 + x, 10 + y) == "·" for x, y in diagonals)
    assert all(character(late, 12 + 3 * x, 10 + 3 * y) == "·" for x, y in diagonals)
    assert all(character(after, 12 + far * x, 10 + far * y) == "." for x, y in diagonals for far in (1, 2, 3))


# ----- A healing potion, and a campfire -----


def greener(colour, than) -> bool:
    return colour[1] - colour[0] > than[1] - than[0] + 20


def test_whoever_drinks_a_potion_glows_green_and_fades_back():
    stage = Stage()
    hero = Creature(PLAYER, 10, 10)
    stage.figures = {hero.place}
    stage.events.publish(PotionDrunk(hero, hero.place, 20))
    at_once = stage.at(0.02)
    # The ground under the drinker and their letter turn green; for a moment the ground around them too.
    assert greener(ground(at_once, 10, 10), than=GROUND)
    red, green, blue = text(at_once, 10, 10)
    assert green > GRASS[1] + 60 and green > red and green > blue  # a bright, pale green
    assert all(ground(at_once, 10 + step_x, 10 + step_y)[1] > GROUND[1] for step_x, step_y in AROUND)
    later = stage.at(POTION_SPREADS + 0.05)
    assert greener(ground(later, 10, 10), than=GROUND) and ground(later, 11, 10) == GROUND
    # A mote rises beside them, and none of it ever hides the drinker.
    assert character(at_once, 9, 10) == "+" and character(at_once, 10, 10) == "."
    # When it is over, nothing of it is left.
    after, plain = stage.at(POTION_SECONDS + 0.01), Stage().at(0)
    assert (after.rgb["ch"] == plain.rgb["ch"]).all()
    assert all((after.rgb[layer][..., :3] == plain.rgb[layer][..., :3]).all() for layer in ("fg", "bg"))


def test_the_glow_of_a_potion_goes_along_with_whoever_drank_it():
    stage = Stage()
    hero = Creature(PLAYER, 10, 10)
    stage.events.publish(PotionDrunk(hero, hero.place, 20))
    hero.x = 11
    stage.figures = {hero.place}
    moved = stage.at(0.1)
    assert greener(ground(moved, 11, 10), than=GROUND) and ground(moved, 9, 10) == GROUND


def test_the_life_a_potion_gave_rises_as_a_green_number_when_numbers_are_on():
    stage = Stage()
    hero = Creature(PLAYER, 10, 10)
    stage.figures = {hero.place}
    stage.events.publish(PotionDrunk(hero, hero.place, 20))
    assert "".join(character(stage.at(DROPS_AFTER + 0.02), x, 9) for x in (9, 10, 11)) != "+20"
    stage = Stage()
    stage.look.numbers = True
    stage.figures = {hero.place}
    stage.events.publish(PotionDrunk(hero, hero.place, 20))
    first = stage.at(DROPS_AFTER + 0.02)
    assert "".join(character(first, x, 9) for x in (9, 10, 11)) == "+20"
    assert text(first, 10, 9) == tuple(int(part) for part in NUMBER_HEALED)


def test_a_campfire_burns_for_as_long_as_anyone_looks_and_lights_the_dark():
    stage = Stage()
    stage.campfires = [(10, 10)]
    for seconds in (0.0, 0.4, 3.7, 120.3):
        console = stage.at(seconds)
        assert character(console, 10, 10) in "▲^" and redder(ground(console, 10, 10))
        (x, y, reach, strength), = stage.look.lights([], [], stage.campfires)
        assert (x, y, reach) == (10, 10, CAMPFIRE_LIGHT[0]) and 0.6 <= strength <= 1.0
    # Its light wavers a little, and sparks rise from it.
    strengths = {round(stage.look.lights([], [], stage.campfires)[0][3], 3) for stage.now in (0.0, 0.4, 0.9, 1.7)}
    assert len(strengths) > 1
    sparks = {character(stage.at(seconds / 10), 10, 9) for seconds in range(40)}
    assert sparks & {"'", "·"}
    assert stage.look.lights([], []) == []
