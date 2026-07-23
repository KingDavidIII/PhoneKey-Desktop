from __future__ import annotations

from dataclasses import dataclass

from app.config import AppSettings


@dataclass(frozen=True, slots=True)
class ServerSettings:
    host: str
    port: int
    session_token: str
    max_text_characters: int
    max_websocket_bytes: int
    clipboard_enabled: bool
    max_clipboard_bytes: int
    rate_limit_per_second: float
    rate_limit_burst: int
    log_level: str

    @classmethod
    def from_app_settings(cls, settings: AppSettings) -> ServerSettings:
        return cls(
            host="0.0.0.0",
            port=settings.port,
            session_token=settings.session_token,
            max_text_characters=settings.max_text_characters,
            max_websocket_bytes=settings.max_websocket_bytes,
            clipboard_enabled=settings.clipboard_enabled,
            max_clipboard_bytes=settings.max_clipboard_bytes,
            rate_limit_per_second=settings.rate_limit_per_second,
            rate_limit_burst=settings.rate_limit_burst,
            log_level=settings.log_level,
        )
