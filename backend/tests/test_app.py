import pytest
from fastapi.testclient import TestClient

from teleport.app import app, debug_enabled, detector_session, new_toggle
from teleport.detector import Box, Detection
from teleport.toggle import TeleportToggle

GESTURE = b"gesture"
NOTHING = b"nothing"
FACE = Box("face", 0.25, 0.1, 0.5, 0.6)


class FakeDetector:
    """Interpreta o conteúdo do frame como o resultado da detecção."""

    def detect(self, jpeg):
        found = jpeg == GESTURE
        return Detection(gesture=found, person=found, boxes=(FACE,) if found else ())


@pytest.fixture
def client():
    app.dependency_overrides[detector_session] = FakeDetector
    app.dependency_overrides[new_toggle] = lambda: TeleportToggle(
        hold_seconds=0, cooldown_seconds=0
    )
    app.dependency_overrides[debug_enabled] = lambda: False
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_gesture_toggles_visibility(client):
    with client.websocket_connect("/ws") as ws:
        ws.send_bytes(NOTHING)
        assert ws.receive_json() == {
            "visible": True,
            "changed": False,
            "gesture": False,
            "person": False,
        }

        ws.send_bytes(GESTURE)
        assert ws.receive_json()["visible"] is False

        ws.send_bytes(NOTHING)
        ws.receive_json()
        ws.send_bytes(GESTURE)
        response = ws.receive_json()
        assert response["visible"] is True
        assert response["changed"] is True


def test_boxes_are_hidden_without_debug(client):
    with client.websocket_connect("/ws") as ws:
        ws.send_bytes(GESTURE)
        assert "boxes" not in ws.receive_json()


def test_debug_sends_boxes(client):
    app.dependency_overrides[debug_enabled] = lambda: True
    with client.websocket_connect("/ws") as ws:
        ws.send_bytes(GESTURE)
        assert ws.receive_json()["boxes"] == [
            {"label": "face", "x": 0.25, "y": 0.1, "width": 0.5, "height": 0.6}
        ]


@pytest.mark.parametrize(
    ("value", "expected"),
    [("true", True), ("1", True), ("ON", True), ("false", False), ("", False)],
)
def test_debug_enabled_reads_env(monkeypatch, value, expected):
    monkeypatch.setenv("TELEPORT_DEBUG", value)

    assert debug_enabled() is expected
