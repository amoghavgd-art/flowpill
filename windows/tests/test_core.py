"""Unit tests for FlowPill core shared logic (config, prompts, history, Gemini payload)."""

from __future__ import annotations

import base64
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from flowpill.config import (
    ConfigStore,
    FlowPillConfig,
    MAX_HISTORY,
    TONE_MODES,
    build_prompt_text,
)
from flowpill.gemini_client import build_generate_payload, extract_text_from_response
from flowpill.hotkey import normalize_hotkey_for_pynput


class TestFlowPillCore(unittest.TestCase):
    def test_tone_modes_complete(self):
        self.assertEqual(
            TONE_MODES,
            ["Clean", "Casual", "Pro Email", "Prompt Mode", "Bullets"],
        )

    def test_config_roundtrip_and_history_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ConfigStore(Path(tmp) / "config.json")
            cfg = FlowPillConfig(
                gemini_api_key="test-key-local",
                tone_mode="Pro Email",
                custom_context="Write in crisp Indian English.",
                personal_dictionary="Amogh\nmy email => amogh@example.com",
            )
            for i in range(MAX_HISTORY + 7):
                cfg.add_history(f"Note {i}", tone_mode="Clean", duration_sec=1.5)
            store.save(cfg)

            loaded = store.load()
            self.assertEqual(loaded.gemini_api_key, "test-key-local")
            self.assertEqual(loaded.tone_mode, "Pro Email")
            self.assertEqual(len(loaded.history), MAX_HISTORY)
            self.assertEqual(loaded.history[0]["text"], f"Note {MAX_HISTORY + 6}")

    def test_prompt_includes_context_and_dictionary(self):
        cfg = FlowPillConfig(
            tone_mode="Bullets",
            custom_context="Focus on engineering action items.",
            personal_dictionary="FlowPill\nmy repo => github.com/me/flowpill",
        )
        prompt = build_prompt_text(cfg)
        self.assertIn("ACTIVE TONE MODE: Bullets", prompt)
        self.assertIn("Focus on engineering action items.", prompt)
        self.assertIn("- FlowPill", prompt)
        self.assertIn("- my repo => github.com/me/flowpill", prompt)
        self.assertIn("ONLY the final ready-to-paste text", prompt)

    def test_gemini_payload_and_response_parser(self):
        audio = b"RIFFfakewavbytes"
        payload = build_generate_payload(audio, "audio/wav", "Polish this.")
        part = payload["contents"][0]["parts"][1]["inline_data"]
        self.assertEqual(part["mime_type"], "audio/wav")
        self.assertEqual(base64.b64decode(part["data"]), audio)

        mock_resp = {
            "candidates": [
                {"content": {"parts": [{"text": "Let's ship this tomorrow."}]}}
            ]
        }
        self.assertEqual(extract_text_from_response(mock_resp), "Let's ship this tomorrow.")
        self.assertEqual(extract_text_from_response({}), "")

    def test_hotkey_normalization(self):
        self.assertEqual(
            normalize_hotkey_for_pynput("ctrl+alt+space"),
            "<ctrl>+<alt>+<space>",
        )
        self.assertEqual(
            normalize_hotkey_for_pynput("Control+Shift+k"),
            "<ctrl>+<shift>+k",
        )


if __name__ == "__main__":
    unittest.main()
