from __future__ import annotations

import pytest
from PySide6.QtCore import QByteArray

from app.desktop import main_window


class RecordingPixmap:
    def __init__(self) -> None:
        self.loaded_data: QByteArray | None = None

    def loadFromData(
        self,
        data: QByteArray,
    ) -> bool:
        self.loaded_data = data
        return True


class RejectingPixmap:
    def loadFromData(
        self,
        data: QByteArray,
    ) -> bool:
        del data
        return False


def test_qr_pixmap_loader_uses_qbytearray(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        main_window,
        "QPixmap",
        RecordingPixmap,
    )

    png_data = b"\x89PNG\r\n\x1a\nPhoneKey-test-data"

    pixmap = main_window._load_png_pixmap(png_data)

    assert isinstance(
        pixmap,
        RecordingPixmap,
    )
    assert pixmap.loaded_data == QByteArray(png_data)


def test_qr_pixmap_loader_rejects_invalid_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        main_window,
        "QPixmap",
        RejectingPixmap,
    )

    with pytest.raises(
        RuntimeError,
        match="generated QR-code image",
    ):
        main_window._load_png_pixmap(b"invalid-image")
