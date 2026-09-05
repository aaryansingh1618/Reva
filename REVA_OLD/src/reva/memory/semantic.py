"""Semantic memory — vector-based recall using ChromaDB."""

from __future__ import annotations

import uuid

import chromadb

from reva.config import settings
from reva.memory.schemas import Memory, MemoryType


class SemanticMemory:
    """
    Vector-based memory using ChromaDB for semantic similarity search.

    Every piece of information Reva learns gets embedded and stored here.
    When the Brain needs context, it queries this store with the user's
    message to find the most relevant memories.
    """

    def __init__(self, persist_path: str | None = None) -> None:
        self._persist_path = persist_path or settings.chroma_path
        self._client: chromadb.PersistentClient | None = None
        self._collection: chromadb.Collection | None = None

    def initialize(self) -> None:
        """Set up the ChromaDB client and collection."""
        self._client = chromadb.PersistentClient(path=self._persist_path)
        self._collection = self._client.get_or_create_collection(
            name="reva_memories",
            metadata={"hnsw:space": "cosine"},
        )

    def store(
        self,
        content: str,
        memory_type: MemoryType = MemoryType.FACT,
        metadata: dict | None = None,
        importance: float = 0.5,
    ) -> str:
        """
        Embed and store a piece of information.

        ChromaDB uses its default embedding function (all-MiniLM-L6-v2)
        to generate embeddings automatically.
        """
        if not self._collection:
            raise RuntimeError("SemanticMemory not initialized. Call initialize() first.")

        doc_id = str(uuid.uuid4())
        doc_metadata = {
            "memory_type": memory_type.value,
            "importance": importance,
            **(metadata or {}),
        }

        # ChromaDB metadata values must be str, int, float, or bool
        cleaned_metadata = {}
        for k, v in doc_metadata.items():
            if isinstance(v, (str, int, float, bool)):
                cleaned_metadata[k] = v
            else:
                cleaned_metadata[k] = str(v)

        self._collection.add(
            documents=[content],
            metadatas=[cleaned_metadata],
            ids=[doc_id],
        )
        return doc_id

    def search(
        self,
        query: str,
        k: int = 5,
        memory_type: MemoryType | None = None,
    ) -> list[Memory]:
        """
        Semantic similarity search.

        Returns the top-k most relevant memories for the given query.
        Optionally filters by memory type.
        """
        if not self._collection:
            raise RuntimeError("SemanticMemory not initialized. Call initialize() first.")

        where_filter = None
        if memory_type:
            where_filter = {"memory_type": memory_type.value}

        results = self._collection.query(
            query_texts=[query],
            n_results=min(k, self._collection.count() or 1),
            where=where_filter if where_filter else None,
        )

        memories = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i] if results["metadatas"] else {}
                mem_type = MemoryType(meta.get("memory_type", "fact"))
                memories.append(
                    Memory(
                        id=results["ids"][0][i],
                        content=doc,
                        memory_type=mem_type,
                        metadata=meta,
                        importance=float(meta.get("importance", 0.5)),
                    )
                )

        return memories

    def get_context(self, query: str, k: int = 5) -> str:
        """
        Build a context string from relevant memories for the Brain.

        This is the primary interface used during conversation — the Brain
        calls this to inject relevant memories into the LLM prompt.
        """
        memories = self.search(query, k=k)
        if not memories:
            return ""

        lines = ["Relevant memories:"]
        for mem in memories:
            lines.append(f"  - [{mem.memory_type.value}] {mem.content}")
        return "\n".join(lines)

    def delete(self, doc_id: str) -> bool:
        """Delete a memory by ID."""
        if not self._collection:
            return False
        try:
            self._collection.delete(ids=[doc_id])
            return True
        except Exception:
            return False

    @property
    def count(self) -> int:
        """Return the total number of stored memories."""
        if not self._collection:
            return 0
        return self._collection.count()
