"""Direct audio -> Gemini REST client with automatic model fallback."""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from typing import Tuple

from .config import FlowPillConfig, build_prompt_text


class GeminiError(RuntimeError):
    """Raised when Gemini transcription/polishing fails."""


def build_generate_payload(
    audio_bytes: bytes,
    mime_type: str,
    prompt_text: str,
) -> dict:
    """Build a Gemini generateContent JSON payload with inline audio data."""
    encoded_audio = base64.b64encode(audio_bytes).decode("ascii")
    return {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt_text},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": encoded_audio,
                        }
                    },
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
        },
    }


def extract_text_from_response(data: dict) -> str:
    """Safely extract text output from a Gemini generateContent JSON response."""
    candidates = data.get("candidates") or []
    if not candidates:
        return ""
    content = candidates[0].get("content") or {}
    parts = content.get("parts") or []
    texts = [p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")]
    return "\n".join(texts).strip()


def transcribe_and_polish(
    audio_bytes: bytes,
    config: FlowPillConfig,
    mime_type: str = "audio/wav",
    tone_override: str | None = None,
    timeout_sec: int = 45,
) -> Tuple[str, str]:
    """Send audio directly to Gemini in one call and return (final_text, model_used)."""
    if not config.gemini_api_key:
        raise GeminiError(
            "Gemini API key is not set. Open FlowPill Settings and paste your key."
        )
    if not audio_bytes:
        raise GeminiError("No audio was recorded.")

    prompt_text = build_prompt_text(config, tone_override=tone_override)
    payload = build_generate_payload(audio_bytes, mime_type, prompt_text)
    body = json.dumps(payload).encode("utf-8")

    models_to_try = [config.model] + [
        m for m in config.fallback_models if m and m != config.model
    ]

    last_error = "Unknown error calling Gemini API."
    for model in models_to_try:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={config.gemini_api_key}"
        )
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                raw = resp.read().decode("utf-8")
            parsed = json.loads(raw)
            text = extract_text_from_response(parsed)
            # Strip accidental surrounding quotes added by a model
            if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
                text = text[1:-1].strip()
            return text, model
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            last_error = f"HTTP {exc.code} on {model}: {detail[:260]}"
            if exc.code in (401, 403) and "API_KEY_INVALID" in detail:
                raise GeminiError("Invalid Gemini API key. Check your key in Settings.")
            continue
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = f"{model} error: {exc}"
            continue

    raise GeminiError(last_error)
