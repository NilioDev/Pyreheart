"""Tests for local maps: the forest region up close, entering it and leaving it."""

import numpy as np
import pytest
import tcod.event

from pyreheart.game import Game
from pyreheart.game.creatures import Mood
from pyreheart.game.game import LOCAL_STEP_SECONDS
from pyreheart.local import Ground, can_be_entered, generate_forest
from pyreheart.local.brief import FORESTS
from pyreheart.local.forest import ENTERABLE_BIOMES, reachable_from
from pyreheart.local.local_map import LOCAL_SIZE, SOLID, WATER
from pyreheart.ui.map_screen import LOCATION_PANEL, MAP_AREA, MESSAGES_AREA, NO_LEAVING_IN_A_FIGHT, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


def forest_regions(world, count):
    """A spread of forest regions of a world, to test more than one map."""
    xs, ys = np.nonzero(np.isin(world.biome, [int(biome) for biome in FORESTS]))
    assert len(xs) >= count, "world 1 has too few forests"
    picks = np.linspace(0, len(xs) - 1, count).astype(int)
    return [(int(xs[i]), int(ys[i])) for i in picks]


def test_the_same_region_always_gives_the_same_map(world):
    x, y = forest_regions(world, 1)[0]
    first, second = generate_forest(world, x, y), generate_forest(world, x, y)
    assert np.array_equal(first.ground, second.ground)
    assert first.arrival == second.arrival and first.ruin == second.ruin


def test_neighbouring_forests_look_different(world):
    (x1, y1), (x2, y2) = forest_regions(world, 2)
    assert not np.array_equal(generate_forest(world, x1, y1).ground, generate_forest(world, x2, y2).ground)


@pytest.mark.parametrize("pick", range(6))
def test_a_forest_has_everything_and_it_can_all_be_reached(world, pick):
    x, y = forest_regions(world, 6)[pick]
    local = generate_forest(world, x, y)
    assert (local.width, local.height) == (LOCAL_SIZE, LOCAL_SIZE)
    kinds = set(np.unique(local.ground).tolist())
    for needed in (Ground.GRASS, Ground.TRUNK, Ground.WALL, Ground.PILLAR):
        assert needed in kinds, f"no {needed.name} in the forest of region {x}, {y}"
    # More than one kind of tree. Which ones, and how many kinds, comes with the character.
    assert len({tree.kind for tree in local.trees}) >= 3
    # The player arrives on open ground.
    assert local.can_stand(*local.arrival)
    assert local.ground_at(*local.arrival) not in WATER
    # From there every edge can be reached, and the inside of the ruin too.
    # In fact every cell where one can stand can be reached.
    reach = reachable_from(local.ground, local.arrival)
    assert not (local.walkable & ~reach).any()
    assert reach[0, :].any() and reach[-1, :].any() and reach[:, 0].any() and reach[:, -1].any()
    rx, ry, rw, rh = local.ruin
    inside = reach[rx + 1 : rx + rw - 1, ry + 1 : ry + rh - 1]
    assert inside.any(), "the ruin cannot be entered"
    # No water runs through the ruin.
    assert not np.isin(local.ground[rx : rx + rw, ry : ry + rh], list(WATER)).any()


def test_trunks_block_but_crowns_and_bushes_do_not(world):
    local = generate_forest(world, *forest_regions(world, 1)[0])
    for kind in SOLID:
        xs, ys = np.nonzero(local.ground == kind)
        if len(xs):  # not every kind of ground lies in every region
            assert not local.can_stand(int(xs[0]), int(ys[0]))
    assert not local.can_stand(-1, 0) and not local.can_stand(0, LOCAL_SIZE)
    # Under a crown, away from its trunk, one can walk.
    under = [
        (x, y) for tree in local.trees for x, y, block in tree.crown_cells()
        if local.inside(x, y) and (x, y) != (tree.x, tree.y)
        and local.ground_at(x, y) in (Ground.GRASS, Ground.UNDERGROWTH)
    ]  # fmt: skip
    assert under and all(local.can_stand(x, y) for x, y in under)
    assert local.crown_over(*under[0]) is not None
    xs, ys = np.nonzero(local.ground == Ground.BUSH)
    assert local.can_stand(int(xs[0]), int(ys[0]))


