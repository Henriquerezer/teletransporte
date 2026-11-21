import io

import pytest
from PIL import Image

from teleport.detector import MODELS_DIR, Box, GestureDetector, _box

needs_models = pytest.mark.skipif(
    not (MODELS_DIR / "hand_landmarker.task").exists(),
    reason="modelos do MediaPipe não baixados",
)


@needs_models
def test_empty_frame_has_no_person():
    buffer = io.BytesIO()
    Image.new("RGB", (320, 240), "gray").save(buffer, format="JPEG")
    detector = GestureDetector()

    detection = detector.detect(buffer.getvalue())
    detector.close()

    assert not detection.gesture
    assert not detection.person


def test_box_is_normalized_and_clamped():
    box = _box("hand", [(-10, 20), (160, 120)], width=320, height=240)

    assert box == Box("hand", 0.0, 1 / 12, 0.5, 5 / 12)
