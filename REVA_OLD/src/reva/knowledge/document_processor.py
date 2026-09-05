"""Document Processor — extracts text from PDFs, Web pages, and YouTube video transcripts."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from pypdf import PdfReader
from youtube_transcript_api import YouTubeTranscriptApi

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """
    Document Ingestion Processor:
    - PDF text extraction & chunking
    - Web page HTML parsing & cleaning
    - YouTube video transcript extraction & summarization
    """

    @staticmethod
    def process_pdf(file_path: str, chunk_size: int = 1000) -> list[dict[str, Any]]:
        """Extract text from a PDF file and break into semantic chunks."""
        pdf_path = Path(file_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")

        reader = PdfReader(str(pdf_path))
        full_text = []

        for idx, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                full_text.append(f"--- Page {idx + 1} ---\n{text}")

        combined = "\n".join(full_text)
        chunks = DocumentProcessor._chunk_text(combined, chunk_size)

        return [
            {
                "content": chunk,
                "metadata": {
                    "source": pdf_path.name,
                    "type": "pdf",
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                },
            }
            for i, chunk in enumerate(chunks)
        ]

    @staticmethod
    def process_web_text(html_content: str, source_url: str, chunk_size: int = 1000) -> list[dict[str, Any]]:
        """Extract clean text from HTML content and chunk."""
        soup = BeautifulSoup(html_content, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        cleaned_text = soup.get_text(separator="\n").strip()
        lines = [l.strip() for l in cleaned_text.splitlines() if l.strip()]
        text = "\n".join(lines)

        chunks = DocumentProcessor._chunk_text(text, chunk_size)
        return [
            {
                "content": chunk,
                "metadata": {
                    "source": source_url,
                    "type": "web",
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                },
            }
            for i, chunk in enumerate(chunks)
        ]

    @staticmethod
    def process_youtube(url_or_id: str, chunk_size: int = 1000) -> list[dict[str, Any]]:
        """Extract transcript from a YouTube video URL or Video ID."""
        video_id = DocumentProcessor._extract_youtube_id(url_or_id)
        if not video_id:
            raise ValueError(f"Invalid YouTube URL or ID: {url_or_id}")

        try:
            transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
            full_transcript = " ".join([t["text"] for t in transcript_list])

            chunks = DocumentProcessor._chunk_text(full_transcript, chunk_size)
            return [
                {
                    "content": chunk,
                    "metadata": {
                        "source": f"youtube_{video_id}",
                        "type": "youtube",
                        "video_id": video_id,
                        "chunk_index": i,
                        "total_chunks": len(chunks),
                    },
                }
                for i, chunk in enumerate(chunks)
            ]
        except Exception as e:
            logger.error(f"Failed to fetch YouTube transcript for {video_id}: {e}")
            raise RuntimeError(f"Could not retrieve YouTube transcript: {e}")

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 1000, overlap: int = 100) -> list[str]:
        """Split text into overlapping chunks."""
        if not text:
            return []

        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = start + chunk_size
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            start += chunk_size - overlap

        return chunks

    @staticmethod
    def _extract_youtube_id(url_or_id: str) -> str | None:
        """Extract 11-char YouTube video ID from URL or return string if valid."""
        if len(url_or_id) == 11 and not ("/" in url_or_id or "." in url_or_id):
            return url_or_id

        match = re.search(r"(?:v=|\/)([0-9A-Za-z_-]{11})", url_or_id)
        return match.group(1) if match else None
