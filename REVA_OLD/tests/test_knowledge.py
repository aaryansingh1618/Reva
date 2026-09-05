"""Tests for System 7: Knowledge System & RAG Store."""

from __future__ import annotations

import pytest

from reva.knowledge.document_processor import DocumentProcessor
from reva.knowledge.rag_store import KnowledgeRAGStore
from reva.knowledge.service import KnowledgeService


class TestDocumentProcessor:
    def test_chunk_text(self):
        text = "word " * 500  # 2500 chars
        chunks = DocumentProcessor._chunk_text(text, chunk_size=1000, overlap=100)

        assert len(chunks) >= 2
        assert all(len(c) <= 1000 for c in chunks)

    def test_process_web_text(self):
        html = "<html><body><h1>Title</h1><p>Paragraph content here.</p></body></html>"
        chunks = DocumentProcessor.process_web_text(html, source_url="https://example.com")

        assert len(chunks) == 1
        assert "Paragraph content here." in chunks[0]["content"]
        assert chunks[0]["metadata"]["source"] == "https://example.com"

    def test_extract_youtube_id(self):
        url1 = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        url2 = "dQw4w9WgXcQ"

        assert DocumentProcessor._extract_youtube_id(url1) == "dQw4w9WgXcQ"
        assert DocumentProcessor._extract_youtube_id(url2) == "dQw4w9WgXcQ"


class TestKnowledgeRAGStore:
    def test_add_and_query(self, tmp_path):
        store = KnowledgeRAGStore(persist_path=str(tmp_path / "knowledge_chroma"))
        store.initialize()

        docs = [
            {
                "content": "Reva is an AI Operating System for Life built with Python and FastAPI.",
                "metadata": {"source": "doc1.txt", "type": "text"},
            },
            {
                "content": "Faster Whisper provides speech-to-text transcription.",
                "metadata": {"source": "doc2.txt", "type": "text"},
            },
        ]

        ids = store.add_documents(docs)
        assert len(ids) == 2

        results = store.query("AI Operating System", k=1)
        assert len(results) == 1
        assert "Reva" in results[0]["content"]


class TestKnowledgeService:
    def test_service_query(self, tmp_path):
        service = KnowledgeService()
        service.rag_store._persist_path = str(tmp_path / "service_chroma")
        service.initialize()

        service.rag_store.add_documents([
            {
                "content": "Python is a popular programming language.",
                "metadata": {"source": "python.txt", "type": "text"},
            }
        ])

        context = service.get_rag_context("Python programming")
        assert "popular programming language" in context
