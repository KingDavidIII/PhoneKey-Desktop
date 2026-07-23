from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Protocol


class TextClipboardBackend(Protocol):
    def read_text(self) -> str: ...

    def write_text(self, value: str) -> None: ...

    def close(self) -> None: ...


class ClipboardValidationError(ValueError):
    """Base class for clipboard validation failures."""


class ClipboardPayloadTooLarge(ClipboardValidationError):
    """Raised when clipboard text exceeds its byte limit."""

    def __init__(
        self,
        actual_bytes: int,
        maximum_bytes: int,
    ) -> None:
        self.actual_bytes = actual_bytes
        self.maximum_bytes = maximum_bytes

        super().__init__(
            f"Clipboard text is {actual_bytes} bytes; the limit is {maximum_bytes} bytes."
        )


class ClipboardContainsNull(ClipboardValidationError):
    """Raised when text contains an unsupported NUL."""


@dataclass(frozen=True, slots=True)
class ClipboardSnapshot:
    text: str
    utf8_bytes: int


class ClipboardService:
    """Async boundary around the Windows clipboard."""

    def __init__(
        self,
        backend: TextClipboardBackend,
        *,
        max_bytes: int,
    ) -> None:
        if max_bytes <= 0:
            raise ValueError("Clipboard byte limit must be greater than zero.")

        self._backend = backend
        self._max_bytes = max_bytes
        self._closed = False

    @property
    def max_bytes(self) -> int:
        return self._max_bytes

    async def read(self) -> ClipboardSnapshot:
        self._ensure_open()

        text = await asyncio.to_thread(self._backend.read_text)

        return self.validate(text)

    async def write(
        self,
        text: str,
    ) -> ClipboardSnapshot:
        self._ensure_open()
        snapshot = self.validate(text)

        await asyncio.to_thread(
            self._backend.write_text,
            text,
        )

        return snapshot

    def validate(
        self,
        text: str,
    ) -> ClipboardSnapshot:
        if "\0" in text:
            raise ClipboardContainsNull("Clipboard text cannot contain NUL characters.")

        utf8_bytes = len(text.encode("utf-8"))

        if utf8_bytes > self._max_bytes:
            raise ClipboardPayloadTooLarge(
                utf8_bytes,
                self._max_bytes,
            )

        return ClipboardSnapshot(
            text=text,
            utf8_bytes=utf8_bytes,
        )

    async def close(self) -> None:
        if self._closed:
            return

        self._closed = True

        await asyncio.to_thread(self._backend.close)

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("Clipboard service has already stopped.")
