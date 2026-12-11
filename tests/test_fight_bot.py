"""The test bot plays the whole fight of a forest: it can be won, it can be lost, and nothing crashes."""

import importlib.util
from pathlib import Path

import pytest
import tcod.event

from pyreheart.game.creatures import PLAYER
from pyreheart.game.game import NO_MONSTER_LEFT
from pyreheart.ui.map_screen import MapScreen

FOREST = (33, 73)  # the forest nearest to where the journey of world 1 begins


def tool(name: str):
    """A script from the tools folder, as a module."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent.parent / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fight_bot = tool("fight_bot")


@pytest.fixture(scope="module")
def screen():
    return MapScreen(seed=1, weather_number=1, real_time=lambda: 0.0)


@pytest.mark.parametrize("hour", [12, 24])
def test_the_bot_wins_the_whole_fight_of_a_forest(screen, hour):
    fight_bot.enter(screen, FOREST, hour)
    game = screen.game
    assert len(game.monsters) == 9 and game.part_of_day == ("day" if hour == 12 else "night")
    how, turns, bot = fight_bot.play(screen)
    assert how == "won" and game.monsters == [] and len(game.corpses) == 9
    assert game.messages[-1] == NO_MONSTER_LEFT and not game.in_a_fight
    assert game.hero.life > 0 and turns < 1000
    # It fought with everything a player has to fight with.
    assert {"walk", "shot", "reload", "blow"} <= set(bot.did)


def test_a_bot_that_never_drinks_and_never_shoots_falls_and_tries_again(screen):
    fight_bot.enter(screen, FOREST, 24)
    game = screen.game
    bot = fight_bot.Bot(screen, drinks=False, shoots=False, camp_first=True)
    turns = 0
    while game.monsters and not game.fallen and turns < 1000:
        bot.turn()
        turns += 1
    assert game.fallen and game.hero.life <= 0 and game.hero.potions == 3
    # Nothing the bot does counts any more, until it tries again.
    now = game.timeline.now
    bot.turn()
    assert game.timeline.now == now
    screen.handle_event(
        tcod.event.KeyDown(
            scancode=tcod.event.Scancode.UNKNOWN, sym=tcod.event.KeySym.RETURN, mod=tcod.event.Modifier.NONE
        )
    )
    assert not game.fallen and game.hero.life == PLAYER.life and game.hero.potions == 3
    assert len(game.monsters) == 9 and game.corpses == [] and game.hero.place == game.local.arrival
