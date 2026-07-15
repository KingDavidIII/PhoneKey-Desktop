from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable
from typing import Any

import uvicorn

from app.main import create_app
from app.server_settings import ServerSettings


logger = logging.getLogger(__name__)
EventCallback = Callable[[str, dict[str, Any]], None]


class ServerController:
    """Owns one embedded Uvicorn server running on a dedicated thread."""

    def __init__(self, event_callback: EventCallback | None = None) -> None:
        self._event_callback = event_callback
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._server: uvicorn.Server | None = None
        self._state = "stopped"

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    @property
    def is_running(self) -> bool:
        return self.state in {"starting", "running", "stopping"}

    def start(self, settings: ServerSettings) -> bool:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return False

            self._state = "starting"
            self._emit("server_starting", port=settings.port)
            self._thread = threading.Thread(
                target=self._run,
                args=(settings,),
                name="phonekey-web-server",
                daemon=True,
            )
            self._thread.start()
            return True

    def stop(self, timeout: float = 8.0, *, wait: bool = False) -> None:
        with self._lock:
            server = self._server
            thread = self._thread
            if server is None or thread is None:
                self._state = "stopped"
                return
            self._state = "stopping"
            server.should_exit = True
            self._emit("server_stopping")

        if wait and thread.is_alive() and threading.current_thread() is not thread:
            thread.join(timeout)

        if wait and thread.is_alive():
            logger.warning("Embedded server did not stop within %.1f seconds.", timeout)
            self._emit("server_stop_timeout")

    def _run(self, settings: ServerSettings) -> None:
        try:
            application = create_app(settings, event_callback=self._event_callback)
            config = uvicorn.Config(
                application,
                host=settings.host,
                port=settings.port,
                log_level=settings.log_level.lower(),
                access_log=False,
                log_config=None,
                ws_max_size=settings.max_websocket_bytes,
                ws_ping_interval=20.0,
                ws_ping_timeout=20.0,
            )
            server = uvicorn.Server(config)
            with self._lock:
                self._server = server

            asyncio.run(self._serve(server, settings.port))
        except BaseException as exc:
            logger.exception("Embedded server failed.")
            self._emit("server_error", message=str(exc) or exc.__class__.__name__)
        finally:
            with self._lock:
                self._state = "stopped"
                self._server = None
                self._thread = None
            self._emit("server_stopped")

    async def _serve(self, server: uvicorn.Server, port: int) -> None:
        task = asyncio.create_task(server.serve())
        while not task.done() and not server.started:
            await asyncio.sleep(0.05)

        if server.started:
            with self._lock:
                self._state = "running"
            self._emit("server_started", port=port)

        await task

    def _emit(self, event_name: str, **payload: Any) -> None:
        if self._event_callback is None:
            return
        try:
            self._event_callback(event_name, payload)
        except Exception:
            logger.debug("Server event callback failed.", exc_info=True)
