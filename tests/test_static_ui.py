from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"


def read_static(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def test_clipboard_interface_elements_are_present() -> None:
    html = read_static("index.html")

    for element_id in (
        "clipboard-mode-button",
        "clipboard-text",
        "clipboard-send-button",
        "clipboard-get-button",
        "clipboard-copy-button",
        "clipboard-clear-button",
    ):
        assert f'id="{element_id}"' in html


def test_clipboard_api_uses_existing_pairing_token() -> None:
    javascript = read_static("app.js")

    assert 'fetch("/api/clipboard", options)' in javascript
    assert "Authorization: `Bearer ${sessionToken}`" in javascript
    assert 'cache: "no-store"' in javascript
    assert 'credentials: "omit"' in javascript


def test_clipboard_limit_is_measured_as_utf8_bytes() -> None:
    javascript = read_static("app.js")

    assert "new TextEncoder().encode(value).length" in javascript
    assert "clipboardCapability.maxBytes" in javascript
    assert 'clipboardCounter.classList.toggle("over", overLimit)' in javascript


def test_service_worker_does_not_cache_private_api_responses() -> None:
    service_worker = read_static("service-worker.js")

    assert 'CACHE_NAME = "phonekey-pro-v5.1"' in service_worker
    assert 'url.pathname.startsWith("/api/")' in service_worker
    assert 'event.request.method !== "GET"' in service_worker


def test_manifest_describes_clipboard_support() -> None:
    manifest = read_static("manifest.webmanifest")

    assert "wireless keyboard and clipboard" in manifest
