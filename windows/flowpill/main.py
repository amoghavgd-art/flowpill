"""FlowPill desktop entrypoint tying pill, hotkey, recorder, Gemini, and auto-paste."""

from __future__ import annotations

import threading
import tkinter as tk

from .audio_recorder import AudioRecorder
from .config import ConfigStore, FlowPillConfig, TONE_MODES
from .gemini_client import GeminiError, transcribe_and_polish
from .hotkey import HotkeyManager
from .paster import paste_text
from .ui_pill import FloatingPill
from .ui_settings import SettingsWindow


class FlowPillApp:
    def __init__(self) -> None:
        self.store = ConfigStore()
        self.config: FlowPillConfig = self.store.load()
        self.recorder = AudioRecorder()
        self._busy = False

        self.root = tk.Tk()
        self.pill = FloatingPill(
            root=self.root,
            on_toggle_record=self.toggle_recording,
            on_open_settings=self.open_settings,
            on_cycle_tone=self.cycle_tone,
            on_position_changed=self._save_position,
            initial_pos=(self.config.pill_x, self.config.pill_y),
            initial_tone=self.config.tone_mode,
        )
        self.settings = SettingsWindow(
            parent=self.root,
            config=self.config,
            on_save=self._on_settings_saved,
            on_clear_history=self._clear_history,
        )
        self.hotkeys = HotkeyManager(
            on_start=lambda: self.root.after(0, self.start_recording),
            on_stop=lambda: self.root.after(0, self.stop_and_polish),
            on_toggle=lambda: self.root.after(0, self.toggle_recording),
        )

        self._bind_hotkey()

        # First-run convenience: open settings if no key configured yet
        if not self.config.gemini_api_key:
            self.pill.set_state("error", "Add API Key")
            self.root.after(300, self.open_settings)

    def _bind_hotkey(self) -> None:
        try:
            self.hotkeys.start(self.config.hotkey, self.config.hotkey_mode)
        except Exception:
            # Hotkey library may fail in headless environments or invalid combo
            self.pill.set_state("error", "Bad hotkey")

    def _save_position(self, x: int, y: int) -> None:
        self.config.pill_x = x
        self.config.pill_y = y
        self.store.save(self.config)

    def _on_settings_saved(self, cfg: FlowPillConfig) -> None:
        self.config = cfg
        self.store.save(self.config)
        self.pill.set_tone(self.config.tone_mode)
        self.pill.set_state("idle")
        self._bind_hotkey()

    def _clear_history(self) -> None:
        self.config.history = []
        self.store.save(self.config)

    def cycle_tone(self) -> None:
        idx = TONE_MODES.index(self.config.tone_mode) if self.config.tone_mode in TONE_MODES else 0
        self.config.tone_mode = TONE_MODES[(idx + 1) % len(TONE_MODES)]
        self.store.save(self.config)
        self.pill.set_tone(self.config.tone_mode)

    def open_settings(self) -> None:
        self.settings.show()

    def toggle_recording(self) -> None:
        if self.recorder.is_recording:
            self.stop_and_polish()
        else:
            self.start_recording()

    def start_recording(self) -> None:
        if self._busy or self.recorder.is_recording:
            return
        if not self.config.gemini_api_key:
            self.pill.set_state("error", "Add API Key")
            self.open_settings()
            return
        try:
            self.recorder.start()
            self.pill.set_state("listening")
        except Exception as exc:
            self.pill.set_state("error", "Mic error")
            print(f"[FlowPill] Microphone error: {exc}")

    def stop_and_polish(self) -> None:
        if not self.recorder.is_recording or self._busy:
            return
        self._busy = True
        wav_bytes, duration = self.recorder.stop()
        if not wav_bytes:
            self._busy = False
            self.pill.set_state("idle")
            return

        self.pill.set_state("thinking")

        def _worker() -> None:
            try:
                text, model_used = transcribe_and_polish(wav_bytes, self.config)
                if not text:
                    self.root.after(0, lambda: self.pill.set_state("idle", "No speech"))
                    self.root.after(1800, lambda: self.pill.set_state("idle"))
                    return

                self.config.add_history(
                    text=text,
                    tone_mode=self.config.tone_mode,
                    duration_sec=duration,
                    model=model_used,
                )
                self.store.save(self.config)

                pasted = paste_text(text, restore_clipboard=self.config.restore_clipboard)
                status_key = "pasted" if pasted else "copied"
                self.root.after(0, lambda: self.pill.set_state(status_key))
                self.root.after(2000, lambda: self.pill.set_state("idle"))
            except GeminiError as exc:
                print(f"[FlowPill] Gemini error: {exc}")
                self.root.after(0, lambda: self.pill.set_state("error", "API Error"))
                self.root.after(2600, lambda: self.pill.set_state("idle"))
            except Exception as exc:
                print(f"[FlowPill] Unexpected error: {exc}")
                self.root.after(0, lambda: self.pill.set_state("error", "Error"))
                self.root.after(2400, lambda: self.pill.set_state("idle"))
            finally:
                self._busy = False

        threading.Thread(target=_worker, daemon=True).start()

    def run(self) -> None:
        try:
            self.root.mainloop()
        finally:
            self.hotkeys.stop()


def main() -> None:
    FlowPillApp().run()


if __name__ == "__main__":
    main()
