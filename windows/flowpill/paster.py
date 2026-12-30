"""Auto-paste text into the currently focused Windows text box with clipboard restore."""

from __future__ import annotations

import threading
import time


def paste_text(text: str, restore_clipboard: bool = True) -> bool:
    """
    Copy text to clipboard, simulate Ctrl+V, and optionally restore the previous clipboard.
    Returns True if paste simulation succeeded, False if it fell back to clipboard-only.
    """
    if not text:
        return False

    import pyperclip

    previous_clip = None
    if restore_clipboard:
        try:
            previous_clip = pyperclip.paste()
        except Exception:
            previous_clip = None

    pyperclip.copy(text)

    try:
        from pynput.keyboard import Controller, Key

        time.sleep(0.06)
        kb = Controller()
        kb.press(Key.ctrl)
        kb.press("v")
        kb.release("v")
        kb.release(Key.ctrl)

        if restore_clipboard and previous_clip is not None:
            def _restore() -> None:
                time.sleep(0.45)
                try:
                    pyperclip.copy(previous_clip)
                except Exception:
                    pass

            threading.Thread(target=_restore, daemon=True).start()
        return True
    except Exception:
        # Clipboard already has the text as a safe fallback
        return False
