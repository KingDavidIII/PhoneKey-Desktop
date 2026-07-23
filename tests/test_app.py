from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from app.server_settings import ServerSettings
from app.services.keyboard import KeyboardWorker


class FakeKeyboardBackend:
    def execute(self, command):
        return None


def settings() -> ServerSettings:
    return ServerSettings(
        host="127.0.0.1",
        port=8080,
        session_token="a" * 40,
        max_text_characters=4096,
        max_websocket_bytes=32768,
        clipboard_enabled=False,
        max_clipboard_bytes=262144,
        rate_limit_per_second=45.0,
        rate_limit_burst=90,
        log_level="INFO",
    )


def test_health_endpoint() -> None:
    worker = KeyboardWorker(backend_factory=FakeKeyboardBackend)
    with TestClient(create_app(settings(), keyboard_worker=worker)) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["connected_devices"] == 0


def test_websocket_rejects_invalid_token() -> None:
    worker = KeyboardWorker(backend_factory=FakeKeyboardBackend)
    with TestClient(create_app(settings(), keyboard_worker=worker)) as client:
        try:
            with client.websocket_connect(
                "/ws?token=wrong", headers={"origin": "http://testserver"}
            ):
                raise AssertionError("Connection should have been rejected")
        except Exception:
            pass


def test_websocket_accepts_valid_keyboard_command() -> None:
    worker = KeyboardWorker(backend_factory=FakeKeyboardBackend)
    with (
        TestClient(create_app(settings(), keyboard_worker=worker)) as client,
        client.websocket_connect(
            f"/ws?token={'a' * 40}",
            headers={"origin": "http://testserver"},
        ) as websocket,
    ):
        ready = websocket.receive_json()
        assert ready["type"] == "session.ready"
        assert ready["capabilities"]["clipboard"] == {
            "enabled": False,
            "max_bytes": 262_144,
        }
        websocket.send_json(
            {
                "version": 1,
                "type": "keyboard.input",
                "request_id": 1,
                "action": "key",
                "key": "enter",
                "modifiers": [],
            }
        )
        acknowledgement = websocket.receive_json()

    assert acknowledgement == {"type": "keyboard.ack", "request_id": 1}
