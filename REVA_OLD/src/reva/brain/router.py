"""Brain (LLM) REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from reva.brain.schemas import ChatRequest, ChatResponse
from reva.brain.service import BrainService
from reva.dependencies import get_brain_service

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    brain: BrainService = Depends(get_brain_service),
):
    """Send a message to Reva and get a complete response."""
    return await brain.chat(request.message)


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    brain: BrainService = Depends(get_brain_service),
):
    """Stream Reva's response token by token via Server-Sent Events."""

    async def event_stream():
        async for token in brain.chat_stream(request.message):
            yield f"data: {token}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/models")
async def list_models(
    brain: BrainService = Depends(get_brain_service),
):
    """List available LLM models in Ollama."""
    models = await brain.get_available_models()
    return {"models": models, "current": "qwen2.5:7b"}
