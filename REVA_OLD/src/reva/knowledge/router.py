"""Knowledge System REST API endpoints."""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from reva.dependencies import get_voice_service  # DI utility
from reva.knowledge.service import KnowledgeService

router = APIRouter()

_knowledge_service: KnowledgeService | None = None


def get_knowledge_service() -> KnowledgeService:
    global _knowledge_service
    if _knowledge_service is None:
        _knowledge_service = KnowledgeService()
        _knowledge_service.initialize()
    return _knowledge_service


class IngestURLRequest(BaseModel):
    url: str


class IngestYouTubeRequest(BaseModel):
    url_or_id: str


class QueryKnowledgeRequest(BaseModel):
    query: str
    k: int = 5


@router.post("/ingest/file")
async def ingest_file(
    file: UploadFile = File(..., description="PDF or text document to ingest"),
    knowledge: KnowledgeService = Depends(get_knowledge_service),
):
    """Upload and ingest a PDF document into the Knowledge Base."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are currently supported.")

    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    try:
        content = await file.read()
        tmp.write(content)
        tmp.close()

        result = knowledge.ingest_pdf(tmp.name)
        result["file"] = file.filename
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest PDF: {e}")
    finally:
        Path(tmp.name).unlink(missing_ok=True)


@router.post("/ingest/url")
async def ingest_url(
    request: IngestURLRequest,
    knowledge: KnowledgeService = Depends(get_knowledge_service),
):
    """Scrape and ingest a web page article into the Knowledge Base."""
    try:
        return await knowledge.ingest_url(request.url)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest URL: {e}")


@router.post("/ingest/youtube")
async def ingest_youtube(
    request: IngestYouTubeRequest,
    knowledge: KnowledgeService = Depends(get_knowledge_service),
):
    """Extract transcript and ingest YouTube video into the Knowledge Base."""
    try:
        return knowledge.ingest_youtube(request.url_or_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest YouTube transcript: {e}")


@router.post("/query")
async def query_knowledge(
    request: QueryKnowledgeRequest,
    knowledge: KnowledgeService = Depends(get_knowledge_service),
):
    """Perform RAG search across the Knowledge Base."""
    return knowledge.query(request.query, k=request.k)
