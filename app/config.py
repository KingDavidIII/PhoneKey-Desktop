from __future__ import annotations

import json
import secrets
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from app.bootstrap import app_data_dir


class ConfigurationError(ValueError):
    """Raised when persisted configuration is invalid."""


@dataclass(slots=True)
class AppSettings:
    port: int = 8080
    session_token: str = ""
    auto_start_server: bool = True
    start_minimized: bool = False
    minimise_to_tray: bool = True
    launch_at_login: bool = False
    max_text_characters: int = 4_096
    max_websocket_bytes: int = 32_768
    clipboard_enabled: bool = True
    max_clipboard_bytes: int = 262_144
    rate_limit_per_second: float = 45.0
    rate_limit_burst: int = 90
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        if not self.session_token:
            self.session_token = secrets.token_urlsafe(32)
        self.validate()

    def validate(self) -> None:
        if not 1 <= self.port <= 65_535:
            raise ConfigurationError("Port must be between 1 and 65535.")
        if len(self.session_token) < 32:
            raise ConfigurationError("The pairing key must contain at least 32 characters.")
        if not 1 <= self.max_text_characters <= 65_536:
            raise ConfigurationError("Text limit is outside the supported range.")
        if not 1_024 <= self.max_websocket_bytes <= 1_048_576:
            raise ConfigurationError("WebSocket message limit is outside the supported range.")
        if not 1_024 <= self.max_clipboard_bytes <= 4_194_304:
            raise ConfigurationError("Clipboard limit is outside the supported range.")
        if not 1.0 <= self.rate_limit_per_second <= 500.0:
            raise ConfigurationError("Rate limit is outside the supported range.")
        if not 1 <= self.rate_limit_burst <= 1_000:
            raise ConfigurationError("Rate-limit burst is outside the supported range.")

    def rotate_pairing_key(self) -> None:
        self.session_token = secrets.token_urlsafe(32)


class SettingsRepository:
    """Atomic JSON-backed settings storage in the current user's profile."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or app_data_dir() / "settings.json"

    def load(self) -> AppSettings:
        if not self.path.exists():
            settings = AppSettings()
            self.save(settings)
            return settings

        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            settings = AppSettings()
            self.save(settings)
            return settings

        allowed = {field.name for field in fields(AppSettings)}
        safe_payload: dict[str, Any] = {
            key: value for key, value in payload.items() if key in allowed
        }

        try:
            return AppSettings(**safe_payload)
        except (TypeError, ConfigurationError, ValueError):
            settings = AppSettings()
            self.save(settings)
            return settings

    def save(self, settings: AppSettings) -> None:
        settings.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(asdict(settings), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        temporary.replace(self.path)