def test_every_trunk_is_a_tree_and_no_two_trunks_touch(world):
    local = generate_forest(world, *forest_regions(world, 1)[0])
    trunks = {(int(x), int(y)) for x, y in zip(*np.nonzero(local.ground == Ground.TRUNK))}
    assert trunks == {(tree.x, tree.y) for tree in local.trees}
    for x, y in trunks:
        neighbours = {(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - {(x, y)}
        assert not neighbours & trunks
    # Small trees come first, so the big ones are drawn over them.
    reaches = [tree.reach for tree in local.trees]
    assert reaches == sorted(reaches)


def game_in_a_forest():
    """A new game in world 1, with the player put down in the forest nearest the start."""
    game = Game.new(1, weather_number=1)
    xs, ys = np.nonzero(np.isin(game.world.biome, [int(biome) for biome in FORESTS]))
    nearest = int(((xs - game.player_x) ** 2 + (ys - game.player_y) ** 2).argmin())
    game.player_x, game.player_y = int(xs[nearest]), int(ys[nearest])
    return game


def test_only_forests_jungles_and_swamps_can_be_entered():
    game = Game.new(1, weather_number=1)  # the journey begins in the jungle
    assert can_be_entered(game.world, game.player_x, game.player_y)
    assert ENTERABLE_BIOMES == {Biome.FOREST, Biome.DEEP_FOREST, Biome.JUNGLE, Biome.SWAMP, Biome.MANGROVE}
    xs, ys = np.nonzero(game.world.biome == int(Biome.GRASSLAND))
    game.player_x, game.player_y = int(xs[0]), int(ys[0])
    assert not can_be_entered(game.world, game.player_x, game.player_y)
    message = game.enter_region()
    assert not game.on_local_map
    assert "Find a wood" in message


def test_entering_a_forest_puts_the_player_on_its_local_map():
    game = game_in_a_forest()
    region = (game.player_x, game.player_y)
    game.enter_region()
    assert game.on_local_map
    assert (game.local.region_x, game.local.region_y) == region
    assert (game.local_x, game.local_y) == game.local.arrival
    assert game.messages[-1] == "You walk into the forest." or "forest" in game.messages[-1]


def test_steps_in_the_forest_take_seconds_and_trees_stop_you():
    game = game_in_a_forest()
    game.enter_region()
    local = game.local
    minutes, turn = game.clock.minutes, game.turn
    # Walk six steps over open ground (not a trail, which is quicker): a minute passes.
    walked = 0
    while walked < 60 // LOCAL_STEP_SECONDS:
        for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            x, y = game.local_x + step[0], game.local_y + step[1]
            if local.can_stand(x, y) and local.step_cost_at(x, y) == 1.0:
                assert game.step(*step).moved
                walked += 1
                break
    assert game.turn == turn + walked
    assert game.clock.minutes == minutes + 1
    # Walking into a tree does nothing and costs nothing.
    tree = next(tree for tree in local.trees if local.can_stand(tree.x - 1, tree.y))
    tree_x, tree_y = tree.x, tree.y
    game.local_x, game.local_y = tree_x - 1, tree_y
    before = (game.turn, game.clock.minutes)
    step = game.step(1, 0)
    assert not step.moved and (game.local_x, game.local_y) == (tree_x - 1, tree_y)
    assert (game.turn, game.clock.minutes) == before
    assert "in the way" in game.messages[-1]


def test_walking_off_the_edge_leads_back_to_the_world_map():
    game = game_in_a_forest()
    region = (game.player_x, game.player_y)
    game.enter_region()
    game.local_x, game.local_y = 0, game.local.arrival[1]
    game.step(-1, 0)
    assert not game.on_local_map
    assert (game.player_x, game.player_y) == region  # back in the same region
    assert game.messages[-1] == "You leave the forest."


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def test_backspace_leaves_the_region_from_wherever_the_player_stands():
    screen = MapScreen(seed=1, weather_number=1)
    forest = game_in_a_forest()
    game = screen.game
    game.player_x, game.player_y = forest.player_x, forest.player_y
    screen.handle_event(key(tcod.event.KeySym.BACKSPACE))  # on the world map it does nothing
    assert not game.on_local_map and "You leave the forest." not in game.messages
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    for _ in range(3):
        screen.walk(1, 0)
    assert game.on_local_map
    screen.handle_event(key(tcod.event.KeySym.BACKSPACE))
    # The player is back on the world map, in the region they walked into.
    assert not game.on_local_map and game.messages[-1] == "You leave the forest."
    assert (game.player_x, game.player_y) == (forest.player_x, forest.player_y)
    console = new_console()
    screen.draw(console)
    text = "".join(chr(code) for row in range(36, 44) for code in console.rgb["ch"][:20, row])
    assert "Spring, day 1" in text  # the bar of the world map is back
    # While the player lies fallen, only trying again works.
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.fallen = True
    screen.handle_event(key(tcod.event.KeySym.BACKSPACE))
    assert game.on_local_map


def test_backspace_does_not_leave_in_the_middle_of_a_fight():
    screen = MapScreen(seed=1, weather_number=1)
    forest = game_in_a_forest()
    game = screen.game
    game.player_x, game.player_y = forest.player_x, forest.player_y
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    wolf = game.monsters[0]
    for mood in (Mood.HUNTING, Mood.SEARCHING):  # a monster is after the player
        wolf.mood = mood
        screen.handle_event(key(tcod.event.KeySym.BACKSPACE))
        assert game.on_local_map and game.messages[-1] == NO_LEAVING_IN_A_FIGHT
    wolf.mood = Mood.WANDERING  # it has given up: the fight is over
    screen.handle_event(key(tcod.event.KeySym.BACKSPACE))
    assert not game.on_local_map and game.messages[-1] == "You leave the forest."


def test_the_screen_shows_the_local_map_after_pressing_enter():
    screen = MapScreen(seed=1, weather_number=1)
    forest = game_in_a_forest()
    screen.game.player_x, screen.game.player_y = forest.player_x, forest.player_y
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game = screen.game
    assert game.on_local_map
    console = new_console()
    screen.draw(console)
    # The "@" stands where the player stands on the local map.
    cell = (game.local_x - screen.local_camera_x, game.local_y - screen.local_camera_y)
    assert MAP_AREA.contains(*cell)
    assert console.rgb["ch"][cell] == ord("@")
    # The map shows trees, and keys of the world map do nothing here.
    shown = console.rgb["ch"][MAP_AREA.x : MAP_AREA.width, MAP_AREA.y : MAP_AREA.height]
    assert (shown == ord("●")).any() or (shown == ord("•")).any()
    view = screen.view
    screen.handle_event(key(tcod.event.KeySym.TAB))
    assert screen.view == view
    # The view follows the player and keeps them on screen.
    for _ in range(40):
        screen.walk(1, 0)
        screen.walk(0, 1)
        if not game.on_local_map:
            break
        x = game.local_x - screen.local_camera_x
        y = game.local_y - screen.local_camera_y
        assert MAP_AREA.contains(x, y)


def test_the_location_panel_names_the_crown_overhead_with_the_right_article():
    screen = MapScreen(seed=1, weather_number=1)
    forest = game_in_a_forest()
    screen.game.player_x, screen.game.player_y = forest.player_x, forest.player_y
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    local = screen.game.local
    seen = set()
    for tree in local.trees:
        for x, y, _ in tree.crown_cells():
            if not local.inside(x, y) or local.tree_at(x, y) is not None:
                continue
            crown = local.crown_over(x, y)
            if crown is None or crown.name in seen:
                continue
            seen.add(crown.name)
            screen.look = (x, y)
            article = "an" if crown.name[0] in "AEIOU" else "a"
            line = f"Under {article} {crown.name.lower()}"
            if len(line) > LOCATION_PANEL.inner.width - 2:
                line = f"Under {crown.name.lower()}"  # too long for the panel: the article goes
            assert screen._location_lines()[1] == line
    assert any(name[0] in "AEIOU" for name in seen), "no tree in this forest starts with a vowel"


def test_crowns_turn_see_through_around_the_player(world):
    from pyreheart.render.local_view import SEE_THROUGH_OUTER, draw_local, local_cells

    local = generate_forest(world, *forest_regions(world, 1)[0])
    look = local_cells(local)
    # A cell all under a crown, where the crown shows another character than the ground.
    covered = np.argwhere((look.crown > 0) & (look.characters != look.bare_characters))
    cx, cy = (int(value) for value in covered[len(covered) // 2])
    camera_x, camera_y = max(cx - 20, 0), max(cy - 10, 0)

    def shown(see_through_at, x=cx, y=cy):
        console = new_console()
        draw_local(console, local, look, camera_x, camera_y, 0, 0, 40, 20, see_through_at)
        return console.rgb["ch"][x - camera_x, y - camera_y]

    assert shown(None) == look.characters[cx, cy]
    assert shown((cx, cy)) == look.bare_characters[cx, cy]  # close by: you see the ground
    far = (int(cx + SEE_THROUGH_OUTER + 2), cy)
    assert shown(far) == look.characters[cx, cy]  # further away the crown is whole
    # The half blocks at the edge of a crown never fade: the tree keeps its shape.
    edges = np.argwhere(np.isin(look.characters, [ord(c) for c in "▄▀▌▐"]) & (local.canopy >= 0))
    ex, ey = (int(value) for value in edges[0])
    camera_x, camera_y = max(ex - 20, 0), max(ey - 10, 0)
    assert shown((ex, ey), ex, ey) == look.characters[ex, ey]


def test_fallen_trees_show_through_the_crowns(world):
    from pyreheart.render.local_view import local_cells

    for region in forest_regions(world, 6):
        local = generate_forest(world, *region)
        under = (local.ground == Ground.LOG) & (local.canopy >= 0)
        if under.any():
            break
    assert under.any()
    look = local_cells(local)
    assert np.isin(look.characters[under], [ord("═"), ord("║")]).all()


def test_trunks_and_walls_block_sight(world):
    from pyreheart.local.sight import field_of_view

    local = generate_forest(world, *forest_regions(world, 1)[0])
    seen = field_of_view(local, *local.arrival, radius=60)
    # The player sees where they stand, and the trunks that throw a shadow.
    assert seen[local.arrival]
    trunks = local.ground == int(Ground.TRUNK)
    assert (seen & trunks).any()
    # Something lies hidden: the inside of the ruin, or close behind a trunk.
    walkable = ~np.isin(local.ground, [int(ground) for ground in SOLID])
    reach = np.hypot(*np.indices(local.ground.shape) - np.array(local.arrival)[:, None, None]) <= 60
    assert (walkable & reach & ~seen).any()


def test_a_trunk_hides_only_what_lies_close_behind_it():
    from pyreheart.local.local_map import LocalMap
    from pyreheart.local.sight import TRUNK_SHADOW, field_of_view

    ground = np.zeros((40, 9), dtype=np.int8)
    ground[5, 4] = Ground.TRUNK
    local = LocalMap(0, 0, 1, 0, ground, np.zeros_like(ground, dtype=np.float32), (1, 4), None, [], np.full(ground.shape, -1, dtype=np.int16))
    seen = field_of_view(local, 1, 4, radius=60)
    assert seen[5, 4]  # the trunk itself
    assert not seen[6, 4]  # right behind it
    assert seen[5 + TRUNK_SHADOW + 2, 4]  # further on the player looks past it
    ground[5, 4] = Ground.WALL
    assert not field_of_view(local, 1, 4, radius=60)[30, 4]  # a wall hides all behind it


def test_the_night_shrinks_sight_and_the_map_remembers():
    from pyreheart.local.sight import NIGHT_SIGHT, sight_radius

    assert sight_radius(1.0) > sight_radius(0.5) > sight_radius(0.0) == NIGHT_SIGHT
    game = game_in_a_forest()
    game.enter_region()
    seen_first = game.local.explored.sum()
    assert seen_first == game.local_visible.sum()
    for _ in range(15):
        game.step(1, 0)
    # What was seen stays remembered, and walking shows more.
    assert game.local.explored.sum() > seen_first
    assert not (game.local_visible & ~game.local.explored).any()


def test_cells_never_seen_stay_black():
    screen = MapScreen(seed=1, weather_number=1)
    forest = game_in_a_forest()
    screen.game.player_x, screen.game.player_y = forest.player_x, forest.player_y
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game = screen.game
    console = new_console()
    screen.draw(console)
    never = ~game.local.explored
    # The messages stand over the top rows of the map: look below them.
    for x in range(MAP_AREA.width):
        for y in range(MESSAGES_AREA.height, MAP_AREA.height):
            mx, my = x + screen.local_camera_x, y + screen.local_camera_y
            if game.local.inside(mx, my) and never[mx, my]:
                assert console.rgb["ch"][x, y] == ord(" ")


def test_the_edge_of_a_crown_turns_see_through_and_v_takes_all_crowns_away(world):
    from pyreheart.render.local_view import draw_local, local_cells

    local = generate_forest(world, *forest_regions(world, 1)[0])
    look = local_cells(local)
    ex, ey = (int(value) for value in np.argwhere(look.edge)[0])
    camera_x, camera_y = max(ex - 20, 0), max(ey - 10, 0)

    def drawn(**how):
        console = new_console()
        draw_local(console, local, look, camera_x, camera_y, 0, 0, 40, 20, **how)
        return console.rgb[ex - camera_x, ey - camera_y]

    near, far = drawn(see_through_at=(ex, ey)), drawn(see_through_at=(ex + 30, ey))
    # Close by the half block keeps its character, but its back is the floor and its green is faint.
    assert near["ch"] == far["ch"] == look.characters[ex, ey]
    assert tuple(near["bg"][:3]) == tuple(look.bare_ground[ex, ey])
    assert tuple(near["fg"][:3]) != tuple(far["fg"][:3])
    # Holding V: no crown anywhere, also far from the player.
    covered = np.argwhere((look.crown > 0) & (look.characters != look.bare_characters))
    cx, cy = (int(value) for value in covered[0])
    camera_x, camera_y = max(cx - 20, 0), max(cy - 10, 0)
    console = new_console()
    draw_local(console, local, look, camera_x, camera_y, 0, 0, 40, 20, see_through_at=(cx + 30, cy), no_crowns=True)
    assert console.rgb["ch"][cx - camera_x, cy - camera_y] == look.bare_characters[cx, cy]
