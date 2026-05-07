"""
Speech Route — /api/speech

Handles audio file uploads for STT and text-to-speech synthesis.
Uses Whisper (offline) for transcription and pyttsx3 for synthesis.
"""

import logging
from fastapi import APIRouter, Request, UploadFile, File, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from services.speech_service import SpeechService

logger = logging.getLogger("ai_guru.speech")
router = APIRouter()

# Global speech service instance (initialized lazily)
_speech_service: SpeechService = None


def get_speech_service() -> SpeechService:
    global _speech_service
    if _speech_service is None:
        _speech_service = SpeechService()
        _speech_service.initialize()
    return _speech_service


class TTSRequest(BaseModel):
    text: str
    language: str = "en"


class TranscriptionResponse(BaseModel):
    text: str
    language: str
    confidence: float


@router.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio(
    request: Request,
    audio: UploadFile = File(..., description="Audio file (WAV/MP3/WebM)"),
    language: str = "auto",
):
    """
    Transcribe uploaded audio to text using Whisper (fully offline).

    Supports:
    - Hindi (hi), Bengali (bn), Tamil (ta), Telugu (te)
    - English (en) and 95+ other languages
    - Auto-detection mode
    """
    svc = get_speech_service()

    if not svc.stt_available:
        raise HTTPException(
            status_code=503,
            detail="Speech-to-text not available. Install: pip install openai-whisper"
        )

    audio_bytes = await audio.read()
    if len(audio_bytes) == 0:
        raise HTTPException(status_code=400, detail="Empty audio file")

    if len(audio_bytes) > 25 * 1024 * 1024:  # 25MB limit
        raise HTTPException(status_code=413, detail="Audio file too large (max 25MB)")

    result = await svc.transcribe(audio_bytes, language=language)

    if not result.get("text"):
        raise HTTPException(status_code=422, detail="Could not transcribe audio. Please speak clearly.")

    logger.info(f"Transcribed: lang={result['language']} confidence={result['confidence']:.2f}")
    return TranscriptionResponse(**result)


@router.post("/synthesize")
async def synthesize_speech(body: TTSRequest):
    """
    Convert text to speech audio (WAV) using offline TTS.

    Returns WAV audio bytes directly for playback in browser.
    """
    svc = get_speech_service()

    if not svc.tts_available:
        raise HTTPException(
            status_code=503,
            detail="Text-to-speech not available. Install: pip install pyttsx3"
        )

    if len(body.text) > 2000:
        raise HTTPException(status_code=400, detail="Text too long (max 2000 chars)")

    audio_bytes = await svc.synthesize(body.text, body.language)

    if not audio_bytes:
        raise HTTPException(status_code=500, detail="TTS synthesis failed")

    return Response(
        content=audio_bytes,
        media_type="audio/wav",
        headers={"Content-Disposition": "inline; filename=speech.wav"},
    )


@router.get("/status")
async def speech_status():
    """Check availability of speech services."""
    svc = get_speech_service()
    return {
        "stt_available": svc.stt_available,
        "tts_available": svc.tts_available,
        "stt_model": "Whisper (offline)",
        "tts_engine": "pyttsx3 (system)",
    }
