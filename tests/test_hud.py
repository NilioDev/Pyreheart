"""Tests for the bar below a local map: the tiles of the skills, the help, F3, the corner and low life."""

import tcod.event

from pyreheart.game.creatures import TROLL, Creature, Mood
from pyreheart.local.landscape import CHARACTER_NAMES, Character
from pyreheart.ui import hud
from pyreheart.ui.map_screen import MapScreen
from pyreheart.ui.panels import FRAME, new_console


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def mouse_at(x, y):
    return tcod.event.MouseMotion(position=tcod.event.Point(float(x), float(y)))


def click_at(x, y, button=tcod.event.MouseButton.LEFT):
    return tcod.event.MouseButtonDown(position=tcod.event.Point(float(x), float(y)), button=button)


def screen_in_the_forest(now=None):
    """A map screen on the local map of the forest nearest to the start, without monsters."""
    clock = now if now is not None else [100.0]
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: clock[0])
    game = screen.game
    game.player_x, game.player_y = 53, 85
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    for monster in list(game.monsters):
        game.timeline.remove(monster)
    game.monsters.clear()
    return screen


def drawn(screen):
    console = new_console()
    screen.draw(console)
    return console


def text_of(console, rect):
    return "\n".join(
        "".join(chr(code) for code in console.rgb["ch"][rect.x : rect.x + rect.width, y])
        for y in range(rect.y, rect.y + rect.height)
    )


def row_of_tile(console, index):
    x, y = hud.tile_place(index)
    return "".join(chr(code) for code in console.rgb["ch"][x : x + hud.TILE_WIDTH, y])


def test_every_tile_is_found_where_it_is_drawn():
    for index in range(len(hud.TILE_KEYS)):
        x, y = hud.tile_place(index)
        assert hud.tile_at(x, y) == index and hud.tile_at(x + hud.TILE_WIDTH - 1, y) == index
        assert hud.SKILLS_PANEL.inner.contains(x, y) and hud.SKILLS_PANEL.inner.contains(x + hud.TILE_WIDTH - 1, y)
    assert hud.tile_at(0, 0) is None
    # Keys 1 to 5 on the left, 6 to 9 and F on the right.
    assert hud.tile_place(0)[0] == hud.tile_place(4)[0] < hud.tile_place(5)[0] == hud.tile_place(9)[0]


def test_the_tiles_name_the_skills_and_fill_while_one_comes_back():
    screen = screen_in_the_forest()
    console = drawn(screen)
    assert row_of_tile(console, 0).startswith(" 1 ☼ Fireball")
    assert row_of_tile(console, 1).startswith(" 2 Θ Sweep")
    assert row_of_tile(console, 9).startswith(" F → Crossbow")
    assert all(row_of_tile(console, index).startswith(f" {index + 1} ·") for index in range(2, 9))  # room for more
    # A tile that comes back fills with orange from the left, and tells the beats it still needs.
    tile = hud.Tile("1", "Fireball", "☼", left=6.0, takes=8.0)
    hud.draw_tile(console, 0, tile)
    x, y = hud.tile_place(0)
    backs = [tuple(int(part) for part in console.rgb["bg"][x + cell, y][:3]) for cell in range(hud.TILE_WIDTH)]
    assert backs[:4] == [hud.TILE_COMING_BACK] * 4 and backs[4:] == [hud.TILE_WAITING] * 12
    assert row_of_tile(console, 0).rstrip().endswith("Fireball  6")
    assert hud.beats_text(6.5) == "7" and hud.beats_text(2.0) == "2"


def test_an_empty_crossbow_says_that_f_reloads_it():
    screen = screen_in_the_forest()
    screen.game.hero.loaded = False
    assert row_of_tile(drawn(screen), 9).startswith(" F → Reload")
    x, y = hud.tile_place(9)
    assert tuple(int(part) for part in drawn(screen).rgb["fg"][x + 5, y][:3]) == hud.NOT_READY_WORD


