"""How the wild life of a local map is drawn: the animals, the crows that circle, the birds that fly up.

The animals are letters in soft, natural colours (d deer, b boar, h hare,
f fox), lit like the monsters but never as bright, so a monster stands out
among them. Crows (c) circle above a place with a story and birds (v) fly up
where someone walks; both move in real time, like the water, while the game
waits for the player.
"""

import math

import numpy as np
import tcod.console

from pyreheart.game.wildlife import BAT, BIRD_COLOUR, IN_A_TREE, Carcass, Circle, Flight
from pyreheart.render.local_view import draw_creatures

CIRCLE_RADIUS = 2.6  # cells: how wide the crows circle
CIRCLE_TURNS = 0.12  # turns of the circle per second
FLIGHT_SECONDS = 1.8  # how long birds that fly up are seen
FLIGHT_SPEED = 9.0  # cells per second
FLIGHT_SPREAD = 0.9  # cells between two birds of a flock, across the way they fly
STILL_AT = 0.35  # where a flight is shown in a still picture, in seconds after it began
BIRD = "v"
CARCASS, CARCASS_COLOUR = "%", (128, 46, 40)  # what a hunter left of its prey
DARK_BIRD = (34, 34, 44)  # a bird against light ground or sky
LIGHT_BIRD = (150, 150, 166)  # ... and against dark ground


def paint_wildlife(
    console: tcod.console.Console,
    animals: list,
    circles: list[Circle],
    carcasses: list[Carcass],
    part_of_day: str,
    flights: list[tuple[Flight, float]],
    visible: np.ndarray,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    seconds: float,
) -> None:
    """Draw the animals in sight, the crows that circle and the birds that fly up.

    ``flights`` are the flights with the moment (in seconds) each began.
    Call this after ``light_local`` and before the monsters are drawn.
    """
    # What lives in a tree is only seen when it is about: an owl by day sleeps, still and hidden in its tree.
    seen = [
        animal for animal in animals
        if visible[animal.x, animal.y] and (animal.kind.likes != IN_A_TREE or part_of_day in animal.kind.about)
    ]  # fmt: skip
    draw_creatures(console, seen, camera_x, camera_y, x, y, width, height)

    def put(cell_x: float, cell_y: float, letter: str, colour, fade: float = 1.0) -> None:
        map_x, map_y = round(cell_x), round(cell_y)
        if not (0 <= map_x < visible.shape[0] and 0 <= map_y < visible.shape[1]) or not visible[map_x, map_y]:
            return
        screen_x, screen_y = x + map_x - camera_x, y + map_y - camera_y
        if not (x <= screen_x < x + width and y <= screen_y < y + height):
            return
        ground = console.rgb["bg"][screen_x, screen_y, :3].astype(np.float64)
        bird = np.array(colour if colour is not None else _against(ground), dtype=np.float64)
        shown = bird * fade + ground * (1.0 - fade)
        console.rgb["ch"][screen_x, screen_y] = ord(letter)
        console.rgb["fg"][screen_x, screen_y, :3] = np.round(shown).astype(np.uint8)

    for carcass in carcasses:
        put(carcass.x, carcass.y, CARCASS, CARCASS_COLOUR)
    for circle in circles:
        bats = circle.kind is BAT
        for number in range(circle.crows):
            angle = 2 * math.pi * (seconds * CIRCLE_TURNS + number / circle.crows)
            # Not all on one ring: every crow flies its own width.
            reach = CIRCLE_RADIUS * (0.75 + 0.5 * ((number * 0.37) % 1.0))
            if bats:
                # Bats flit: their circle wobbles and they go faster.
                angle *= 2.2
                reach *= 1.0 + 0.35 * math.sin(seconds * 5.0 + number)
            colour = circle.kind.colour if bats else None
            put(circle.x + reach * math.cos(angle), circle.y + reach * math.sin(angle), circle.kind.letter, colour)
    for flight, began in flights:
        age = seconds - began
        if not 0.0 <= age <= FLIGHT_SECONDS:
            continue
        fade = 1.0 - age / FLIGHT_SECONDS
        way_x, way_y = flight.way
        length = math.hypot(way_x, way_y)
        across = (-way_y / length, way_x / length)
        for number in range(flight.birds):
            side = (number - (flight.birds - 1) / 2) * FLIGHT_SPREAD
            # The birds of a flock do not keep pace: each a little quicker or slower.
            pace = FLIGHT_SPEED * (0.8 + 0.4 * ((number * 0.61) % 1.0))
            along = age * pace
            put(
                flight.x + way_x / length * along + across[0] * side * (1 + age),
                flight.y + way_y / length * along + across[1] * side * (1 + age),
                flight.letter if flight.crows else BIRD,
                None if flight.crows else BIRD_COLOUR,
                fade,
            )


def _against(ground: np.ndarray) -> tuple[int, int, int]:
    """A crow shows dark against light ground and light against dark ground."""
    return DARK_BIRD if ground @ np.array((0.30, 0.59, 0.11)) > 70 else LIGHT_BIRD
