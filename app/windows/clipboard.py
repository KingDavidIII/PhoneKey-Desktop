from __future__ import annotations

import ctypes
import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from ctypes import wintypes
from typing import Protocol

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002


class ClipboardError(RuntimeError):
    """Raised when the Windows clipboard cannot be accessed safely."""


class _NativeClipboardApi(Protocol):
    def open_clipboard(self) -> bool: ...

    def close_clipboard(self) -> None: ...

    def unicode_text_available(self) -> bool: ...

    def read_unicode_text(self) -> str: ...

    def allocate_unicode_text(self, value: str) -> int: ...

    def empty_clipboard(self) -> None: ...

    def set_unicode_text(self, memory: int) -> None: ...

    def free_memory(self, memory: int) -> None: ...

    def last_error(self) -> int: ...


class _Win32ClipboardApi:
    """Strongly typed subset of the Win32 clipboard and memory APIs."""

    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("PhoneKey clipboard support is available on Windows only.")

        self._user32 = ctypes.WinDLL(
            "user32",
            use_last_error=True,
        )
        self._kernel32 = ctypes.WinDLL(
            "kernel32",
            use_last_error=True,
        )

        self._user32.OpenClipboard.argtypes = (wintypes.HWND,)
        self._user32.OpenClipboard.restype = wintypes.BOOL

        self._user32.CloseClipboard.argtypes = ()
        self._user32.CloseClipboard.restype = wintypes.BOOL

        self._user32.EmptyClipboard.argtypes = ()
        self._user32.EmptyClipboard.restype = wintypes.BOOL

        self._user32.IsClipboardFormatAvailable.argtypes = (wintypes.UINT,)
        self._user32.IsClipboardFormatAvailable.restype = wintypes.BOOL

        self._user32.GetClipboardData.argtypes = (wintypes.UINT,)
        self._user32.GetClipboardData.restype = wintypes.HANDLE

        self._user32.SetClipboardData.argtypes = (
            wintypes.UINT,
            wintypes.HANDLE,
        )
        self._user32.SetClipboardData.restype = wintypes.HANDLE

        self._kernel32.GlobalAlloc.argtypes = (
            wintypes.UINT,
            ctypes.c_size_t,
        )
        self._kernel32.GlobalAlloc.restype = wintypes.HGLOBAL

        self._kernel32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
        self._kernel32.GlobalLock.restype = wintypes.LPVOID

        self._kernel32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
        self._kernel32.GlobalUnlock.restype = wintypes.BOOL

        self._kernel32.GlobalFree.argtypes = (wintypes.HGLOBAL,)
        self._kernel32.GlobalFree.restype = wintypes.HGLOBAL

    def open_clipboard(self) -> bool:
        return bool(self._user32.OpenClipboard(None))

    def close_clipboard(self) -> None:
        self._user32.CloseClipboard()

    def unicode_text_available(self) -> bool:
        return bool(self._user32.IsClipboardFormatAvailable(CF_UNICODETEXT))

    def read_unicode_text(self) -> str:
        handle = self._user32.GetClipboardData(CF_UNICODETEXT)

        if not handle:
            raise ClipboardError(
                "Windows reported Unicode clipboard data but "
                "did not return it "
                f"(Win32 error {self.last_error()})."
            )

        pointer = self._kernel32.GlobalLock(handle)

        if not pointer:
            raise ClipboardError(
                f"Unable to lock clipboard memory (Win32 error {self.last_error()})."
            )

        try:
            return ctypes.wstring_at(pointer)
        finally:
            self._kernel32.GlobalUnlock(handle)

    def allocate_unicode_text(self, value: str) -> int:
        encoded = (value + "\0").encode("utf-16-le")

        memory = self._kernel32.GlobalAlloc(
            GMEM_MOVEABLE,
            len(encoded),
        )

        if not memory:
            raise ClipboardError(
                f"Unable to allocate clipboard memory (Win32 error {self.last_error()})."
            )

        pointer = self._kernel32.GlobalLock(memory)

        if not pointer:
            error_code = self.last_error()
            self._kernel32.GlobalFree(memory)

            raise ClipboardError(
                f"Unable to lock allocated clipboard memory (Win32 error {error_code})."
            )

        try:
            ctypes.memmove(
                pointer,
                encoded,
                len(encoded),
            )
        finally:
            self._kernel32.GlobalUnlock(memory)

        return int(memory)

    def empty_clipboard(self) -> None:
        if not self._user32.EmptyClipboard():
            raise ClipboardError(
                f"Unable to clear the Windows clipboard (Win32 error {self.last_error()})."
            )

    def set_unicode_text(self, memory: int) -> None:
        result = self._user32.SetClipboardData(
            CF_UNICODETEXT,
            memory,
        )

        if not result:
            raise ClipboardError(
                f"Unable to place text on the Windows clipboard (Win32 error {self.last_error()})."
            )

    def free_memory(self, memory: int) -> None:
        self._kernel32.GlobalFree(memory)

    def last_error(self) -> int:
        return ctypes.get_last_error()


class WindowsTextClipboard:
    """Thread-safe Unicode clipboard adapter backed by Win32."""

    def __init__(
        self,
        *,
        open_timeout_seconds: float = 0.75,
        retry_interval_seconds: float = 0.025,
        api: _NativeClipboardApi | None = None,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if open_timeout_seconds <= 0:
            raise ValueError("Clipboard open timeout must be greater than zero.")

        if retry_interval_seconds <= 0:
            raise ValueError("Clipboard retry interval must be greater than zero.")

        self._api: _NativeClipboardApi = api or _Win32ClipboardApi()
        self._lock = threading.RLock()
        self._open_timeout_seconds = open_timeout_seconds
        self._retry_interval_seconds = retry_interval_seconds
        self._sleep = sleep
        self._monotonic = monotonic

    @contextmanager
    def _opened(self) -> Iterator[None]:
        deadline = self._monotonic() + self._open_timeout_seconds

        while not self._api.open_clipboard():
            if self._monotonic() >= deadline:
                raise ClipboardError(
                    "The Windows clipboard is busy and could "
                    "not be opened "
                    f"(Win32 error {self._api.last_error()})."
                )

            self._sleep(self._retry_interval_seconds)

        try:
            yield
        finally:
            self._api.close_clipboard()

    def read_text(self) -> str:
        with self._lock, self._opened():
            if not self._api.unicode_text_available():
                return ""

            return self._api.read_unicode_text()

    def write_text(self, value: str) -> None:
        memory = self._api.allocate_unicode_text(value)
        ownership_transferred = False

        try:
            with self._lock, self._opened():
                self._api.empty_clipboard()
                self._api.set_unicode_text(memory)
                ownership_transferred = True
        finally:
            if not ownership_transferred:
                self._api.free_memory(memory)

    def close(self) -> None:
        """No persistent native resources are retained."""
