from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.middleware.base import RequestResponseEndpoint

from app import __version__
from app.protocol import KeyboardCommand
from app.security import TokenBucket, origin_matches_host, token_matches
from app.server_settings import ServerSettings
from app.services.keyboard import KeyboardWorker

logger = logging.getLogger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"
EventCallback = Callable[[str, dict[str, Any]], None]


def _emit(
    callback: EventCallback | None,
    event_name: str,
    **payload: Any,
) -> None:
    if callback is None:
        return
    try:
        callback(event_name, payload)
    except Exception:
        logger.debug("Desktop event callback failed.", exc_info=True)


def create_app(
    settings: ServerSettings,
    keyboard_worker: KeyboardWorker | None = None,
    event_callback: EventCallback | None = None,
) -> FastAPI:
    worker = keyboard_worker or KeyboardWorker()
    connected_clients: set[int] = set()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        worker.start()
        logger.info("Keyboard worker started.")
        _emit(event_callback, "keyboard_ready")
        try:
            yield
        finally:
            await worker.close()
            logger.info("Keyboard worker stopped.")

    app = FastAPI(
        title="PhoneKey Desktop",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.keyboard_worker = worker

    app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")

    @app.middleware("http")
    async def security_headers(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        response = await call_next(request)
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            "connect-src 'self' ws: wss:; "
            "manifest-src 'self'; "
            "object-src 'none'; "
            "base-uri 'none'; "
            "frame-ancestors 'none'"
        )
        if request.url.path in {"/", "/index.html"}:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/manifest.webmanifest", include_in_schema=False)
    async def manifest() -> FileResponse:
        return FileResponse(
            STATIC_DIR / "manifest.webmanifest",
            media_type="application/manifest+json",
        )

    @app.get("/service-worker.js", include_in_schema=False)
    async def service_worker() -> FileResponse:
        return FileResponse(
            STATIC_DIR / "service-worker.js",
            media_type="application/javascript",
            headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
        )

    @app.get("/icon.svg", include_in_schema=False)
    async def icon() -> FileResponse:
        return FileResponse(STATIC_DIR / "icon.svg", media_type="image/svg+xml")

    @app.get("/api/health", include_in_schema=False)
    async def health() -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "version": __version__,
                "connected_devices": len(connected_clients),
            }
        )

    @app.websocket("/ws")
    async def keyboard_socket(websocket: WebSocket) -> None:
        token = websocket.query_params.get("token")
        if not token_matches(token, settings.session_token):
            await websocket.close(code=1008, reason="Invalid pairing token.")
            return

        if not origin_matches_host(
            websocket.headers.get("origin"),
            websocket.headers.get("host"),
        ):
            await websocket.close(code=1008, reason="Cross-origin connection rejected.")
            return

        await websocket.accept()
        client = websocket.client.host if websocket.client else "unknown"
        client_id = id(websocket)
        connected_clients.add(client_id)
        limiter = TokenBucket(
            refill_rate=settings.rate_limit_per_second,
            capacity=float(settings.rate_limit_burst),
        )
        logger.info("Phone connected from %s.", client)
        _emit(
            event_callback,
            "client_connected",
            address=client,
            count=len(connected_clients),
        )

        await websocket.send_json(
            {
                "type": "session.ready",
                "version": __version__,
                "max_text_characters": settings.max_text_characters,
            }
        )

        try:
            while True:
                raw = await websocket.receive_text()
                if len(raw.encode("utf-8")) > settings.max_websocket_bytes:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "message_too_large",
                            "message": "Message is too large.",
                        }
                    )
                    continue

                if not limiter.consume():
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "rate_limited",
                            "message": "Input is arriving too quickly. Slow down briefly.",
                        }
                    )
                    continue

                try:
                    command = KeyboardCommand.model_validate_json(raw)
                except ValidationError as exc:
                    logger.debug("Rejected invalid command from %s: %s", client, exc)
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "invalid_command",
                            "message": "The keyboard command was invalid.",
                        }
                    )
                    continue

                if len(command.key) > settings.max_text_characters:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "text_too_large",
                            "message": "The text payload exceeds the configured limit.",
                        }
                    )
                    continue

                try:
                    await worker.execute(command)
                except Exception:
                    logger.exception("Keyboard command failed for client %s.", client)
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "keyboard_failure",
                            "message": "Windows rejected the keyboard input.",
                        }
                    )
                    continue

                await websocket.send_json(
                    {"type": "keyboard.ack", "request_id": command.request_id}
                )
        except WebSocketDisconnect:
            pass
        finally:
            connected_clients.discard(client_id)
            logger.info("Phone disconnected from %s.", client)
            _emit(
                event_callback,
                "client_disconnected",
                address=client,
                count=len(connected_clients),
            )

    return app
