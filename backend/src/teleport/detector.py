"""Detecção de mãos e rosto com MediaPipe."""

import io
import os
from dataclasses import dataclass
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision
from PIL import Image

from teleport.gesture import Point, is_teleport_gesture

MODELS_DIR = Path(os.environ.get("TELEPORT_MODELS_DIR", "models"))


@dataclass(frozen=True)
class Box:
    """Retângulo em coordenadas normalizadas (0 a 1) do frame."""

    label: str  # "face", "hand" ou "gesture" (mão fazendo o gesto)
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class Detection:
    gesture: bool
    person: bool
    boxes: tuple[Box, ...] = ()


class GestureDetector:
    """Procura o gesto de teletransporte em frames JPEG."""

    def __init__(self, models_dir: Path = MODELS_DIR) -> None:
        self._hands = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                base_options=_model(models_dir / "hand_landmarker.task"),
                num_hands=2,
            )
        )
        self._faces = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(
                base_options=_model(models_dir / "face_landmarker.task"),
            )
        )
        # A mão sobre a testa pode esconder o rosto; reaproveitamos o último.
        self._last_face: list[Point] | None = None

    def detect(self, jpeg: bytes) -> Detection:
        pixels = np.asarray(Image.open(io.BytesIO(jpeg)).convert("RGB"))
        height, width = pixels.shape[:2]
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=pixels)

        faces = self._faces.detect(image).face_landmarks
        hands = [
            _to_pixels(hand, width, height)
            for hand in self._hands.detect(image).hand_landmarks
        ]
        boxes = []
        if faces:
            self._last_face = _to_pixels(faces[0], width, height)
            boxes.append(_box("face", self._last_face, width, height))

        gesture = False
        for hand in hands:
            on_forehead = self._last_face is not None and is_teleport_gesture(
                hand, self._last_face
            )
            gesture = gesture or on_forehead
            label = "gesture" if on_forehead else "hand"
            boxes.append(_box(label, hand, width, height))

        return Detection(
            gesture=gesture, person=bool(faces or hands), boxes=tuple(boxes)
        )

    def close(self) -> None:
        self._hands.close()
        self._faces.close()


def _model(path: Path) -> BaseOptions:
    return BaseOptions(model_asset_path=str(path))


def _to_pixels(landmarks, width: int, height: int) -> list[Point]:
    return [(point.x * width, point.y * height) for point in landmarks]


def _box(label: str, points: list[Point], width: int, height: int) -> Box:
    """Menor retângulo que contém os pontos, normalizado pelo tamanho do frame."""
    xs = [x / width for x, _ in points]
    ys = [y / height for _, y in points]
    left, top = max(min(xs), 0.0), max(min(ys), 0.0)
    right, bottom = min(max(xs), 1.0), min(max(ys), 1.0)
    return Box(label, left, top, right - left, bottom - top)
