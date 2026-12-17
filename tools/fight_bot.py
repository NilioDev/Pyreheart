"""A test bot that plays the whole fight of a forest: the pack with its shaman, the camp, the loose wolves.

Run it to see whether the fights of a forest can be won, and that the game
does not crash on the way:

    python tools/fight_bot.py              # six forests of world 1, at noon and at midnight
    python tools/fight_bot.py 12           # twelve forests
    python tools/fight_bot.py 12 6,18      # twelve forests, at six in the morning and six in the evening

For every forest it tells how the fight ended, how much life and how many
potions the bot had left, and what it did how often.

The bot plays through the real screen, with the keys a player has. It is
no clever player. Every turn it follows a fixed list, the first rule that
fits:

 1. Step off the cells of a heavy blow that is about to land.
 2. Walk out of a fire.
 3. Drink a potion when life is low and there is one left.
 4. Break a chant in sight with the crossbow (or reload for it when there is time).
 5. Throw a ball of fire when it catches two monsters or more and not the player.
 6. Sweep when two or more monsters stand next to the player.
 7. Strike a monster next to the player, the weakest first.
 8. Shoot whoever can be shot: a shaman first, then an archer, then the nearest.
 9. Reload while someone is in sight and nobody is close.
10. Wait for a fast hunter that is on its way.
11. Walk to the nearest monster in sight.
12. Nobody in sight: walk to the nearest monster of the map. Here the bot
    cheats: it knows where they are. A player has to look for them.
"""

import sys

import numpy as np

from pyreheart.game.creatures import Mood
from pyreheart.local.forest import ENTERABLE_BIOMES
from pyreheart.ui.map_screen import MapScreen

DRINK_AT = 14  # the bot drinks when it has this much life left, or less
AROUND = ((0, -1), (1, 0), (0, 1), (-1, 0), (-1, -1), (1, -1), (1, 1), (-1, 1))


MOST_WAITS = 30  # turns in a row the bot waits for a hunter before it goes to it


