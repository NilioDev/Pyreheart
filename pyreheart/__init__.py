"""Pyreheart: a turn-based ASCII roguelike.

The code is split into packages that each have one job (see ARCHITECTURE.md):

- ``render``: turns the state of the game into coloured characters on a grid.
- ``ui``: the window, menus and input.

Later milestones add ``worldgen`` (builds the world from a seed) and ``game``
(the rules). Those two never draw anything themselves.
"""

__version__ = "0.0.1"
