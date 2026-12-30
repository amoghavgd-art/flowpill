"""Local BYOK configuration, tone modes, personal dictionary, and history."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

TONE_MODES: List[str] = [
    "Clean",
    "Casual",
    "Pro Email",
    "Prompt Mode",
    "Bullets",
]

DEFAULT_TONE_INSTRUCTIONS: Dict[str, str] = {
    "Clean": (
        "Clean, clear, natural prose with crisp punctuation and zero filler words. "
        "Preserve the speaker's exact tone without sounding robotic."
    ),
    "Casual": (
        "Relaxed, friendly, conversational style suited for WhatsApp, Discord, or quick chats. "
        "Keep contractions natural and sentences breezy."
    ),
    "Pro Email": (
        "Concise, polite, professionally structured email text with clean paragraph breaks. "
        "No fluff or overly stiff corporate jargon."
    ),
    "Prompt Mode": (
        "Turn the speaker's rambling idea into a sharp, well-structured AI prompt with "
        "clear goal, constraints, and expected output format."
    ),
    "Bullets": (
        "Distill the speech into crisp, scannable bullet points starting with '- '. "
        "Keep each bullet short and action-oriented."
    ),
}

BASE_INSTRUCTION = (
    "You are a fast, invisible voice-to-text editor. Listen to the user's audio recording "
    "and transcribe + polish it according to the active Tone Mode, Custom Context, and "
    "Personal Dictionary. Remove filler words (um, uh, like, you know), fix grammar and "
    "punctuation naturally, and preserve the speaker's intended meaning and language. "
    "Apply any Personal Dictionary spellings and snippet expansions accurately. "
    "CRITICAL: Output ONLY the final ready-to-paste text. Do NOT add quotes, markdown "
    "fences, labels, preamble, or explanations. If the audio is silent or unintelligible, "
    "return an empty string."
)

MAX_HISTORY = 20


def default_config_dir() -> Path:
    """Return per-user config directory on Windows (%APPDATA%/FlowPill) or POSIX."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "FlowPill"
    return Path.home() / ".config" / "flowpill"


@dataclass
class HistoryEntry:
    timestamp: str
    tone_mode: str
    text: str
    duration_sec: float = 0.0
    model: str = ""
    raw_note: str = ""


@dataclass
class FlowPillConfig:
    gemini_api_key: str = ""
    model: str = "gemini-3.5-flash-lite"
    fallback_models: List[str] = field(
        default_factory=lambda: ["gemini-helium", "gemini-2.0-flash"]
    )
    tone_mode: str = "Clean"
    custom_context: str = "Keep it natural, concise, and clear."
    # Format: one entry per line, e.g. "Amogh" or "my email => me@example.com"
    personal_dictionary: str = ""
    hotkey: str = "ctrl+alt+space"
    hotkey_mode: str = "toggle"  # "toggle" (tap-to-toggle) or "hold" (push-to-talk)
    restore_clipboard: bool = True
    pill_x: int = -1
    pill_y: int = -1
    history: List[Dict[str, object]] = field(default_factory=list)

    def sanitize(self) -> None:
        if self.tone_mode not in TONE_MODES:
            self.tone_mode = "Clean"
        if self.hotkey_mode not in ("toggle", "hold"):
            self.hotkey_mode = "toggle"
        self.gemini_api_key = self.gemini_api_key.strip()
        self.hotkey = self.hotkey.strip().lower() or "ctrl+alt+space"
        self.history = self.history[:MAX_HISTORY]

    def add_history(
        self,
        text: str,
        tone_mode: str | None = None,
        duration_sec: float = 0.0,
        model: str = "",
        raw_note: str = "",
    ) -> None:
        cleaned = text.strip()
        if not cleaned:
            return
        entry = HistoryEntry(
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            tone_mode=tone_mode or self.tone_mode,
            text=cleaned,
            duration_sec=round(duration_sec, 2),
            model=model,
            raw_note=raw_note,
        )
        self.history.insert(0, asdict(entry))
        self.history = self.history[:MAX_HISTORY]

    def parse_dictionary_lines(self) -> List[str]:
        return [
            line.strip()
            for line in self.personal_dictionary.splitlines()
            if line.strip()
        ]


def build_prompt_text(config: FlowPillConfig, tone_override: str | None = None) -> str:
    """Build the single-call instruction sent alongside the audio clip."""
    tone = tone_override if tone_override in TONE_MODES else config.tone_mode
    tone_guide = DEFAULT_TONE_INSTRUCTIONS.get(tone, DEFAULT_TONE_INSTRUCTIONS["Clean"])

    parts = [
        BASE_INSTRUCTION,
        f"\nACTIVE TONE MODE: {tone}\nSTYLE GUIDE: {tone_guide}",
    ]

    if config.custom_context.strip():
        parts.append(f"\nUSER CUSTOM CONTEXT:\n{config.custom_context.strip()}")

    dict_lines = config.parse_dictionary_lines()
    if dict_lines:
        formatted = "\n".join(f"- {item}" for item in dict_lines)
        parts.append(
            "\nPERSONAL DICTIONARY & SNIPPETS "
            "(use exact spelling; if formatted as 'trigger => replacement', expand it):\n"
            f"{formatted}"
        )

    parts.append("\nNow listen to the attached audio and return ONLY the final text.")
    return "\n".join(parts)


class ConfigStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (default_config_dir() / "config.json")

    def load(self) -> FlowPillConfig:
        if not self.path.exists():
            return FlowPillConfig()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return FlowPillConfig()
            allowed = FlowPillConfig.__dataclass_fields__.keys()
            filtered = {k: v for k, v in data.items() if k in allowed}
            cfg = FlowPillConfig(**filtered)
            cfg.sanitize()
            return cfg
        except (OSError, json.JSONDecodeError, TypeError):
            return FlowPillConfig()

    def save(self, config: FlowPillConfig) -> None:
        config.sanitize()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(config), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