def test_the_mouse_on_a_tile_tells_what_it_does_and_a_click_uses_it():
    screen = screen_in_the_forest()
    game = screen.game
    x, y = hud.tile_place(0)
    screen.handle_event(mouse_at(x + 3, y))
    assert screen.pointed_tile == 0
    panel = text_of(drawn(screen), hud.TARGET_PANEL)
    assert "FIREBALL" in panel and "Bursts on 3x3" in panel and "Back after 8 beats" in panel
    # An empty tile tells nothing; the panel is about the place again.
    screen.handle_event(mouse_at(*hud.tile_place(4)))
    assert "LOCATION" in text_of(drawn(screen), hud.TARGET_PANEL)
    # A click on the fireball raises the aim, like the key 1.
    game.add_monster(Creature(TROLL, game.hero.x + 3, game.hero.y, mood=Mood.HUNTING), ticks_from_now=100_000)
    game._look_around()
    screen.handle_event(click_at(x + 3, y))
    assert screen.aiming == "fireball"
    # While aiming, the tile is yellow and the panel on the right is about the target, not the skill.
    screen.handle_event(mouse_at(x + 3, y))
    console = drawn(screen)
    assert tuple(int(part) for part in console.rgb["bg"][x, y][:3]) == hud.TILE_AIMING
    assert "TARGET" in text_of(console, hud.TARGET_PANEL)
    # A click on the sweep lowers the aim and sweeps (with nobody near, no time passes).
    screen.handle_event(click_at(*hud.tile_place(1)))
    assert screen.aiming is None and game.messages[-1] == "Nobody is close enough to sweep."


def test_question_mark_opens_the_help_and_esc_closes_it_without_quitting():
    screen = screen_in_the_forest()
    screen.handle_event(key(tcod.event.KeySym.SLASH))
    assert screen.help_open and screen.is_written_in()  # so Esc closes the help, not the game
    text = text_of(drawn(screen), hud.Rect(0, 0, 80, 45))
    assert "HELP" in text and "KEYS" in text and "SKILLS" in text
    assert "Fireball" in text and "Back after 8 beats" in text
    turn = screen.game.turn
    screen.handle_event(key(tcod.event.KeySym.UP))  # keys do nothing while the help is open
    assert screen.game.turn == turn and screen.help_open
    screen.handle_event(key(tcod.event.KeySym.ESCAPE))
    assert not screen.help_open and not screen.is_written_in()


def test_f3_shows_the_developer_lines_over_the_map():
    screen = screen_in_the_forest()
    game = screen.game
    top_left = hud.Rect(0, 0, 20, 4)
    assert "Seed" not in text_of(drawn(screen), top_left)
    screen.handle_event(key(tcod.event.KeySym.F3))
    text = text_of(drawn(screen), top_left)
    assert "Seed 1" in text and f"Cell {game.local_x}, {game.local_y}" in text
    assert f"Region {game.local.region_x}, {game.local.region_y}" in text
    screen.handle_event(key(tcod.event.KeySym.F3))
    assert "Seed" not in text_of(drawn(screen), top_left)


def test_the_corner_tells_the_place_the_date_the_hour_and_the_weather_in_that_order():
    screen = screen_in_the_forest()
    game = screen.game
    lines = [line.strip() for line in text_of(drawn(screen), hud.Rect(56, 0, 24, 4)).splitlines()]
    assert lines == [
        CHARACTER_NAMES[Character(game.local.character)],
        game.clock.describe_date(),
        f"{game.clock.describe_time()}  {game.part_of_day}",
        game.weather_in_words,
    ]


def test_little_life_makes_the_bar_and_the_frame_beat():
    now = [100.0]
    screen = screen_in_the_forest(now)
    hero = screen.game.hero
    corner = (hud.YOU_PANEL.x, hud.YOU_PANEL.y)

    def frame_and_bar():
        console = drawn(screen)
        bar = (hud.YOU_PANEL.x + 1, hud.YOU_PANEL.y + 2)
        frame = tuple(int(part) for part in console.rgb["fg"][corner][:3])
        return frame, tuple(int(part) for part in console.rgb["bg"][bar][:3])

    assert frame_and_bar()[0] == FRAME
    hero.life = hero.kind.life // 5  # below a quarter
    light = frame_and_bar()
    now[0] += 0.5  # half a beat of the warning later
    dark = frame_and_bar()
    assert light != dark and light[0] == hud.LOW_LIFE_FRAME and light[1] == hud.LOW_LIFE_LIGHT
    assert dark[0] == FRAME and dark[1] == hud.LOW_LIFE_DARK
