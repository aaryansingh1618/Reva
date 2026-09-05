"""Memory Engine REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from reva.dependencies import get_memory_service
from reva.memory.schemas import (
    FactsResponse,
    Memory,
    SearchRequest,
    SearchResponse,
    StoreRequest,
)
from reva.memory.service import MemoryService

router = APIRouter()


@router.post("/store", response_model=dict)
async def store_memory(
    request: StoreRequest,
    memory: MemoryService = Depends(get_memory_service),
):
    """Store a new memory explicitly."""
    doc_id = await memory.store(
        content=request.content,
        memory_type=request.memory_type,
        metadata=request.metadata,
        importance=request.importance,
    )
    return {"id": doc_id, "status": "stored", "type": request.memory_type.value}


@router.post("/search", response_model=SearchResponse)
async def search_memories(
    request: SearchRequest,
    memory: MemoryService = Depends(get_memory_service),
):
    """Semantic search across all memories."""
    return memory.search(
        query=request.query,
        k=request.k,
        memory_type=request.memory_type,
    )


@router.get("/recent", response_model=list[dict])
async def get_recent(
    limit: int = 20,
    memory: MemoryService = Depends(get_memory_service),
):
    """Get recent conversation messages."""
    history = memory.short_term.get_history(last_n=limit)
    return [
        {"role": msg.role, "content": msg.content, "timestamp": msg.timestamp.isoformat()}
        for msg in history
    ]


@router.get("/facts", response_model=FactsResponse)
async def get_facts(
    memory: MemoryService = Depends(get_memory_service),
):
    """Get all stored facts about the user."""
    facts = await memory.get_facts()
    return FactsResponse(facts=facts, total=len(facts))


@router.get("/goals", response_model=list[Memory])
async def get_goals(
    memory: MemoryService = Depends(get_memory_service),
):
    """Get active user goals."""
    return await memory.get_goals()


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: str,
    memory: MemoryService = Depends(get_memory_service),
):
    """Delete a specific memory by ID."""
    deleted = await memory.delete(memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"status": "deleted", "id": memory_id}


@router.post("/clear")
async def clear_conversation(
    memory: MemoryService = Depends(get_memory_service),
):
    """Clear the current conversation buffer."""
    memory.clear_conversation()
    return {"status": "cleared"}
