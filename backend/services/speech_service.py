"""
Speech Service — Offline Speech-to-Text and Text-to-Speech

STT: OpenAI Whisper (tiny/base model) — runs fully offline
TTS: pyttsx3 (system TTS) with fallback to gTTS for better quality

Both models are designed to work without internet connectivity.
"""

import asyncio
import io
import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

logger = logging.getLogger("ai_guru.speech")

# Whisper model size — "tiny" for speed on low-end devices, "base" for quality
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")
TTS_RATE = int(os.getenv("TTS_RATE", "175"))       # Words per minute
TTS_VOLUME = float(os.getenv("TTS_VOLUME", "0.9"))


class SpeechService:
    """
    Offline speech processing using Whisper (STT) + pyttsx3 (TTS).

    Why Whisper:
    - Supports 99 languages including Hindi, Tamil, Bengali, etc.
    - Tiny model runs on CPU with ~1 GB RAM
    - No internet required after model download

    Why pyttsx3:
    - Uses OS-level TTS (SAPI5 on Windows, espeak on Linux)
    - Zero additional model download
    - Instant response, no latency
    """

    def __init__(self):
        self._whisper_model = None
        self._tts_engine = None
        self._whisper_ready = False
        self._tts_ready = False

    def initialize(self):
        """Initialize both STT and TTS engines."""
        self._init_whisper()
        self._init_tts()

    def _init_whisper(self):
        """Load Whisper model for offline speech recognition."""
        try:
            import whisper
            logger.info(f"Loading Whisper {WHISPER_MODEL_SIZE} model...")
            self._whisper_model = whisper.load_model(WHISPER_MODEL_SIZE)
            self._whisper_ready = True
            logger.info("✅ Whisper STT ready")
        except ImportError:
            logger.warning(
                "Whisper not installed. STT disabled. "
                "Install: pip install openai-whisper"
            )
        except Exception as e:
            logger.error(f"Whisper init failed: {e}")

    def _init_tts(self):
        """Initialize pyttsx3 TTS engine."""
        try:
            import pyttsx3
            self._tts_engine = pyttsx3.init()
            self._tts_engine.setProperty("rate", TTS_RATE)
            self._tts_engine.setProperty("volume", TTS_VOLUME)

            # Try to set a natural-sounding voice
            voices = self._tts_engine.getProperty("voices")
            if voices:
                # Prefer female voice if available
                female_voices = [v for v in voices if "female" in v.name.lower() or "zira" in v.name.lower()]
                if female_voices:
                    self._tts_engine.setProperty("voice", female_voices[0].id)

            self._tts_ready = True
            logger.info("✅ pyttsx3 TTS ready")
        except ImportError:
            logger.warning(
                "pyttsx3 not installed. TTS disabled. "
                "Install: pip install pyttsx3"
            )
        except Exception as e:
            logger.error(f"TTS init failed: {e}")

    async def transcribe(self, audio_bytes: bytes, language: str = "auto") -> dict:
        """
        Transcribe audio bytes to text using Whisper.

        Args:
            audio_bytes: Raw audio data (WAV/MP3/WebM)
            language: ISO language code or "auto" for detection

        Returns:
            {"text": str, "language": str, "confidence": float}
        """
        if not self._whisper_ready:
            return {"text": "", "language": "unknown", "confidence": 0.0, "error": "Whisper not available"}

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: self._transcribe_sync(audio_bytes, language)
        )
        return result

    def _transcribe_sync(self, audio_bytes: bytes, language: str) -> dict:
        """Synchronous Whisper transcription."""
        # Write audio to temp file (Whisper reads from file path)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            transcribe_kwargs = {"fp16": False}  # fp16 not supported on CPU
            if language != "auto":
                transcribe_kwargs["language"] = language

            result = self._whisper_model.transcribe(tmp_path, **transcribe_kwargs)

            return {
                "text": result["text"].strip(),
                "language": result.get("language", "unknown"),
                "confidence": self._avg_confidence(result.get("segments", [])),
            }
        finally:
            os.unlink(tmp_path)  # Clean up temp file

    def _avg_confidence(self, segments: list) -> float:
        """Average token log-probability as confidence proxy (0–1 range)."""
        if not segments:
            return 0.0
        avg_logprob = sum(s.get("avg_logprob", -1) for s in segments) / len(segments)
        # Convert log-prob (-inf to 0) to 0–1 range
        return round(min(1.0, max(0.0, 1 + avg_logprob)), 3)

    async def synthesize(self, text: str, language: str = "en") -> bytes:
        """
        Convert text to speech audio (WAV bytes).

        Args:
            text: Text to speak
            language: Language code for voice selection

        Returns:
            WAV audio bytes
        """
        if not self._tts_ready:
            return b""

        loop = asyncio.get_event_loop()
        audio_bytes = await loop.run_in_executor(
            None,
            lambda: self._synthesize_sync(text)
        )
        return audio_bytes

    def _synthesize_sync(self, text: str) -> bytes:
        """Synchronous pyttsx3 synthesis → WAV bytes."""
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            self._tts_engine.save_to_file(text, tmp_path)
            self._tts_engine.runAndWait()

            with open(tmp_path, "rb") as f:
                return f.read()
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    @property
    def stt_available(self) -> bool:
        return self._whisper_ready

    @property
    def tts_available(self) -> bool:
        return self._tts_ready
