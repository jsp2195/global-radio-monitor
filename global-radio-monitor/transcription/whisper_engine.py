"""Whisper transcription engine wrapper."""
from __future__ import annotations

import re

import numpy as np
from faster_whisper import WhisperModel

from config import config

_model = WhisperModel(
    config.WHISPER_MODEL_SIZE,
    device=config.WHISPER_DEVICE,
    compute_type="int8" if config.WHISPER_DEVICE == "cpu" else "float16",
)


def transcribe_pcm(pcm_bytes: bytes, language_hint: str | None = None) -> dict | None:
    """Transcribe in-memory PCM bytes with faster-whisper.

    Args:
        pcm_bytes: Raw PCM input.
        language_hint: Optional 2-letter ISO code.

    Returns:
        Transcription metadata dictionary or None for short/silent clips.
    """
    audio = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    duration = float(len(audio) / 16000)
    if duration < 5.0:
        return None
    lang = language_hint if language_hint and re.fullmatch(r"[a-zA-Z]{2}", language_hint) else None
    segments, info = _model.transcribe(
        audio,
        language=lang,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 300},
        beam_size=5,
        best_of=5,
        temperature=0.0,
    )
    segs = list(segments)
    text = " ".join(s.text.strip() for s in segs if s.text).strip()
    speech = sum(max(0.0, s.end - s.start) for s in segs)
    speech_ratio = speech / duration if duration > 0 else 0.0
    return {
        "text": text,
        "language_detected": info.language,
        "language_confidence": info.language_probability,
        "duration_seconds": info.duration,
        "word_count": len(text.split()),
        "speech_ratio": speech_ratio,
        "segment_count": len(segs),
    }
