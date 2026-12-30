"""Minimal always-on-top floating pill with animated mic status."""

from __future__ import annotations

import math
import tkinter as tk
from typing import Callable, Tuple

# Palette matching clean dark glass pill aesthetic
BG = "#141418"
BORDER = "#2c2c34"
TEXT_MAIN = "#f4f4f6"
TEXT_MUTED = "#9898a6"

STATE_META = {
    "idle": ("Ready", "#6b7280"),
    "listening": ("Listening…", "#ef4444"),
    "thinking": ("Polishing…", "#f59e0b"),
    "pasted": ("Pasted ✓", "#22c55e"),
    "copied": ("Copied ✓", "#38bdf8"),
    "error": ("Check key", "#f43f5e"),
}


class FloatingPill:
    """Compact draggable always-on-top floating pill using Tkinter."""

    WIDTH = 228
    HEIGHT = 48

    def __init__(
        self,
        root: tk.Tk,
        on_toggle_record: Callable[[], None],
        on_open_settings: Callable[[], None],
        on_cycle_tone: Callable[[], None],
        on_position_changed: Callable[[int, int], None],
        initial_pos: Tuple[int, int] = (-1, -1),
        initial_tone: str = "Clean",
    ) -> None:
        self.root = root
        self.on_toggle_record = on_toggle_record
        self.on_open_settings = on_open_settings
        self.on_cycle_tone = on_cycle_tone
        self.on_position_changed = on_position_changed

        self._state = "idle"
        self._tone = initial_tone
        self._custom_label = ""
        self._phase = 0.0
        self._drag_offset = (0, 0)
        self._moved = False

        root.title("FlowPill")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        try:
            root.attributes("-alpha", 0.96)
        except tk.TclError:
            pass
        root.configure(bg=BG)

        # Position bottom-center by default on Windows
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        x, y = initial_pos
        if x < 0 or y < 0 or x > screen_w - 60 or y > screen_h - 60:
            x = (screen_w - self.WIDTH) // 2
            y = screen_h - self.HEIGHT - 72
        root.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

        self.canvas = tk.Canvas(
            root,
            width=self.WIDTH,
            height=self.HEIGHT,
            bg=BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            bd=0,
            cursor="hand2",
        )
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", lambda _e: self.on_open_settings())

        self._tick()

    def set_state(self, state: str, label: str = "") -> None:
        self._state = state if state in STATE_META else "idle"
        self._custom_label = label
        self._draw()

    def set_tone(self, tone: str) -> None:
        self._tone = tone
        self._draw()

    def _on_press(self, event: tk.Event) -> None:
        self._drag_offset = (event.x, event.y)
        self._moved = False

    def _on_drag(self, event: tk.Event) -> None:
        dx = event.x - self._drag_offset[0]
        dy = event.y - self._drag_offset[1]
        if abs(dx) > 3 or abs(dy) > 3:
            self._moved = True
        nx = self.root.winfo_x() + dx
        ny = self.root.winfo_y() + dy
        self.root.geometry(f"+{nx}+{ny}")

    def _on_release(self, event: tk.Event) -> None:
        if self._moved:
            self.on_position_changed(self.root.winfo_x(), self.root.winfo_y())
            return

        # Hit zones: right-most gear icon opens settings, tone chip cycles tone, rest toggles mic
        if event.x >= self.WIDTH - 34:
            self.on_open_settings()
        elif self.WIDTH - 102 <= event.x < self.WIDTH - 34:
            self.on_cycle_tone()
        else:
            self.on_toggle_record()

    def _tick(self) -> None:
        self._phase += 0.25
        if self._state in ("listening", "thinking"):
            self._draw()
        self.root.after(60, self._tick)

    def _draw(self) -> None:
        c = self.canvas
        c.delete("all")

        label, dot_color = STATE_META.get(self._state, STATE_META["idle"])
        if self._custom_label:
            label = self._custom_label

        cy = self.HEIGHT // 2
        cx = 24

        # Animated indicator dot / equalizer bars
        if self._state == "listening":
            pulse = 10 + 4 * math.sin(self._phase * 1.4)
            c.create_oval(
                cx - pulse, cy - pulse, cx + pulse, cy + pulse, fill="#451a1d", outline=""
            )
            for i in range(-1, 2):
                h = 5 + 6 * abs(math.sin(self._phase * 1.8 + i * 0.9))
                bx = cx + i * 5
                c.create_line(bx, cy - h, bx, cy + h, fill=dot_color, width=2.2, capstyle="round")
        elif self._state == "thinking":
            r = 8
            start = (self._phase * 48) % 360
            c.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=start, extent=220, style="arc", outline=dot_color, width=2.5
            )
        else:
            c.create_oval(cx - 6, cy - 6, cx + 6, cy + 6, fill=dot_color, outline="")

        # Status text
        c.create_text(
            44,
            cy,
            text=label[:12],
            anchor="w",
            fill=TEXT_MAIN,
            font=("Segoe UI", 9, "bold"),
        )

        # Tone pill badge (tap to cycle)
        tone_short = {
            "Clean": "CLEAN",
            "Casual": "CHAT",
            "Pro Email": "EMAIL",
            "Prompt Mode": "PROMPT",
            "Bullets": "LIST",
        }.get(self._tone, self._tone[:5].upper())

        c.create_rectangle(
            self.WIDTH - 98, cy - 11, self.WIDTH - 36, cy + 11,
            fill="#23232c", outline="#383846", width=1
        )
        c.create_text(
            self.WIDTH - 67, cy,
            text=tone_short,
            fill=TEXT_MUTED,
            font=("Consolas", 7, "bold"),
        )

        # Gear button (tap for Settings)
        c.create_text(
            self.WIDTH - 19, cy,
            text="⚙",
            fill=TEXT_MUTED,
            font=("Segoe UI", 12),
        )
