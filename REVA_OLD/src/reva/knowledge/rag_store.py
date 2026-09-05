"""RAG Vector Store — ChromaDB collection dedicated to Knowledge documents."""

from __future__ import annotations

import logging
import uuid
from typing import Any

import chromadb

from reva.config import settings

logger = logging.getLogger(__name__)


class KnowledgeRAGStore:
    """
    RAG Vector Store for Reva Knowledge System:
    - Stores ingested documents (PDFs, Web pages, YouTube transcripts).
    - Decoupled from personal memory to isolate external knowledge.
    - Provides semantic similarity retrieval.
    """

    def __init__(self, persist_path: str | None = None) -> None:
        self._persist_path = persist_path or settings.chroma_path
        self._client: chromadb.PersistentClient | None = None
        self._collection: chromadb.Collection | None = None

    def initialize(self) -> None:
        """Initialize ChromaDB client and reva_knowledge collection."""
        self._client = chromadb.PersistentClient(path=self._persist_path)
        self._collection = self._client.get_or_create_collection(
            name="reva_knowledge",
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("ChromaDB 'reva_knowledge' vector store ready")

    def add_documents(self, documents: list[dict[str, Any]]) -> list[str]:
        """
        Add a batch of processed document chunks to the knowledge base.
        Each doc must have 'content' and 'metadata'.
        """
        if not self._collection:
            self.initialize()

        ids = [str(uuid.uuid4()) for _ in documents]
        texts = [doc["content"] for doc in documents]
        metadatas = [doc["metadata"] for doc in documents]

        # Ensure metadata values are compatible types (str, int, float, bool)
        cleaned_metadatas = []
        for m in metadatas:
            cleaned = {}
            for k, v in m.items():
                if isinstance(v, (str, int, float, bool)):
                    cleaned[k] = v
                else:
                    cleaned[k] = str(v)
            cleaned_metadatas.append(cleaned)

        self._collection.add(
            documents=texts,
            metadatas=cleaned_metadatas,
            ids=ids,
        )

        return ids

    def query(self, query_text: str, k: int = 5, source_type: str | None = None) -> list[dict[str, Any]]:
        """
        Perform RAG search for relevant knowledge chunks.
        """
        if not self._collection:
            self.initialize()

        if self._collection.count() == 0:
            return []

        where_filter = None
        if source_type:
            where_filter = {"type": source_type}

        results = self._collection.query(
            query_texts=[query_text],
            n_results=min(k, self._collection.count()),
            where=where_filter,
        )

        output = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i] if results["metadatas"] else {}
                output.append({
                    "id": results["ids"][0][i],
                    "content": doc,
                    "metadata": meta,
                })

        return output

    @property
    def count(self) -> int:
        if not self._collection:
            return 0
        return self._collection.count()
