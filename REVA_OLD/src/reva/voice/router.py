"""Voice Engine REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response

from reva.dependencies import get_voice_service
from reva.voice.schemas import SynthesizeRequest, TranscribeResponse
from reva.voice.service import VoiceService

router = APIRouter()


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe(
    audio: UploadFile = File(..., description="Audio file to transcribe (WAV, MP3, etc.)"),
    voice: VoiceService = Depends(get_voice_service),
):
    """Upload an audio file and get text transcription."""
    try:
        audio_bytes = await audio.read()
        text = await voice.transcribe(audio_bytes)
        return TranscribeResponse(text=text, language="en")
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {e}")


@router.post("/synthesize")
async def synthesize(
    request: SynthesizeRequest,
    voice: VoiceService = Depends(get_voice_service),
):
    """Convert text to speech and return WAV audio."""
    audio_bytes = await voice.synthesize(request.text)
    if audio_bytes is None:
        raise HTTPException(
            status_code=503,
            detail="Text-to-speech is not available. Install Piper TTS.",
        )
    return Response(content=audio_bytes, media_type="audio/wav")


@router.post("/chat")
async def voice_chat(
    audio: UploadFile = File(..., description="Audio file of user speech"),
    voice: VoiceService = Depends(get_voice_service),
):
    """
    Complete voice conversation turn:
    Upload speech → transcribe → get AI response → synthesize speech.
    """
    try:
        audio_bytes = await audio.read()
        result = await voice.voice_chat(audio_bytes)
        return result
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/status")
async def voice_status(
    voice: VoiceService = Depends(get_voice_service),
):
    """Check voice engine component status."""
    return {
        "ready": voice.is_ready,
        "components": {
            "stt": voice._stt.is_ready if voice._initialized else False,
            "tts": voice._tts.is_ready if voice._initialized else False,
            "vad": True,
        },
    }