def far(a: tuple[int, int], b: tuple[int, int]) -> int:
    """How many steps two places are apart."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


class Bot:
    """Plays one forest through a screen. ``turn`` does one thing and returns what it did.

    ``drinks`` False: it never drinks a potion. ``shoots`` False: it never
    uses the crossbow. ``camp_first``: with nobody in sight it goes to the
    camp first. These make a fight harder or pick what a film shows.
    """

    def __init__(
        self, screen: MapScreen, drinks: bool = True, camp_first: bool = False, shoots: bool = True
    ) -> None:
        self.screen, self.game = screen, screen.game
        self.drinks, self.camp_first, self.shoots = drinks, camp_first, shoots
        self.did: dict[str, int] = {}
        self.waited = 0  # turns in a row it waited for a fast hunter to come

    def turn(self) -> str:
        what = self._turn()
        self.waited = self.waited + 1 if what == "wait" else 0
        self.did[what] = self.did.get(what, 0) + 1
        return what

    def _free(self, x: int, y: int) -> bool:
        game = self.game
        return game.local.can_stand(x, y) and game.creature_at(x, y) is None and not game.burns_at((x, y))

    def _step_towards(self, goal) -> bool:
        """One step of the shortest way to a place, around whoever stands in it."""
        game, hero = self.game, self.game.hero
        way = game.way_between(hero.place, goal)
        if way and self._free(*way[0]):
            self.screen.walk(way[0][0] - hero.x, way[0][1] - hero.y)
            return True
        # Someone is in the way: any free step that brings the player closer.
        steps = sorted(AROUND, key=lambda step: far((hero.x + step[0], hero.y + step[1]), goal))
        for step_x, step_y in steps[:3]:
            if self._free(hero.x + step_x, hero.y + step_y):
                self.screen.walk(step_x, step_y)
                return True
        return False

    def _turn(self) -> str:
        game, screen, hero = self.game, self.screen, self.game.hero
        danger = {cell for blow in game.raised for cell in blow.cells}
        if any(hero.place in blow.cells and game.actions_before(blow) <= 1 for blow in game.raised):
            attackers = [blow.attacker for blow in game.raised]
            best = None
            for step_x, step_y in AROUND:
                x, y = hero.x + step_x, hero.y + step_y
                if (x, y) in danger or not self._free(x, y):
                    continue
                score = sum(attacker.next_to(x, y) for attacker in attackers)
                if best is None or score > best[0]:
                    best = (score, step_x, step_y)
            if best is not None:
                screen.walk(best[1], best[2])
                return "dodge"
        if game.burns_at(hero.place):
            for step_x, step_y in AROUND:
                if self._free(hero.x + step_x, hero.y + step_y):
                    screen.walk(step_x, step_y)
                    return "out of the fire"
        if self.drinks and hero.life <= DRINK_AT and hero.potions:
            screen.drink()
            return "potion"
        near = [monster for monster in game.monsters if monster.next_to(*hero.place)]
        chants = game.chants_in_sight
        if chants and self.shoots:
            caster = chants[0].caster
            if hero.loaded and caster in game.can_be_shot:
                game.target = caster
                screen.fire()
                return "break a chant"
            if not hero.loaded and not near and game.actions_before(chants[0]) >= 3:
                screen.fire()
                return "reload"
        if game.fireball_ready_in == 0:
            best = None
            for monster in game._within_reach_of(hero.kind.fireball):
                if far(monster.place, hero.place) <= 2:
                    continue  # the blast would catch the player too
                caught = sum(far(other.place, monster.place) <= 1 for other in game.monsters)
                if best is None or caught > best[0]:
                    best = (caught, monster)
            if best is not None and best[0] >= 2:
                game.target = best[1]
                screen.throw_fireball()
                return "fireball"
        if len(near) >= 2:
            screen.sweep()
            return "sweep"
        if near:
            prey = min(near, key=lambda monster: monster.life)
            screen.walk(prey.x - hero.x, prey.y - hero.y)
            return "blow"
        can_be_shot = game.can_be_shot if self.shoots else []
        if hero.loaded and can_be_shot:
            first = {"s": 0, "a": 1}
            game.target = min(
                can_be_shot, key=lambda monster: (first.get(monster.kind.letter, 2), far(monster.place, hero.place))
            )
            screen.fire()
            return "shot"
        seen = sorted(game.monsters_in_sight, key=lambda monster: far(monster.place, hero.place))
        if not hero.loaded and seen and self.shoots:
            screen.fire()
            return "reload"
        hunters = [monster for monster in game.monsters if monster.mood is not Mood.WANDERING]
        # A fast hunter close by comes to the player: wait for it. But not for ever: one that is
        # stuck (in a narrow pocket, behind another monster) does not come, so then go to it.
        fast_and_close = any(monster.kind.step_ticks < 100 and far(monster.place, hero.place) <= 12 for monster in hunters)
        if fast_and_close and self.waited < MOST_WAITS:
            screen.wait()
            return "wait"
        goals = seen or hunters
        if not goals:
            if not hero.loaded and self.shoots:
                screen.fire()
                return "reload"
            rest = game.monsters
            if self.camp_first and game.local.camp is not None:
                of_camp = [monster for monster in rest if monster.home is not None]
                rest = of_camp or rest
            goals = sorted(rest, key=lambda monster: far(monster.place, hero.place))
        if goals and self._step_towards(goals[0].place):
            return "walk"
        screen.wait()
        return "wait"


def forests_of(world, count: int) -> list[tuple[int, int]]:
    """Regions of the world that are forest, spread over the whole world: ``count`` of them at most."""
    xs, ys = np.nonzero(np.isin(world.biome, [int(biome) for biome in ENTERABLE_BIOMES]))
    picks = range(0, len(xs), max(1, len(xs) // count))
    return [(int(xs[number]), int(ys[number])) for number in picks][:count]


def enter(screen: MapScreen, region: tuple[int, int], hour: float) -> None:
    """Put the player in a forest region at an hour of the day, and walk into it."""
    game = screen.game
    if game.on_local_map:
        game.leave_region()  # the screen's own way out does not work for whoever has fallen
    game.player_x, game.player_y = region
    game.clock.advance((int(hour * 60) - game.clock.minutes) % (24 * 60))
    screen.enter()
    screen.animate = False


def play(screen: MapScreen, most_turns: int = 4000, drinks: bool = True) -> tuple[str, int, Bot]:
    """Let a bot play the forest the player is in until it has won or fallen.

    Returns how it ended ("won", "fallen", or "not done" when the turns ran
    out), how many turns it took, and the bot.
    """
    bot = Bot(screen, drinks)
    game = screen.game
    turns = 0
    while game.monsters and not game.fallen and turns < most_turns:
        bot.turn()
        turns += 1
    how = "fallen" if game.fallen else ("won" if not game.monsters else "not done")
    return how, turns, bot


def stats(count: int, hours: list[float]) -> None:
    """Play ``count`` forests of world 1 at each of these hours, and tell how every fight ended."""
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: 0.0)
    regions = forests_of(screen.game.world, count)
    won = 0
    for region in regions:
        for hour in hours:
            enter(screen, region, hour)
            game = screen.game
            how, turns, bot = play(screen)
            won += how == "won"
            left = "".join(monster.kind.letter for monster in game.monsters)
            did = " ".join(f"{name} {times}" for name, times in sorted(bot.did.items(), key=lambda item: -item[1]))
            print(f"{region} {hour:>4}h {how:8} life {max(0, game.hero.life):2}/40 potions {game.hero.potions} "
                  f"turns {turns:4} beats {game.timeline.now // 100:4} left [{left}]  {did}", flush=True)
    print(f"won {won} of {len(regions) * len(hours)}")


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    hours = [float(hour) for hour in sys.argv[2].split(",")] if len(sys.argv) > 2 else [12, 24]
    stats(count, hours)
