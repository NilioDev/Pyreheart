"""Crowns are rounded with quarter blocks; pointed crowns keep their points."""

from pyreheart.local.trees import _GIANT, _ROUND, _SMALL_ROUND, _STAR, CROWNS, TreeKind, rounder


def test_a_round_crown_gets_quarter_blocks_at_its_corners_and_keeps_its_trunk_and_size():
    small = rounder(_SMALL_ROUND)
    assert small == ("▗█▖", "█T█", "▝█▘")
    giant = rounder(_GIANT)
    assert len(giant) == len(_GIANT) and len(giant[0]) == len(_GIANT[0])
    assert sum(line.count("T") for line in giant) == 1
    assert giant[3].index("T") == _GIANT[3].index("T")


def test_the_crowns_in_the_game_are_the_rounded_ones():
    assert rounder(_ROUND) in CROWNS[TreeKind.OAK]
    assert _ROUND not in CROWNS[TreeKind.OAK]


def test_a_spruce_keeps_its_star():
    assert CROWNS[TreeKind.TALL_SPRUCE] == (_STAR,)
