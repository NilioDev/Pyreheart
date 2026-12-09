"""Small helpers for questions about grids: distances and connected areas."""

from collections import deque

import numpy as np

_FAR = 10**9


def distance_from(mask: np.ndarray) -> np.ndarray:
    """Distance in cells from every cell to the nearest cell where ``mask`` is True.

    A straight step counts as 1 and a diagonal step as 1.4. We calculate with
    the whole numbers 5 and 7 and divide by 5 at the end, so the answer is
    exactly the same on every computer.
    """
    distance = np.where(mask, 0, _FAR).astype(np.int64)
    while True:
        padded = np.pad(distance, 1, constant_values=_FAR)
        nearest = np.minimum.reduce(
            [
                padded[:-2, 1:-1] + 5, padded[2:, 1:-1] + 5,
                padded[1:-1, :-2] + 5, padded[1:-1, 2:] + 5,
                padded[:-2, :-2] + 7, padded[2:, :-2] + 7,
                padded[:-2, 2:] + 7, padded[2:, 2:] + 7,
            ]
        )  # fmt: skip
        shorter = np.minimum(distance, nearest)
        if np.array_equal(shorter, distance):
            return distance / 5.0
        distance = shorter


def connected_to_edge(mask: np.ndarray) -> np.ndarray:
    """Return the cells of ``mask`` that can be reached from the edge of the grid.

    Used to tell the ocean (reaches the edge) from water enclosed by land.
    """
    reached = np.zeros_like(mask)
    reached[0, :] = mask[0, :]
    reached[-1, :] = mask[-1, :]
    reached[:, 0] = mask[:, 0]
    reached[:, -1] = mask[:, -1]
    while True:
        padded = np.pad(reached, 1, constant_values=False)
        grown = mask & (
            reached | padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
        )
        if np.array_equal(grown, reached):
            return reached
        reached = grown


def area_sizes(mask: np.ndarray) -> np.ndarray:
    """Return for every cell of ``mask`` the size of the connected area it is in.

    Cells are connected when they touch side to side, not corner to corner.
    Cells outside the mask get 0. With land as the mask, this tells for
    every region how large the continent or island is that it belongs to.
    """
    width, height = mask.shape
    sizes = np.zeros(mask.shape, dtype=np.int64)
    seen = np.zeros_like(mask)
    for start_x, start_y in zip(*np.nonzero(mask)):
        if seen[start_x, start_y]:
            continue
        # Walk outwards from this cell to every cell connected to it.
        area = [(int(start_x), int(start_y))]
        seen[start_x, start_y] = True
        queue = deque(area)
        while queue:
            x, y = queue.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < width and 0 <= ny < height and mask[nx, ny] and not seen[nx, ny]:
                    seen[nx, ny] = True
                    area.append((nx, ny))
                    queue.append((nx, ny))
        for x, y in area:
            sizes[x, y] = len(area)
    return sizes


def largest_area_size(mask: np.ndarray) -> int:
    """Return the number of cells in the largest connected area of ``mask``."""
    return int(area_sizes(mask).max())


# The eight ways to step from a cell: the four straight ones first.
STEPS = ((0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (1, 1), (-1, 1), (-1, -1))


def can_step(open_cells: np.ndarray, x: int, y: int, step_x: int, step_y: int) -> bool:
    """True when one can step from the cell (x, y) to its neighbour.

    The neighbour must be open. A diagonal step also needs room: it cannot
    squeeze between two closed cells that touch corner to corner, or a chain
    of mountains drawn diagonally would not be a wall.
    """
    width, height = open_cells.shape
    next_x, next_y = x + step_x, y + step_y
    if not (0 <= next_x < width and 0 <= next_y < height) or not open_cells[next_x, next_y]:
        return False
    if step_x != 0 and step_y != 0:
        return bool(open_cells[next_x, y] or open_cells[x, next_y])
    return True


def walking_areas(open_cells: np.ndarray) -> np.ndarray:
    """Number the areas of open cells that can be walked without leaving them.

    Closed cells get 0, the first area 1, the next 2 and so on. Two cells are
    in the same area when one can be reached from the other with the steps
    that ``can_step`` allows.
    """
    areas = np.zeros(open_cells.shape, dtype=np.int32)
    count = 0
    for start_x, start_y in zip(*np.nonzero(open_cells)):
        if areas[start_x, start_y]:
            continue
        count += 1
        areas[start_x, start_y] = count
        queue = deque([(int(start_x), int(start_y))])
        while queue:
            x, y = queue.popleft()
            for step_x, step_y in STEPS:
                next_x, next_y = x + step_x, y + step_y
                if can_step(open_cells, x, y, step_x, step_y) and not areas[next_x, next_y]:
                    areas[next_x, next_y] = count
                    queue.append((next_x, next_y))
    return areas
