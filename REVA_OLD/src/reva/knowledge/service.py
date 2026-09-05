"""Knowledge Service — manages document ingestion and RAG search across knowledge base."""

from __future__ import annotations

import logging
from typing import Any

from reva.knowledge.document_processor import DocumentProcessor
from reva.knowledge.rag_store import KnowledgeRAGStore

logger = logging.getLogger(__name__)


class KnowledgeService:
    """
    Knowledge System Service:
    - Ingests PDFs, Web pages, and YouTube video transcripts.
    - Stores embedded chunks in ChromaDB (`reva_knowledge`).
    - Provides RAG context generation for the Brain.
    """

    def __init__(self) -> None:
        self.rag_store = KnowledgeRAGStore()
        self.processor = DocumentProcessor()

    def initialize(self) -> None:
        """Initialize RAG store."""
        self.rag_store.initialize()

    def ingest_pdf(self, file_path: str) -> dict[str, Any]:
        """Ingest a PDF file into the knowledge base."""
        chunks = self.processor.process_pdf(file_path)
        ids = self.rag_store.add_documents(chunks)
        return {
            "status": "success",
            "file": file_path,
            "chunks_added": len(ids),
        }

    async def ingest_url(self, url: str, browser_service=None) -> dict[str, Any]:
        """Ingest a web article URL into the knowledge base."""
        if browser_service:
            page_data = await browser_service.navigate_and_extract(url)
            content = page_data.get("content", "")
        else:
            import httpx
            async with httpx.AsyncClient() as client:
                res = await client.get(url, timeout=10)
                content = res.text

        chunks = self.processor.process_web_text(content, source_url=url)
        ids = self.rag_store.add_documents(chunks)
        return {
            "status": "success",
            "url": url,
            "chunks_added": len(ids),
        }

    def ingest_youtube(self, url_or_id: str) -> dict[str, Any]:
        """Extract and ingest YouTube video transcript into the knowledge base."""
        chunks = self.processor.process_youtube(url_or_id)
        ids = self.rag_store.add_documents(chunks)
        return {
            "status": "success",
            "source": url_or_id,
            "chunks_added": len(ids),
        }

    def query(self, query_text: str, k: int = 5) -> list[dict[str, Any]]:
        """Perform RAG search for relevant knowledge chunks."""
        return self.rag_store.query(query_text, k=k)

    def get_rag_context(self, query_text: str, k: int = 3) -> str:
        """Format retrieved knowledge chunks as RAG context string for the Brain."""
        results = self.query(query_text, k=k)
        if not results:
            return ""

        lines = ["Knowledge Context:"]
        for r in results:
            src = r["metadata"].get("source", "unknown")
            lines.append(f"  - [{src}] {r['content']}")

        return "\n".join(lines)
