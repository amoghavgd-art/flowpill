"""Lightweight in-memory microphone WAV recorder using sounddevice."""

from __future__ import annotations

import io
import threading
import time
import wave
from typing import List, Tuple

SAMPLE_RATE = 16000
CHANNELS = 1


class AudioRecorder:
    """Records 16 kHz mono PCM16 WAV audio into memory."""

    def __init__(self, sample_rate: int = SAMPLE_RATE, channels: int = CHANNELS) -> None:
        self.sample_rate = sample_rate
        self.channels = channels
        self._lock = threading.Lock()
        self._chunks: List[bytes] = []
        self._stream = None
        self._started_at: float = 0.0
        self.is_recording = False

    def start(self) -> None:
        import sounddevice as sd

        with self._lock:
            if self.is_recording:
                return
            self._chunks = []
            self._started_at = time.monotonic()

            def _callback(indata, frames, time_info, status):  # noqa: ARG001
                if self.is_recording:
                    self._chunks.append(bytes(indata))

            self._stream = sd.RawInputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                callback=_callback,
            )
            self._stream.start()
            self.is_recording = True

    def stop(self) -> Tuple[bytes, float]:
        """Stop recording and return (wav_bytes, duration_seconds)."""
        with self._lock:
            if not self.is_recording:
                return b"", 0.0
            self.is_recording = False
            duration = max(0.0, time.monotonic() - self._started_at)
            stream = self._stream
            self._stream = None
            chunks = self._chunks
            self._chunks = []

        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

        pcm_data = b"".join(chunks)
        if not pcm_data:
            return b"", duration

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(2)  # int16
            wf.setframerate(self.sample_rate)
            wf.writeframes(pcm_data)
        return buf.getvalue(), duration
