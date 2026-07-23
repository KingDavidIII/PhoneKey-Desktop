from __future__ import annotations

import pytest

from app.windows.clipboard import (
    ClipboardError,
    WindowsTextClipboard,
)


class FakeNativeClipboardApi:
    def __init__(
        self,
        text: str = "",
    ) -> None:
        self.text = text
        self.open_failures_remaining = 0
        self.open_calls = 0
        self.close_calls = 0
        self.empty_calls = 0
        self.set_failure = False
        self.freed_handles: list[int] = []
        self._allocated: dict[int, str] = {}
        self._next_handle = 1

    def open_clipboard(self) -> bool:
        self.open_calls += 1

        if self.open_failures_remaining:
            self.open_failures_remaining -= 1
            return False

        return True

    def close_clipboard(self) -> None:
        self.close_calls += 1

    def unicode_text_available(self) -> bool:
        return bool(self.text)

    def read_unicode_text(self) -> str:
        return self.text

    def allocate_unicode_text(
        self,
        value: str,
    ) -> int:
        handle = self._next_handle
        self._next_handle += 1
        self._allocated[handle] = value
        return handle

    def empty_clipboard(self) -> None:
        self.empty_calls += 1
        self.text = ""

    def set_unicode_text(
        self,
        memory: int,
    ) -> None:
        if self.set_failure:
            raise ClipboardError("set failed")

        self.text = self._allocated.pop(memory)

    def free_memory(
        self,
        memory: int,
    ) -> None:
        self.freed_handles.append(memory)
        self._allocated.pop(
            memory,
            None,
        )

    def last_error(self) -> int:
        return 5


def test_read_retries_until_clipboard_opens() -> None:
    api = FakeNativeClipboardApi("hello")
    api.open_failures_remaining = 2

    clipboard = WindowsTextClipboard(
        api=api,
        retry_interval_seconds=0.001,
    )

    assert clipboard.read_text() == "hello"
    assert api.open_calls == 3
    assert api.close_calls == 1


def test_read_returns_empty_when_unicode_text_is_missing() -> None:
    api = FakeNativeClipboardApi()
    clipboard = WindowsTextClipboard(api=api)

    assert clipboard.read_text() == ""
    assert api.close_calls == 1


def test_successful_write_transfers_memory_ownership() -> None:
    api = FakeNativeClipboardApi()
    clipboard = WindowsTextClipboard(api=api)

    clipboard.write_text("PhoneKey")

    assert api.text == "PhoneKey"
    assert api.empty_calls == 1
    assert api.freed_handles == []
    assert api.close_calls == 1


def test_failed_write_releases_allocated_memory() -> None:
    api = FakeNativeClipboardApi()
    api.set_failure = True

    clipboard = WindowsTextClipboard(api=api)

    with pytest.raises(
        ClipboardError,
        match="set failed",
    ):
        clipboard.write_text("PhoneKey")

    assert api.freed_handles == [1]
    assert api.close_calls == 1


def test_busy_clipboard_raises_after_timeout() -> None:
    api = FakeNativeClipboardApi()
    api.open_failures_remaining = 100
    ticks = iter([0.0, 0.0, 1.0])

    clipboard = WindowsTextClipboard(
        api=api,
        open_timeout_seconds=0.5,
        retry_interval_seconds=0.01,
        sleep=lambda _: None,
        monotonic=lambda: next(ticks),
    )

    with pytest.raises(
        ClipboardError,
        match="busy",
    ):
        clipboard.read_text()

    assert api.close_calls == 0
