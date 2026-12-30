"""Configurable global hotkey listener supporting tap-to-toggle and push-to-talk."""

from __future__ import annotations

import threading
from typing import Callable


def normalize_hotkey_for_pynput(hotkey_str: str) -> str:
    """Convert human string like 'ctrl+alt+space' into pynput format '<ctrl>+<alt>+<space>'."""
    specials = {
        "ctrl",
        "control",
        "alt",
        "shift",
        "cmd",
        "win",
        "super",
        "space",
        "tab",
        "enter",
        "esc",
        "f1",
        "f2",
        "f3",
        "f4",
        "f5",
        "f6",
        "f7",
        "f8",
        "f9",
        "f10",
        "f11",
        "f12",
    }
    tokens = [t.strip().lower() for t in hotkey_str.split("+") if t.strip()]
    converted = []
    for tok in tokens:
        if tok == "control":
            tok = "ctrl"
        elif tok == "win" or tok == "super":
            tok = "cmd"
        if tok in specials:
            converted.append(f"<{tok}>")
        else:
            converted.append(tok)
    return "+".join(converted) if converted else "<ctrl>+<alt>+<space>"


class HotkeyManager:
    def __init__(
        self,
        on_start: Callable[[], None],
        on_stop: Callable[[], None],
        on_toggle: Callable[[], None],
    ) -> None:
        self.on_start = on_start
        self.on_stop = on_stop
        self.on_toggle = on_toggle
        self._listener = None
        self._active_mode = "toggle"
        self._pressed = set()
        self._combo_down = False
        self._lock = threading.Lock()

    def start(self, hotkey_str: str, mode: str) -> None:
        self.stop()
        self._active_mode = mode
        from pynput import keyboard

        if mode == "toggle":
            pynput_combo = normalize_hotkey_for_pynput(hotkey_str)
            self._listener = keyboard.GlobalHotKeys({pynput_combo: self.on_toggle})
            self._listener.start()
            return

        # Push-to-talk (hold) mode: watch key press & release directly
        target_tokens = {
            t.strip().lower().replace("control", "ctrl")
            for t in hotkey_str.split("+")
            if t.strip()
        }

        def _token_for_key(key) -> str:
            if isinstance(key, keyboard.KeyCode) and key.char:
                return key.char.lower()
            name = getattr(key, "name", "") or ""
            name = name.lower()
            if name.startswith("ctrl"):
                return "ctrl"
            if name.startswith("alt"):
                return "alt"
            if name.startswith("shift"):
                return "shift"
            if name.startswith("cmd"):
                return "win"
            return name

        def _on_press(key):
            tok = _token_for_key(key)
            with self._lock:
                self._pressed.add(tok)
                if not self._combo_down and target_tokens.issubset(self._pressed):
                    self._combo_down = True
                    threading.Thread(target=self.on_start, daemon=True).start()

        def _on_release(key):
            tok = _token_for_key(key)
            with self._lock:
                self._pressed.discard(tok)
                if self._combo_down and tok in target_tokens:
                    self._combo_down = False
                    threading.Thread(target=self.on_stop, daemon=True).start()

        self._listener = keyboard.Listener(on_press=_on_press, on_release=_on_release)
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
        with self._lock:
            self._pressed.clear()
            self._combo_down = False
