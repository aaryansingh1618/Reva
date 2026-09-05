"""CLI Smart Glasses Simulator — captures screen/camera and sends to Glasses Gateway."""

from __future__ import annotations

import base64
import json
import asyncio
from datetime import datetime

import httpx

from reva.vision.screen import ScreenCaptureService


async def simulate_glasses_frame(
    prompt: str = "What do I see through my glasses?",
    server_url: str = "http://127.0.0.1:8000",
) -> dict:
    """
    Simulate a smart glasses frame capture by taking a screenshot,
    encoding it as base64, and sending it to the Reva Glasses Gateway API.
    """
    screen = ScreenCaptureService()
    image_bytes = screen.capture_screen()
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")

    payload = {
        "image_b64": image_b64,
        "prompt": prompt,
        "device_id": "simulated_glasses_cli",
        "timestamp": datetime.now().isoformat(),
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(f"{server_url}/glasses/frame", json=payload)
        if resp.status_code == 200:
            return resp.json()
        else:
            return {"error": f"Server returned {resp.status_code}: {resp.text}"}


def run_simulator(prompt: str = "What do I see through my glasses?"):
    """Synchronous helper for CLI execution."""
    return asyncio.run(simulate_glasses_frame(prompt=prompt))
