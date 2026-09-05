"""Automation Service — central coordinator for browser and OS actions."""

from __future__ import annotations

import logging
from typing import Any

from reva.automation.browser import BrowserService
from reva.automation.os_tools import OSAutomationService
from reva.automation.tools import REVA_AUTOMATION_TOOLS

logger = logging.getLogger(__name__)


class AutomationService:
    """
    Automation Service:
    - Coordinates browser interactions (Playwright)
    - Coordinates local desktop OS operations
    - Exposes registered tools for the Brain engine
    """

    def __init__(self) -> None:
        self.browser = BrowserService()
        self.os = OSAutomationService()
        self.tools = REVA_AUTOMATION_TOOLS

    async def initialize(self) -> None:
        """Initialize background automation subsystems."""
        await self.browser.initialize()

    async def close(self) -> None:
        """Shutdown background automation subsystems."""
        await self.browser.close()

    async def browse(self, url: str) -> dict[str, Any]:
        """Navigate and extract webpage text."""
        return await self.browser.navigate_and_extract(url)

    async def search(self, query: str) -> list[dict[str, str]]:
        """Perform web search."""
        return await self.browser.search_web(query)

    def run_python(self, code: str) -> dict[str, str]:
        """Execute Python script snippet."""
        return self.os.run_python_script(code)

    def open_app(self, app_name: str) -> dict[str, str]:
        """Open desktop application."""
        return self.os.open_application(app_name)
