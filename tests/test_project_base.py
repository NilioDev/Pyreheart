"""First tests: the grid, the font and headless screenshots."""

import numpy as np
from PIL import Image

from pyreheart import config
from pyreheart.render.screenshot import console_to_pixels, save_screenshot
from pyreheart.render.tileset import font_codepoints, load_tileset
from pyreheart.ui.test_screen import draw_test_screen, new_console
from pyreheart.ui.window import window_size_for_density


def test_grid_is_16_by_9():
    """The grid must have an exact 16:9 shape with square cells."""
    assert config.GRID_WIDTH * 9 == config.GRID_HEIGHT * 16
    assert (config.BASE_PIXEL_WIDTH, config.BASE_PIXEL_HEIGHT) == (640, 360)


def test_font_has_all_characters():
    """The font file is present and holds the 781 characters we expect."""
    codepoints = font_codepoints()
    assert len(codepoints) == 781
    for character in "@▲♣♠↑τ≈·'*,|/\\":
        assert ord(character) in codepoints, f"font is missing {character!r}"


def test_glyphs_are_pure_pixels():
    """Every tile is 8 x 8 and only fully on or fully off: no blurry edges."""
    tileset = load_tileset()
    for codepoint in font_codepoints():
        alpha = tileset[codepoint][:, :, 3]
        assert alpha.shape == (config.TILE_SIZE, config.TILE_SIZE)
        assert set(np.unique(alpha)) <= {0, 255}


def test_at_sign_matches_the_original_font():
    """The "@" must be the exact classic IBM CGA shape, pixel for pixel."""
    expected = [
        ".#####..",
        "##...##.",
        "##.####.",
        "##.####.",
        "##.####.",
        "##......",
        ".####...",
        "........",
    ]
    alpha = load_tileset()[ord("@")][:, :, 3]
    actual = ["".join("#" if value else "." for value in row) for row in alpha]
    assert actual == expected


def test_headless_render_has_the_right_size_and_colours():
    """A console becomes a 640 x 360 picture, with the colours we asked for."""
    console = new_console()
    console.clear(bg=(10, 20, 30))
    console.print(0, 0, "█", fg=(200, 100, 50))
    pixels = console_to_pixels(console)
    assert pixels.shape == (config.BASE_PIXEL_HEIGHT, config.BASE_PIXEL_WIDTH, 3)
    assert tuple(pixels[0, 0]) == (200, 100, 50)  # the full block fills its cell
    assert tuple(pixels[-1, -1]) == (10, 20, 30)  # empty cells show the background


def test_screenshot_is_saved_and_scaled(tmp_path):
    """Screenshots are real PNG files, enlarged by a whole number."""
    console = new_console()
    draw_test_screen(console)
    path = save_screenshot(console, tmp_path / "shots" / "test.png", scale=3)
    with Image.open(path) as image:
        assert image.format == "PNG"
        assert image.size == (config.BASE_PIXEL_WIDTH * 3, config.BASE_PIXEL_HEIGHT * 3)


def test_same_screen_gives_the_same_picture():
    """Drawing the same screen twice gives exactly the same pixels."""
    first, second = new_console(), new_console()
    draw_test_screen(first)
    draw_test_screen(second)
    assert np.array_equal(console_to_pixels(first), console_to_pixels(second))


def test_window_uses_whole_pixels_with_desktop_scaling():
    """With desktop scaling (125%, 150%, ...) the zoom in real pixels stays whole."""
    assert window_size_for_density(1.0) == (1280, 720)  # 2x, no scaling
    assert window_size_for_density(1.25) == (1024, 576)  # 1024 * 1.25 = 1280 real pixels, 2x
    assert window_size_for_density(1.5) == (1280, 720)  # 1280 * 1.5 = 1920 real pixels, 3x
    assert window_size_for_density(2.0) == (1280, 720)  # 2560 real pixels, 4x
    for density in (1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0):
        width, height = window_size_for_density(density)
        # The real pixels must be enough for a whole-number zoom of 640 x 360.
        zoom = int(width * density) // 640
        assert zoom >= 2
        assert int(height * density) // 360 == zoom
