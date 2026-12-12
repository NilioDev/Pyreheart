"""What the player can see on a local map.

Sight goes in straight lines from the player. Tree trunks, walls and pillars
block it: behind them lies a shadow where the player sees nothing. A wall
throws its shadow as far as the eye reaches. A trunk is thin: its shadow is
short, a few cells right behind it, and further on the player looks past it.
Without that every far trunk would cut a long dark streak through the forest. Crowns,
bushes, fallen trees and water do not block sight: the map is seen from
above, and you can look past a fallen tree.

How far the player sees depends on the light. In full day the whole screen
is in sight; at night only a small circle around the player, as far as the
lantern reaches and a little beyond in the moonlight.

What the player has seen once is remembered: it stays on the screen, dimmed,
as the player last saw it.

Monsters see by the same rules (``line_of_sight``). Because a trunk hides
only what stands close behind it, whoever stands behind a tree sees further
than they are seen: a tree is a place to hide, for the player and for a wolf.
"""

import numpy as np
import tcod.los
import tcod.map
from tcod import libtcodpy

from pyreheart.local.local_map import GROUND_RULES, Ground, LocalMap

# Ground that blocks sight (see GROUND_RULES in local_map.py).
OPAQUE = tuple(ground for ground, rule in GROUND_RULES.items() if not rule.sight)
# Of those, all but the trunk hide everything behind them.
HIDES_ALL = tuple(ground for ground in OPAQUE if ground is not Ground.TRUNK)
# How far the player sees, in cells: in full day, and in the darkest night.
# In twilight it lies in between.
DAY_SIGHT = 60
NIGHT_SIGHT = 8
# How many cells behind a trunk its shadow reaches.
TRUNK_SHADOW = 4


def sight_radius(daylight: float) -> int:
    """How many cells far the player sees in this much daylight (0.0 night to 1.0 day)."""
    daylight = min(max(daylight, 0.0), 1.0)
    return round(NIGHT_SIGHT + (DAY_SIGHT - NIGHT_SIGHT) * daylight**2)


def transparency(local: LocalMap, opaque=OPAQUE) -> np.ndarray:
    """A grid that is True where sight passes through a cell."""
    return ~np.isin(local.ground, [int(ground) for ground in opaque])


def field_of_view(local: LocalMap, x: int, y: int, radius: int) -> np.ndarray:
    """Return a grid that is True for every cell the player at (x, y) can see.

    The walls of the cells that block sight are seen too: you see the trunk
    that throws the shadow. A trunk hides only the cells close behind it.
    """
    everything = _fov(transparency(local), x, y, radius)
    past_trunks = _fov(transparency(local, HIDES_ALL), x, y, radius)
    behind = np.argwhere(past_trunks & ~everything)
    trunks = np.argwhere(everything & (local.ground == int(Ground.TRUNK)))
    if len(behind) and len(trunks):
        shadowed = _in_a_trunk_shadow(behind, trunks, x, y)
        everything[tuple(behind[~shadowed].T)] = True
    elif len(behind):
        everything[tuple(behind.T)] = True
    return everything


def _in_a_trunk_shadow(cells: np.ndarray, trunks: np.ndarray, x: int, y: int) -> np.ndarray:
    """For each cell, whether it lies in the short shadow behind one of the trunks."""
    cell = cells - (x, y)
    trunk = trunks - (x, y)
    cell_distance = np.hypot(cell[:, 0], cell[:, 1])[:, None]
    trunk_distance = np.hypot(trunk[:, 0], trunk[:, 1])[None, :]
    cell_angle = np.arctan2(cell[:, 1], cell[:, 0])[:, None]
    trunk_angle = np.arctan2(trunk[:, 1], trunk[:, 0])[None, :]
    turn = np.abs((cell_angle - trunk_angle + np.pi) % (2 * np.pi) - np.pi)
    # A trunk is one cell wide: it hides the narrow cone behind it.
    width = np.arctan2(0.5, np.maximum(trunk_distance, 0.5))
    behind = (cell_distance > trunk_distance) & (cell_distance - trunk_distance <= TRUNK_SHADOW)
    return (behind & (turn <= width)).any(axis=1)


def _fov(transparent: np.ndarray, x: int, y: int, radius: int) -> np.ndarray:
    return tcod.map.compute_fov(
        transparent,
        (x, y),
        radius=radius,
        light_walls=True,
        algorithm=libtcodpy.FOV_SYMMETRIC_SHADOWCAST,
    )


def line_of_sight(local: LocalMap, eye: tuple[int, int], target: tuple[int, int]) -> bool:
    """True when someone at ``eye`` can see the cell ``target``, however far it is.

    The rules are those of ``field_of_view``, along one straight line: a
    wall or a pillar on the line blocks it, a trunk only when the target
    stands close behind it.
    """
    between = tcod.los.bresenham(eye, target)[1:-1]
    for x, y in between.tolist():
        ground = Ground(int(local.ground[x, y]))
        if ground in HIDES_ALL:
            return False
        if ground is Ground.TRUNK and np.hypot(target[0] - x, target[1] - y) <= TRUNK_SHADOW:
            return False
    return True


# Ground that gives cover: a shot does not fly past it.
STOPS_A_SHOT = tuple(ground for ground, rule in GROUND_RULES.items() if not rule.shot)


def cells_between(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    """The cells on the straight line from ``start`` to ``end``: without ``start``, with ``end``.

    The line from A to B runs through the same cells as the line from B to
    A, so whoever can shoot the other can be shot back.
    """
    if start == end:
        return []
    first, last = sorted((start, end))
    cells = [tuple(cell) for cell in tcod.los.bresenham(first, last).tolist()]
    if first != start:
        cells.reverse()
    return cells[1:]


def line_of_fire(local: LocalMap, start: tuple[int, int], target: tuple[int, int]) -> list[tuple[int, int]] | None:
    """The cells a shot flies through from ``start`` to ``target``, the target last.

    None when ground that gives cover stands on the line: a trunk, a wall,
    a pillar, a rock or the edge of a drop. A shot flies over low things,
    such as a bush or a fallen tree.
    """
    cells = cells_between(start, target)
    if any(local.ground_at(x, y) in STOPS_A_SHOT for x, y in cells[:-1]):
        return None
    return cells
