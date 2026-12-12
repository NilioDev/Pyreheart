"""What holds for every test.

Every message the game tells has to fit on one row of the messages panel.
Whatever test tells a message checks that along the way, so a new message
that is too long is caught by the test that first makes the game say it.
"""

import pytest

from pyreheart.game.game import Game

# The messages panel is 38 cells wide: a frame of one cell and one cell of room on both sides.
MESSAGE_FITS = 34


def pytest_configure(config):
    config.addinivalue_line("markers", "long_messages: this test tells messages that are too long on purpose")


@pytest.fixture(autouse=True)
def every_message_fits(request, monkeypatch):
    told: list[str] = []
    tell_again = Game._tell_again

    def listening(game, message):
        told.append(message)
        tell_again(game, message)

    monkeypatch.setattr(Game, "_tell_again", listening)
    yield
    if request.node.get_closest_marker("long_messages") is None:
        too_long = sorted({message for message in told if len(message) > MESSAGE_FITS})
        assert not too_long, f"too long for the messages panel ({MESSAGE_FITS} characters): {too_long}"
