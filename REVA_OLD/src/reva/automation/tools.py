"""LangChain tool definitions for Reva Automation Engine."""

from __future__ import annotations

import asyncio
from langchain_core.tools import tool

from reva.automation.browser import BrowserService
from reva.automation.os_tools import OSAutomationService

_browser_service = BrowserService()


@tool
def web_search_tool(query: str) -> str:
    """
    Search the web for real-time information, news, documentation, or answers.
    Args:
        query: The search query string.
    """
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    results = loop.run_until_complete(_browser_service.search_web(query))
    if not results:
        return f"No results found for '{query}'."

    formatted = [f"- {r.get('title')}: {r.get('snippet')}" for r in results]
    return "\n".join(formatted)


@tool
def browse_webpage_tool(url: str) -> str:
    """
    Navigate to a webpage URL, render content, and extract text.
    Args:
        url: The web URL to navigate and extract.
    """
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    res = loop.run_until_complete(_browser_service.navigate_and_extract(url))
    return f"Title: {res.get('title')}\n\nContent:\n{res.get('content')}"


@tool
def open_app_tool(app_name: str) -> str:
    """
    Launch a desktop application like VS Code, Chrome, Notepad, Calculator, etc.
    Args:
        app_name: Name of the application (e.g. 'vscode', 'chrome', 'notepad').
    """
    res = OSAutomationService.open_application(app_name)
    return res.get("message", "Application open action triggered.")


@tool
def run_python_tool(code: str) -> str:
    """
    Safely execute a Python script and return stdout/stderr.
    Args:
        code: Python script code to execute.
    """
    res = OSAutomationService.run_python_script(code)
    stdout = res.get("stdout", "")
    stderr = res.get("stderr", "")
    return f"Stdout:\n{stdout}\n\nStderr:\n{stderr}"


# Export list of all tools for LangGraph / Brain integration
REVA_AUTOMATION_TOOLS = [
    web_search_tool,
    browse_webpage_tool,
    open_app_tool,
    run_python_tool,
]
