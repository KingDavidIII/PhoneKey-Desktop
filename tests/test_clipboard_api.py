from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app
from app.server_settings import ServerSettings
from app.services.clipboard import (
    ClipboardService,
)
from app.services.keyboard import KeyboardWorker
from app.windows.clipboard import ClipboardError


class FakeKeyboardBackend:
    def execute(self, command):
        return None


class FakeClipboardBackend:
    def __init__(
        self,
        text: str = "",
    ) -> None:
        self.text = text
        self.write_calls: list[str] = []
        self.close_calls = 0
        self.failure: ClipboardError | None = None

    def read_text(self) -> str:
        if self.failure is not None:
            raise self.failure

        return self.text

    def write_text(
        self,
        value: str,
    ) -> None:
        if self.failure is not None:
            raise self.failure

        self.write_calls.append(value)
        self.text = value

    def close(self) -> None:
        self.close_calls += 1


def settings(
    *,
    clipboard_enabled: bool = True,
    max_clipboard_bytes: int = 262_144,
) -> ServerSettings:
    return ServerSettings(
        host="127.0.0.1",
        port=8080,
        session_token="a" * 40,
        max_text_characters=4_096,
        max_websocket_bytes=32_768,
        clipboard_enabled=clipboard_enabled,
        max_clipboard_bytes=max_clipboard_bytes,
        rate_limit_per_second=45.0,
        rate_limit_burst=90,
        log_level="INFO",
    )


def authorization_headers() -> dict[str, str]:
    return {"Authorization": (f"Bearer {'a' * 40}")}


def create_clipboard_app(
    backend: FakeClipboardBackend,
    *,
    max_bytes: int = 262_144,
) -> tuple[FastAPI, ClipboardService]:
    worker = KeyboardWorker(backend_factory=FakeKeyboardBackend)

    service = ClipboardService(
        backend,
        max_bytes=max_bytes,
    )

    app = create_app(
        settings(max_clipboard_bytes=max_bytes),
        keyboard_worker=worker,
        clipboard_service=service,
    )

    return app, service


def test_clipboard_endpoint_requires_token_before_body_validation() -> None:
    backend = FakeClipboardBackend("PhoneKey")
    app, _ = create_clipboard_app(backend)

    with TestClient(app) as client:
        response = client.put(
            "/api/clipboard",
            content=b"not-json",
            headers={"Content-Type": "application/json"},
        )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["error"]["code"] == "invalid_token"


def test_clipboard_read_returns_current_text() -> None:
    backend = FakeClipboardBackend("PhoneKey")
    app, _ = create_clipboard_app(backend)

    with TestClient(app) as client:
        response = client.get(
            "/api/clipboard",
            headers=authorization_headers(),
        )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "text": "PhoneKey",
        "utf8_bytes": 8,
        "max_bytes": 262_144,
    }


def test_clipboard_write_updates_backend() -> None:
    backend = FakeClipboardBackend()
    app, _ = create_clipboard_app(backend)

    with TestClient(app) as client:
        response = client.put(
            "/api/clipboard",
            headers=authorization_headers(),
            json={"text": "From phone"},
        )

    assert response.status_code == 200
    assert response.json()["text"] == "From phone"
    assert backend.write_calls == ["From phone"]


def test_clipboard_write_rejects_invalid_json() -> None:
    backend = FakeClipboardBackend()
    app, _ = create_clipboard_app(backend)

    with TestClient(app) as client:
        response = client.put(
            "/api/clipboard",
            headers={
                **authorization_headers(),
                "Content-Type": "application/json",
            },
            content=b"not-json",
        )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_clipboard_request_body_limit_is_enforced() -> None:
    backend = FakeClipboardBackend()
    app, _ = create_clipboard_app(
        backend,
        max_bytes=1_024,
    )

    with TestClient(app) as client:
        response = client.put(
            "/api/clipboard",
            headers=authorization_headers(),
            content=b"x" * 10_241,
        )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_clipboard_write_rejects_oversized_text() -> None:
    backend = FakeClipboardBackend()
    app, _ = create_clipboard_app(
        backend,
        max_bytes=1_024,
    )

    with TestClient(app) as client:
        response = client.put(
            "/api/clipboard",
            headers=authorization_headers(),
            json={"text": "x" * 1_025},
        )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "clipboard_too_large"
    assert backend.write_calls == []


def test_clipboard_write_rejects_nul_text() -> None:
    backend = FakeClipboardBackend()
    app, _ = create_clipboard_app(backend)

    with TestClient(app) as client:
        response = client.put(
            "/api/clipboard",
            headers=authorization_headers(),
            json={"text": "before\u0000after"},
        )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_clipboard_text"
    assert backend.write_calls == []


def test_clipboard_endpoint_reports_disabled_feature() -> None:
    worker = KeyboardWorker(backend_factory=FakeKeyboardBackend)

    disabled_app = create_app(
        settings(clipboard_enabled=False),
        keyboard_worker=worker,
    )

    with TestClient(disabled_app) as client:
        response = client.get(
            "/api/clipboard",
            headers=authorization_headers(),
        )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "clipboard_disabled"


def test_clipboard_backend_failure_is_sanitized() -> None:
    backend = FakeClipboardBackend()
    backend.failure = ClipboardError("sensitive native details")

    app, _ = create_clipboard_app(backend)

    with TestClient(app) as client:
        response = client.get(
            "/api/clipboard",
            headers=authorization_headers(),
        )

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "clipboard_unavailable",
            "message": ("The Windows clipboard is temporarily unavailable."),
        }
    }


def test_clipboard_service_closes_with_application() -> None:
    backend = FakeClipboardBackend()
    app, _ = create_clipboard_app(backend)

    with TestClient(app):
        assert backend.close_calls == 0

    assert backend.close_calls == 1


def test_clipboard_service_limit_must_match_server() -> None:
    worker = KeyboardWorker(backend_factory=FakeKeyboardBackend)

    service = ClipboardService(
        FakeClipboardBackend(),
        max_bytes=1_024,
    )

    with pytest.raises(
        ValueError,
        match="must match",
    ):
        create_app(
            settings(max_clipboard_bytes=2_048),
            keyboard_worker=worker,
            clipboard_service=service,
        )
