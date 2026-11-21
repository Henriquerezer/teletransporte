"""API HTTP/WebSocket do backend de teletransporte."""

import asyncio
import os
import time
from collections.abc import Iterator
from dataclasses import asdict
from typing import Annotated

from fastapi import Depends, FastAPI, WebSocket, WebSocketDisconnect

from teleport.detector import GestureDetector
from teleport.toggle import TeleportToggle

app = FastAPI(title="Teletransporte")

DEBUG_VALUES = {"1", "true", "yes", "on"}


def detector_session() -> Iterator[GestureDetector]:
    detector = GestureDetector()
    try:
        yield detector
    finally:
        detector.close()


def new_toggle() -> TeleportToggle:
    return TeleportToggle()


def debug_enabled() -> bool:
    """Com TELEPORT_DEBUG ligado, a resposta inclui as caixas detectadas."""
    return os.environ.get("TELEPORT_DEBUG", "").strip().lower() in DEBUG_VALUES


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws")
async def frames(
    websocket: WebSocket,
    detector: Annotated[GestureDetector, Depends(detector_session)],
    toggle: Annotated[TeleportToggle, Depends(new_toggle)],
    debug: Annotated[bool, Depends(debug_enabled)],
) -> None:
    """Recebe frames JPEG e responde a cada um com o estado do teletransporte.

    Como cada frame tem exatamente uma resposta, o cliente controla o ritmo:
    só envia o próximo frame depois de receber a resposta do anterior.
    """
    await websocket.accept()
    try:
        while True:
            jpeg = await websocket.receive_bytes()
            detection = await asyncio.to_thread(detector.detect, jpeg)
            changed = toggle.update(detection.gesture, time.monotonic())
            state = {
                "visible": toggle.visible,
                "changed": changed,
                "gesture": detection.gesture,
                "person": detection.person,
            }
            if debug:
                state["boxes"] = [asdict(box) for box in detection.boxes]
            await websocket.send_json(state)
    except WebSocketDisconnect:
        pass
