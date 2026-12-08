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
