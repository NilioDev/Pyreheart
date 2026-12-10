"""Who is next: the timeline, and how long an action takes a creature."""

import pytest

from pyreheart.game.creatures import PLAYER, TROLL, WOLF, Creature, Speed
from pyreheart.game.timeline import TICKS_PER_BEAT, Rank, Timeline, actions_before, beats


def taken(timeline, count):
    return [timeline.take_next() for _ in range(count)]


def test_whoever_is_ready_first_is_next_and_time_moves_along():
    timeline = Timeline()
    timeline.put("troll", 150, Rank.MONSTER)
    timeline.put("wolf", 60, Rank.MONSTER)
    assert timeline.take_next() == "wolf" and timeline.now == 60
    assert timeline.take_next() == "troll" and timeline.now == 150
    assert len(timeline) == 0


def test_a_fast_creature_acts_more_often_than_a_slow_one():
    timeline = Timeline()
    cost = {"player": 100, "wolf": 60, "troll": 150}
    for name in cost:
        timeline.put(name, cost[name], Rank.PLAYER if name == "player" else Rank.MONSTER)
    turns = {name: 0 for name in cost}
    while True:
        name = timeline.take_next()
        if timeline.now > 3000:  # thirty beats
            break
        turns[name] += 1
        timeline.put(name, cost[name], Rank.PLAYER if name == "player" else Rank.MONSTER)
    assert turns == {"player": 30, "wolf": 50, "troll": 20}


def test_at_the_same_moment_a_happening_comes_first_then_the_player_then_the_monsters():
    timeline = Timeline()
    timeline.put("second monster", 100, Rank.MONSTER)
    timeline.put("player", 100, Rank.PLAYER)
    timeline.put("first monster", 100, Rank.MONSTER)
    timeline.put("the blow lands", 100, Rank.HAPPENING)
    # Of the two monsters the one that was put on the timeline first comes first.
    assert taken(timeline, 4) == ["the blow lands", "player", "second monster", "first monster"]


def test_nothing_can_be_put_in_the_past():
    with pytest.raises(ValueError):
        Timeline().put("wolf", -1, Rank.MONSTER)


def test_someone_can_be_taken_off_the_timeline_and_asked_for():
    timeline = Timeline()
    timeline.put("wolf", 60, Rank.MONSTER)
    timeline.put("troll", 150, Rank.MONSTER)
    assert timeline.ticks_until("troll") == 150
    timeline.remove("wolf")
    assert timeline.ticks_until("wolf") is None
    assert timeline.take_next() == "troll"


def test_the_forecast_tells_who_comes_next_without_changing_anything():
    timeline = Timeline()
    timeline.put("player", 0, Rank.PLAYER)
    timeline.put("wolf", 30, Rank.MONSTER)
    timeline.put("the blow lands", 150, Rank.HAPPENING)
    pace = {"player": 100, "wolf": 60, "the blow lands": None}
    order = timeline.order_ahead(8, pace.get)
    # The wolf acts at 30, 90, 150 and 210, the player at 0, 100 and 200; at
    # 150 the blow lands just before the wolf acts.
    assert order == ["player", "wolf", "wolf", "player", "the blow lands", "wolf", "player", "wolf"]
    assert len(timeline) == 3 and timeline.now == 0


def test_a_countdown_counts_the_actions_that_still_fit():
    assert beats(150) == 1.5
    # A blow that lands in 2 beats leaves room for two ordinary actions ...
    assert actions_before(2 * TICKS_PER_BEAT) == 2
    # ... and so does one that lands in a beat and a half: the second action
    # starts before the blow lands.
    assert actions_before(150) == 2
    assert actions_before(100) == 1
    assert actions_before(250) == 3
    # Slow actions: only one of 150 ticks fits before a blow in 150 ticks.
    assert actions_before(150, ticks_per_action=150) == 1


def test_a_countdown_is_what_really_happens_on_the_timeline():
    """The player gets exactly ``actions_before`` actions before the blow lands."""
    for lands_in in (100, 150, 200, 250, 330):
        timeline = Timeline()
        timeline.put("the blow lands", lands_in, Rank.HAPPENING)
        timeline.put("player", 0, Rank.PLAYER)
        actions = 0
        while timeline.take_next() == "player":
            actions += 1
            timeline.put("player", TICKS_PER_BEAT, Rank.PLAYER)
        assert actions == actions_before(lands_in)


def test_speed_makes_an_action_take_shorter_or_longer():
    wolf = Creature(WOLF, 0, 0)
    assert wolf.step_ticks == 60
    wolf.speed[Speed.MOVE] = 150  # hastened: half as fast again
    assert wolf.step_ticks == 40
    player = Creature(PLAYER, 0, 0)
    assert player.step_ticks == TICKS_PER_BEAT
    player.speed[Speed.MOVE] = 70  # slowed
    assert player.step_ticks == 143
    # The three speeds stand apart: slow legs do not slow the sword arm.
    assert player.ticks_for(100, Speed.ATTACK) == 100
    assert Creature(TROLL, 0, 0).step_ticks == 150


def test_a_wolf_sees_further_in_the_dark_than_a_troll():
    wolf, troll = Creature(WOLF, 0, 0), Creature(TROLL, 0, 0)
    assert wolf.sight_in(1.0) == WOLF.sight and wolf.sight_in(0.0) == WOLF.night_sight
    assert wolf.sight_in(0.0) > troll.sight_in(0.0)
    assert troll.sight_in(1.0) > troll.sight_in(0.5) > troll.sight_in(0.0)
