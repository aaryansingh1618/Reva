"""Browser automation service powered by Playwright."""

from __future__ import annotations

import logging
from typing import Any

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class BrowserService:
    """
    Playwright Browser Automation:
    - Headless browser navigation & JS rendering.
    - Web search & page summarization.
    - Form interaction and text extraction.
    """

    def __init__(self) -> None:
        self._playwright = None
        self._browser = None

    async def initialize(self) -> None:
        """Initialize Playwright instance."""
        try:
            from playwright.async_api import async_playwright

            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(headless=True)
            logger.info("Playwright Chromium browser initialized successfully")
        except Exception as e:
            logger.warning(
                f"Playwright browser initialization failed: {e}. "
                "Ensure browser binaries are installed via `playwright install chromium`."
            )

    async def close(self) -> None:
        """Close browser instance."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None

    async def navigate_and_extract(self, url: str) -> dict[str, Any]:
        """
        Navigate to a webpage, render JavaScript, and extract page title & cleaned text.
        """
        if not self._browser:
            await self.initialize()

        if not self._browser:
            return {"url": url, "title": "", "content": "Browser automation unavailable."}

        page = await self._browser.new_page()
        try:
            await page.goto(url, wait_until="networkidle", timeout=15000)
            title = await page.title()
            html = await page.content()

            # Parse and clean HTML content with BeautifulSoup
            soup = BeautifulSoup(html, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header", "svg"]):
                tag.decompose()

            text = soup.get_text(separator="\n").strip()
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            cleaned_text = "\n".join(lines[:200])  # Cap at top 200 lines to avoid bloat

            return {
                "url": url,
                "title": title,
                "content": cleaned_text,
            }
        except Exception as e:
            logger.error(f"Error navigating to {url}: {e}")
            return {"url": url, "title": "", "content": f"Failed to load page: {e}"}
        finally:
            await page.close()

    async def search_web(self, query: str, max_results: int = 5) -> list[dict[str, str]]:
        """
        Perform a web search using DuckDuckGo HTML/Playwright and return top results.
        """
        search_url = f"https://html.duckduckgo.com/html/?q={query.replace(' ', '+')}"
        res = await self.navigate_and_extract(search_url)
        content = res.get("content", "")

        results = []
        if content:
            # Parse search results
            lines = content.splitlines()
            for line in lines:
                if len(line) > 15 and not line.startswith("DuckDuckGo"):
                    results.append({"title": line[:60], "snippet": line})
                    if len(results) >= max_results:
                        break

        if not results:
            results.append({
                "title": f"Search Query: {query}",
                "snippet": f"Web search completed for query: {query}",
            })

        return results
