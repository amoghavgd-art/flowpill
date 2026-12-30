"""Settings, Personal Dictionary, and 20-entry History window for FlowPill."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from .config import FlowPillConfig, TONE_MODES


class SettingsWindow:
    def __init__(
        self,
        parent: tk.Tk,
        config: FlowPillConfig,
        on_save: Callable[[FlowPillConfig], None],
        on_clear_history: Callable[[], None],
    ) -> None:
        self.parent = parent
        self.config = config
        self.on_save = on_save
        self.on_clear_history = on_clear_history
        self._win: tk.Toplevel | None = None

    def show(self) -> None:
        if self._win is not None and self._win.winfo_exists():
            self._win.deiconify()
            self._win.lift()
            self._win.focus_force()
            return

        win = tk.Toplevel(self.parent)
        self._win = win
        win.title("FlowPill Settings")
        win.geometry("540x560")
        win.minsize(480, 480)
        win.attributes("-topmost", True)
        win.configure(bg="#f7f7f9")

        notebook = ttk.Notebook(win)
        notebook.pack(fill="both", expand=True, padx=12, pady=(12, 8))

        # --- Tab 1: General ---
        general = ttk.Frame(notebook, padding=14)
        notebook.add(general, text="General")

        ttk.Label(general, text="Gemini API Key (saved locally only, never hardcoded):").pack(
            anchor="w"
        )
        key_var = tk.StringVar(value=self.config.gemini_api_key)
        key_entry = ttk.Entry(general, textvariable=key_var, show="•")
        key_entry.pack(fill="x", pady=(4, 2))

        show_key_var = tk.BooleanVar(value=False)

        def _toggle_show():
            key_entry.configure(show="" if show_key_var.get() else "•")

        ttk.Checkbutton(
            general, text="Show API key", variable=show_key_var, command=_toggle_show
        ).pack(anchor="w", pady=(0, 10))

        row = ttk.Frame(general)
        row.pack(fill="x", pady=(0, 10))

        left = ttk.Frame(row)
        left.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Label(left, text="Tone Mode:").pack(anchor="w")
        tone_var = tk.StringVar(value=self.config.tone_mode)
        ttk.Combobox(
            left, textvariable=tone_var, values=TONE_MODES, state="readonly"
        ).pack(fill="x", pady=(4, 0))

        right = ttk.Frame(row)
        right.pack(side="left", fill="x", expand=True)
        ttk.Label(right, text="Gemini Model:").pack(anchor="w")
        model_var = tk.StringVar(value=self.config.model)
        ttk.Entry(right, textvariable=model_var).pack(fill="x", pady=(4, 0))

        hk_row = ttk.Frame(general)
        hk_row.pack(fill="x", pady=(0, 10))

        hk_left = ttk.Frame(hk_row)
        hk_left.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Label(hk_left, text="Global Hotkey (e.g. ctrl+alt+space):").pack(anchor="w")
        hotkey_var = tk.StringVar(value=self.config.hotkey)
        ttk.Entry(hk_left, textvariable=hotkey_var).pack(fill="x", pady=(4, 0))

        hk_right = ttk.Frame(hk_row)
        hk_right.pack(side="left", fill="x", expand=True)
        ttk.Label(hk_right, text="Hotkey Mode:").pack(anchor="w")
        mode_var = tk.StringVar(value=self.config.hotkey_mode)
        ttk.Combobox(
            hk_right,
            textvariable=mode_var,
            values=["toggle", "hold"],
            state="readonly",
        ).pack(fill="x", pady=(4, 0))

        restore_var = tk.BooleanVar(value=self.config.restore_clipboard)
        ttk.Checkbutton(
            general,
            text="Restore previous clipboard contents after pasting",
            variable=restore_var,
        ).pack(anchor="w", pady=(0, 10))

        ttk.Label(general, text="Custom Context Prompt:").pack(anchor="w")
        ctx_text = tk.Text(general, height=6, wrap="word", font=("Segoe UI", 9))
        ctx_text.pack(fill="both", expand=True, pady=(4, 0))
        ctx_text.insert("1.0", self.config.custom_context)

        # --- Tab 2: Personal Dictionary ---
        dict_tab = ttk.Frame(notebook, padding=14)
        notebook.add(dict_tab, text="Dictionary")
        ttk.Label(
            dict_tab,
            text=(
                "One entry per line.\n"
                "• Spelling fix:  Amogh\n"
                "• Snippet expansion:  my email => name@example.com"
            ),
            justify="left",
        ).pack(anchor="w", pady=(0, 6))
        dict_text = tk.Text(dict_tab, height=14, wrap="word", font=("Consolas", 10))
        dict_text.pack(fill="both", expand=True)
        dict_text.insert("1.0", self.config.personal_dictionary)

        # --- Tab 3: History (Last 20) ---
        hist_tab = ttk.Frame(notebook, padding=14)
        notebook.add(hist_tab, text=f"History ({len(self.config.history)})")

        hist_list = tk.Text(hist_tab, wrap="word", font=("Segoe UI", 9))
        hist_list.pack(fill="both", expand=True, pady=(0, 8))

        def _populate_history() -> None:
            hist_list.configure(state="normal")
            hist_list.delete("1.0", "end")
            if not self.config.history:
                hist_list.insert("end", "No dictations yet. Press your hotkey or click the pill!")
            else:
                for idx, entry in enumerate(self.config.history, start=1):
                    ts = entry.get("timestamp", "")
                    tone = entry.get("tone_mode", "")
                    txt = entry.get("text", "")
                    hist_list.insert("end", f"{idx}. [{tone}] {ts}\n{txt}\n\n")
            hist_list.configure(state="disabled")

        _populate_history()

        def _clear_hist() -> None:
            self.on_clear_history()
            _populate_history()

        ttk.Button(hist_tab, text="Clear History", command=_clear_hist).pack(anchor="e")

        # --- Footer Save/Cancel ---
        footer = ttk.Frame(win, padding=(12, 0, 12, 12))
        footer.pack(fill="x")

        def _save_and_close() -> None:
            self.config.gemini_api_key = key_var.get().strip()
            self.config.tone_mode = tone_var.get().strip() or "Clean"
            self.config.model = model_var.get().strip() or "gemini-3.5-flash-lite"
            self.config.hotkey = hotkey_var.get().strip().lower() or "ctrl+alt+space"
            self.config.hotkey_mode = mode_var.get().strip() or "toggle"
            self.config.restore_clipboard = bool(restore_var.get())
            self.config.custom_context = ctx_text.get("1.0", "end").strip()
            self.config.personal_dictionary = dict_text.get("1.0", "end").strip()
            self.config.sanitize()
            self.on_save(self.config)
            messagebox.showinfo("FlowPill", "Settings saved locally!", parent=win)
            win.destroy()

        ttk.Button(footer, text="Save & Apply", command=_save_and_close).pack(side="right")
        ttk.Button(footer, text="Close", command=win.destroy).pack(side="right", padx=(0, 8))
