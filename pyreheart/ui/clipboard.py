"""The clipboard of the desktop: where a copied text waits until it is pasted."""


def copy_to_clipboard(text: str) -> bool:
    """Put a text on the clipboard. Returns False when that did not work.

    It works only while the window of the game is open: the window is what
    hands the text to the desktop.
    """
    try:
        from tcod.cffi import lib

        return bool(lib.SDL_SetClipboardText(text.encode("utf-8")))
    except (ImportError, AttributeError):  # this tcod has no clipboard: the caller has another way
        return False
