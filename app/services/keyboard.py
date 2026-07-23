from __future__ import annotations

import asyncio
import logging
import queue
import threading
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass
from typing import Protocol

from app.protocol import KeyboardCommand

logger = logging.getLogger(__name__)


class KeyboardBackend(Protocol):
    def execute(self, command: KeyboardCommand) -> None: ...


class PynputKeyboardBackend:
    """Windows keyboard backend. It is created and used on one dedicated thread."""

    def __init__(self) -> None:
        try:
            from pynput.keyboard import Controller, Key
        except ImportError as exc:
            raise RuntimeError(
                "pynput is not installed. Run: pip install -r requirements.txt"
            ) from exc

        self._controller = Controller()
        self._key_map = {
            "backspace": Key.backspace,
            "enter": Key.enter,
            "space": Key.space,
            "tab": Key.tab,
            "esc": Key.esc,
            "escape": Key.esc,
            "shift": Key.shift,
            "ctrl": Key.ctrl,
            "alt": Key.alt,
            "caps_lock": Key.caps_lock,
            "delete": Key.delete,
            "insert": Key.insert,
            "home": Key.home,
            "end": Key.end,
            "page_up": Key.page_up,
            "page_down": Key.page_down,
            "left": Key.left,
            "right": Key.right,
            "up": Key.up,
            "down": Key.down,
            "win": Key.cmd,
            **{f"f{number}": getattr(Key, f"f{number}") for number in range(1, 13)},
        }

    def execute(self, command: KeyboardCommand) -> None:
        held: list[object] = []
        try:
            for modifier in command.modifiers:
                key = self._key_map[modifier]
                self._controller.press(key)
                held.append(key)

            if command.action == "type":
                if len(command.key) == 1 and command.modifiers:
                    self._controller.tap(command.key)
                else:
                    self._controller.type(command.key)
                return

            target = self._key_map.get(command.key, command.key)
            self._controller.tap(target)
        finally:
            for key in reversed(held):
                try:
                    self._controller.release(key)
                except Exception:
                    logger.exception("Failed to release a modifier key.")


@dataclass(slots=True)
class _WorkItem:
    command: KeyboardCommand
    result: Future[None]


class KeyboardWorker:
    """Serialises all operating-system keyboard work on one dedicated thread."""

    def __init__(
        self,
        backend_factory: Callable[[], KeyboardBackend] = PynputKeyboardBackend,
    ) -> None:
        self._backend_factory = backend_factory
        self._queue: queue.Queue[_WorkItem | None] = queue.Queue()
        self._thread = threading.Thread(
            target=self._run,
            name="phonekey-keyboard-worker",
            daemon=True,
        )
        self._ready = threading.Event()
        self._startup_error: BaseException | None = None
        self._started = False
        self._closed = False

    def start(self, timeout: float = 10.0) -> None:
        if self._started:
            return

        self._started = True
        self._thread.start()
        if not self._ready.wait(timeout):
            raise RuntimeError("Keyboard worker did not start within the expected time.")
        if self._startup_error is not None:
            raise RuntimeError(
                "Unable to initialise the keyboard backend."
            ) from self._startup_error

    async def execute(self, command: KeyboardCommand) -> None:
        if not self._started:
            raise RuntimeError("Keyboard worker has not been started.")
        if self._closed:
            raise RuntimeError("Keyboard worker has already stopped.")

        result: Future[None] = Future()
        self._queue.put(_WorkItem(command=command, result=result))
        await asyncio.wrap_future(result)

    async def close(self) -> None:
        if self._closed:
            return

        self._closed = True
        if self._started and self._thread.is_alive():
            self._queue.put(None)
            await asyncio.to_thread(self._thread.join, 5.0)
            if self._thread.is_alive():
                logger.warning("Keyboard worker did not stop cleanly within five seconds.")

    def _run(self) -> None:
        try:
            backend = self._backend_factory()
        except BaseException as exc:
            self._startup_error = exc
            self._ready.set()
            return

        self._ready.set()
        while True:
            item = self._queue.get()
            if item is None:
                return

            if item.result.cancelled():
                continue

            try:
                backend.execute(item.command)
            except BaseException as exc:
                item.result.set_exception(exc)
            else:
                item.result.set_result(None)
